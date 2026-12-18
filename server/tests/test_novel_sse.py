from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from services import xai_client


def _xai_line(content=None, finish_reason=None, usage=None):
    payload = {"choices": [{"index": 0, "delta": {}}]}
    if content is not None:
        payload["choices"][0]["delta"]["content"] = content
    if finish_reason:
        payload["choices"][0]["finish_reason"] = finish_reason
    if usage:
        payload["usage"] = usage
    return f"data: {json.dumps(payload, ensure_ascii=False)}"


SETTINGS = {
    "enabled": True,
    "http_proxy": None,
    "api_key_env": "XAI_API_KEY",
    "model": "grok-4.7",
    "outline_model": "grok-4.7",
    "base_url": "https://api.x.ai/v1",
    "max_output_tokens": 8192,
    "reasoning_effort": "low",
    "outline_reasoning_effort": "medium",
}


class FakeResponse:
    def __init__(self, lines, *, delay_first=0.0, hang_after=None):
        self.status_code = 200
        self.lines = list(lines)
        self.delay_first = delay_first
        self.hang_after = hang_after
        self.aclose_calls = 0
        self.closed = asyncio.Event()

    async def aiter_lines(self):
        for index, line in enumerate(self.lines):
            if self.closed.is_set():
                return
            if index == 0 and self.delay_first:
                await asyncio.sleep(self.delay_first)
            if self.closed.is_set():
                return
            yield line
            if self.hang_after is not None and index + 1 >= self.hang_after:
                try:
                    await asyncio.wait_for(self.closed.wait(), timeout=8)
                except TimeoutError:
                    return
                return

    async def aclose(self):
        self.aclose_calls += 1
        self.closed.set()

    async def aread(self):
        return b""


class StreamCM:
    def __init__(self, response):
        self.response = response

    async def __aenter__(self):
        return self.response

    async def __aexit__(self, *args):
        return False


class DummyStreamClient:
    last = None
    response = None
    lines = [
        _xai_line("雾先"),
        _xai_line("从河面上站起来。"),
        _xai_line(finish_reason="stop"),
        _xai_line(
            usage={
                "prompt_tokens": 40,
                "completion_tokens": 8,
                "completion_tokens_details": {"reasoning_tokens": 2},
            }
        ),
        "data: [DONE]",
    ]
    delay_first = 0.0
    hang_after = None

    def __init__(self, **kwargs):
        self.kwargs = kwargs

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    def stream(self, method, url, json=None, headers=None):
        DummyStreamClient.last = {"method": method, "url": url, "json": json, "headers": headers, "client": self.kwargs}
        DummyStreamClient.response = FakeResponse(
            DummyStreamClient.lines,
            delay_first=DummyStreamClient.delay_first,
            hang_after=DummyStreamClient.hang_after,
        )
        return StreamCM(DummyStreamClient.response)


def parse_sse(text: str) -> list[dict]:
    events = []
    comments = []
    for raw in text.replace("\r\n", "\n").split("\n"):
        line = raw.strip()
        if not line:
            continue
        if line.startswith(":"):
            comments.append(line)
            continue
        if line.startswith("data:"):
            payload = json.loads(line[5:].strip())
            events.append(payload)
    return events, comments


class NovelSseTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from novel import database as novel_db
        from novel import generate as novel_generate

        self.root = Path(tempfile.mkdtemp())
        novel_generate.JOBS.clear()
        DummyStreamClient.last = None
        DummyStreamClient.response = None
        DummyStreamClient.delay_first = 0.0
        DummyStreamClient.hang_after = None
        DummyStreamClient.lines = [
            _xai_line("雾先"),
            _xai_line("从河面上站起来。"),
            _xai_line(finish_reason="stop"),
            _xai_line(
                usage={
                    "prompt_tokens": 40,
                    "completion_tokens": 8,
                    "completion_tokens_details": {"reasoning_tokens": 2},
                }
            ),
            "data: [DONE]",
        ]
        self.patches = [
            patch("novel.config.NOVEL_DIR", self.root),
            patch("novel.database.NOVEL_DIR", self.root),
            patch("novel.repository.NOVEL_DIR", self.root),
            patch.object(xai_client, "get_api_key", return_value="sk-test"),
            patch.object(xai_client, "_novels_settings", return_value=SETTINGS),
            patch.object(xai_client.httpx, "AsyncClient", DummyStreamClient),
        ]
        for item in self.patches:
            item.start()
        await novel_db.close_database()
        novel_db.reset_engine()
        await novel_db.initialize_database()
        self.factory = novel_db.get_session_factory()
        from novel.routes import register_novel_routes

        self.app = FastAPI()
        register_novel_routes(self.app)
        self.transport = ASGITransport(app=self.app)

    async def asyncTearDown(self):
        from novel import database as novel_db
        from novel import generate as novel_generate

        novel_generate.JOBS.clear()
        await novel_db.close_database()
        for item in self.patches:
            item.stop()

    async def _create_chapter(self, *, title="渡口", extra_beats=None):
        from novel.repository import NovelRepository

        async with self.factory() as session:
            repo = NovelRepository(session)
            project = await repo.create_project({"title": "夜航船", "genre": "都市奇幻", "premise": "过期船票"})
            beats = [{"title": title, "summary": "发现过期船票。", "pov": "林晚"}]
            if extra_beats:
                beats.extend(extra_beats)
            outline = await repo.put_outline(project.id, beats, [])
            await session.commit()
            return project.id, outline["beats"][0]["chapterId"], [beat["chapterId"] for beat in outline["beats"]]

    async def test_generate_streams_deltas_and_writes_draft(self):
        from novel.repository import NovelRepository, read_body

        project_id, chapter_id, _ids = await self._create_chapter()
        async with AsyncClient(transport=self.transport, base_url="http://test") as client:
            async with client.stream(
                "POST",
                f"/api/novels/projects/{project_id}/chapters/{chapter_id}/generate",
                json={"mode": "write", "targetChars": 800},
            ) as response:
                self.assertEqual(response.status_code, 200)
                self.assertIn("text/event-stream", response.headers.get("content-type", ""))
                text = (await response.aread()).decode("utf-8")
        events, _comments = parse_sse(text)
        types = [item["type"] for item in events]
        self.assertEqual(types[0], "start")
        self.assertIn("delta", types)
        self.assertIn("done", types)
        deltas = "".join(item.get("text") or "" for item in events if item["type"] == "delta")
        self.assertEqual(deltas, "雾先从河面上站起来。")
        done = next(item for item in events if item["type"] == "done")
        self.assertEqual(done["status"], "draft")
        self.assertEqual(done["finishReason"], "stop")
        payload = DummyStreamClient.last["json"]
        self.assertEqual(payload["search_parameters"], {"mode": "off"})
        self.assertIn("max_completion_tokens", payload)
        self.assertNotIn("max_tokens", payload)
        self.assertNotIn("tools", payload)
        self.assertTrue(payload["stream"])
        self.assertEqual(payload["stream_options"], {"include_usage": True})
        self.assertEqual(payload["reasoning_effort"], "low")
        self.assertEqual(payload["temperature"], 0.85)

        async with self.factory() as session:
            repo = NovelRepository(session)
            chapter = await repo.get_chapter(project_id, chapter_id, touch=False)
        self.assertEqual(chapter["status"], "draft")
        self.assertIn("雾先", chapter["body"])
        self.assertIn("雾先", read_body(project_id, chapter["bodyPath"]))
        self.assertIsNone(chapter["activeJobId"])

    async def test_continue_sends_assistant_prefix(self):
        from novel.repository import NovelRepository

        project_id, chapter_id, _ids = await self._create_chapter()
        body = "售票窗还亮着一盏灯。"
        async with self.factory() as session:
            repo = NovelRepository(session)
            await repo.put_chapter(project_id, chapter_id, {"body": body})
            await session.commit()
        async with AsyncClient(transport=self.transport, base_url="http://test") as client:
            async with client.stream(
                "POST",
                f"/api/novels/projects/{project_id}/chapters/{chapter_id}/generate",
                json={"mode": "continue", "targetChars": 800},
            ) as response:
                self.assertEqual(response.status_code, 200)
                await response.aread()
        messages = DummyStreamClient.last["json"]["messages"]
        roles = [item["role"] for item in messages]
        self.assertEqual(roles, ["system", "user", "assistant", "user"])
        self.assertEqual(messages[2]["content"], body)
        self.assertIn("只从断点往后写", messages[3]["content"])

    async def test_write_with_body_is_409(self):
        from novel.repository import NovelRepository

        project_id, chapter_id, _ids = await self._create_chapter()
        async with self.factory() as session:
            repo = NovelRepository(session)
            await repo.put_chapter(project_id, chapter_id, {"body": "已有正文"})
            await session.commit()
        async with AsyncClient(transport=self.transport, base_url="http://test") as client:
            response = await client.post(
                f"/api/novels/projects/{project_id}/chapters/{chapter_id}/generate",
                json={"mode": "write"},
            )
        self.assertEqual(response.status_code, 409)
        self.assertIn("续写", response.json()["detail"])

    async def test_continue_empty_is_409(self):
        project_id, chapter_id, _ids = await self._create_chapter()
        async with AsyncClient(transport=self.transport, base_url="http://test") as client:
            response = await client.post(
                f"/api/novels/projects/{project_id}/chapters/{chapter_id}/generate",
                json={"mode": "continue"},
            )
        self.assertEqual(response.status_code, 409)
        self.assertIn("空白章", response.json()["detail"])

    async def test_rewrite_without_notes_is_400(self):
        project_id, chapter_id, _ids = await self._create_chapter()
        async with AsyncClient(transport=self.transport, base_url="http://test") as client:
            response = await client.post(
                f"/api/novels/projects/{project_id}/chapters/{chapter_id}/generate",
                json={"mode": "rewrite"},
            )
        self.assertEqual(response.status_code, 400)

    async def test_summary_running_does_not_409_chapter_post(self):
        from novel import generate as novel_generate

        project_id, chapter_id, _ids = await self._create_chapter()
        cancelled = asyncio.Event()
        closed = {"n": 0}

        class FakeSummary:
            async def aclose(self):
                closed["n"] += 1

        novel_generate.JOBS["summary-other"] = {
            "kind": "summary",
            "job_id": "job-sum",
            "task": None,
            "httpx_cm": FakeSummary(),
            "cancel_event": cancelled,
        }
        async with AsyncClient(transport=self.transport, base_url="http://test") as client:
            async with client.stream(
                "POST",
                f"/api/novels/projects/{project_id}/chapters/{chapter_id}/generate",
                json={"mode": "write"},
            ) as response:
                self.assertEqual(response.status_code, 200)
                await response.aread()
        self.assertTrue(cancelled.is_set())
        self.assertEqual(closed["n"], 1)

    async def test_running_chapter_job_is_409(self):
        from novel import generate as novel_generate

        project_id, chapter_id, _ids = await self._create_chapter()
        novel_generate.JOBS["other-chapter"] = {
            "kind": "chapter",
            "job_id": "job-ch",
            "task": None,
            "httpx_cm": None,
            "cancel_event": asyncio.Event(),
        }
        async with AsyncClient(transport=self.transport, base_url="http://test") as client:
            response = await client.post(
                f"/api/novels/projects/{project_id}/chapters/{chapter_id}/generate",
                json={"mode": "write"},
            )
        self.assertEqual(response.status_code, 409)
        self.assertIn("已有章节生成任务", response.json()["detail"])

    async def test_cancel_slot_acloses_httpx(self):
        from novel import generate as novel_generate

        closed = {"n": 0}

        class FakeCM:
            async def aclose(self):
                closed["n"] += 1

        event = asyncio.Event()
        novel_generate.JOBS["ch-cancel"] = {
            "kind": "chapter",
            "job_id": "job-cancel",
            "task": None,
            "httpx_cm": FakeCM(),
            "cancel_event": event,
        }
        found = await novel_generate.cancel_slot("ch-cancel")
        self.assertTrue(found)
        self.assertTrue(event.is_set())
        self.assertEqual(closed["n"], 1)

    async def test_cancel_acloses_upstream(self):
        from novel import generate as novel_generate
        from novel.repository import NovelRepository
        from novel.schemas import GenerateRequest

        DummyStreamClient.hang_after = 1
        DummyStreamClient.lines = [_xai_line("雾先"), _xai_line("不应出现"), "data: [DONE]"]
        project_id, chapter_id, _ids = await self._create_chapter()
        stream = await novel_generate.generate_chapter_sse(
            project_id, chapter_id, GenerateRequest(mode="write", target_chars=800)
        )
        parts = []
        did_cancel = False

        async def consume():
            nonlocal did_cancel
            async for chunk in stream.body_iterator:
                text = chunk if isinstance(chunk, str) else chunk.decode("utf-8")
                parts.append(text)
                if did_cancel or "雾先" not in text:
                    continue
                did_cancel = True
                cancelled = await novel_generate.cancel_chapter(project_id, chapter_id)
                self.assertTrue(cancelled["cancelled"])

        await asyncio.wait_for(consume(), timeout=10)
        text = "".join(parts)
        upstream = DummyStreamClient.response
        self.assertIsNotNone(upstream)
        self.assertGreaterEqual(upstream.aclose_calls, 1)
        events, _comments = parse_sse(text)
        done = next(item for item in events if item["type"] == "done")
        self.assertEqual(done["finishReason"], "cancelled")
        self.assertNotIn("不应出现", text)
        async with self.factory() as session:
            repo = NovelRepository(session)
            chapter = await repo.get_chapter(project_id, chapter_id, touch=False)
        self.assertEqual(chapter["status"], "draft")
        self.assertIn("雾先", chapter["body"])
        self.assertEqual(novel_generate.JOBS, {})

    async def test_heartbeat_before_first_delta(self):
        DummyStreamClient.delay_first = 0.25
        DummyStreamClient.lines = [_xai_line("雾"), _xai_line(finish_reason="stop"), "data: [DONE]"]
        project_id, chapter_id, _ids = await self._create_chapter()
        with patch("novel.config.HEARTBEAT_SECONDS", 0.05):
            async with AsyncClient(transport=self.transport, base_url="http://test") as client:
                async with client.stream(
                    "POST",
                    f"/api/novels/projects/{project_id}/chapters/{chapter_id}/generate",
                    json={"mode": "write"},
                ) as response:
                    text = (await response.aread()).decode("utf-8")
        start_at = text.find("data: ")
        ka_at = text.find(": keep-alive")
        delta_at = text.find('"type": "delta"')
        self.assertGreaterEqual(ka_at, 0)
        self.assertGreater(ka_at, start_at)
        self.assertLess(ka_at, delta_at)

    async def test_recover_orphan_generating(self):
        from novel.database import recover_orphans
        from novel.models import Chapter, GenerationJob
        from novel.repository import NovelRepository

        project_id, chapter_id, _ids = await self._create_chapter()
        async with self.factory() as session:
            repo = NovelRepository(session)
            await repo.put_chapter(project_id, chapter_id, {"body": "已写出的句子。"})
            chapter = await repo.require_chapter(project_id, chapter_id)
            chapter.status = "generating"
            job = await repo.create_job(project_id, kind="chapter", chapter_id=chapter_id, request_json={})
            await session.commit()
            job_id = job.id

        skipped = await recover_orphans(skip_chapter_ids=[chapter_id], skip_job_ids=[job_id])
        self.assertEqual(skipped, 0)
        async with self.factory() as session:
            chapter = await session.get(Chapter, chapter_id)
            job = await session.get(GenerationJob, job_id)
            self.assertEqual(chapter.status, "generating")
            self.assertEqual(job.status, "running")

        recovered = await recover_orphans()
        self.assertGreaterEqual(recovered, 2)
        async with self.factory() as session:
            chapter = await session.get(Chapter, chapter_id)
            job = await session.get(GenerationJob, job_id)
            self.assertEqual(chapter.status, "draft")
            self.assertEqual(job.status, "cancelled")

        empty_id = (await self._create_chapter(title="空章"))[1]
        async with self.factory() as session:
            chapter = await session.get(Chapter, empty_id)
            chapter.status = "generating"
            await session.commit()
        await recover_orphans()
        async with self.factory() as session:
            chapter = await session.get(Chapter, empty_id)
            self.assertEqual(chapter.status, "empty")

    async def test_rewrite_copies_previous_and_restore(self):
        from novel.repository import NovelRepository, chapter_file, previous_rel

        project_id, chapter_id, _ids = await self._create_chapter()
        old = "旧稿里下着雨。"
        async with self.factory() as session:
            repo = NovelRepository(session)
            saved = await repo.put_chapter(project_id, chapter_id, {"body": old})
            await session.commit()
            body_path = saved["bodyPath"]
        DummyStreamClient.lines = [_xai_line("雾代替了雨。"), _xai_line(finish_reason="stop"), "data: [DONE]"]
        async with AsyncClient(transport=self.transport, base_url="http://test") as client:
            async with client.stream(
                "POST",
                f"/api/novels/projects/{project_id}/chapters/{chapter_id}/generate",
                json={"mode": "rewrite", "revisionNotes": "把雨改成雾。"},
            ) as response:
                self.assertEqual(response.status_code, 200)
                await response.aread()
            prev = chapter_file(project_id, previous_rel(body_path)).read_text(encoding="utf-8")
            self.assertEqual(prev, old)
            restored = await client.post(
                f"/api/novels/projects/{project_id}/chapters/{chapter_id}/restore-previous"
            )
        self.assertEqual(restored.status_code, 200)
        self.assertEqual(restored.json()["chapter"]["body"], old)
        self.assertEqual(restored.json()["chapter"]["status"], "draft")

    async def test_get_chapter_active_job_id_and_jobs_list(self):
        from novel import generate as novel_generate
        from novel.repository import NovelRepository

        project_id, chapter_id, _ids = await self._create_chapter()
        async with self.factory() as session:
            repo = NovelRepository(session)
            job = await repo.create_job(project_id, kind="chapter", chapter_id=chapter_id, request_json={"mode": "write"})
            await session.commit()
            job_id = job.id
        novel_generate.JOBS[chapter_id] = {
            "kind": "chapter",
            "job_id": job_id,
            "task": None,
            "httpx_cm": None,
            "cancel_event": asyncio.Event(),
        }
        async with AsyncClient(transport=self.transport, base_url="http://test") as client:
            chapter = await client.get(f"/api/novels/projects/{project_id}/chapters/{chapter_id}")
            jobs = await client.get(f"/api/novels/projects/{project_id}/jobs")
        self.assertEqual(chapter.status_code, 200)
        self.assertEqual(chapter.json()["chapter"]["activeJobId"], job_id)
        self.assertEqual(jobs.status_code, 200)
        self.assertEqual(jobs.json()["jobs"][0]["id"], job_id)

    async def test_cancel_route_without_live_job(self):
        project_id, chapter_id, _ids = await self._create_chapter()
        async with AsyncClient(transport=self.transport, base_url="http://test") as client:
            response = await client.post(
                f"/api/novels/projects/{project_id}/chapters/{chapter_id}/cancel"
            )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["cancelled"])


if __name__ == "__main__":
    unittest.main()
