from __future__ import annotations

import asyncio
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from novel.prompts import SUMMARY_SCHEMA
from services import xai_client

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

SUMMARY_TEXT = "林晚收下过期船票，渡口的灯灭了一盏，她决定跟着票走。"


def _xai_line(content=None, finish_reason=None):
    payload = {"choices": [{"index": 0, "delta": {}}]}
    if content is not None:
        payload["choices"][0]["delta"]["content"] = content
    if finish_reason:
        payload["choices"][0]["finish_reason"] = finish_reason
    return f"data: {json.dumps(payload, ensure_ascii=False)}"


class JsonResponse:
    status_code = 200
    headers = {}
    request = None

    def __init__(self, parsed, *, hang=False):
        self.parsed = parsed
        self.hang = hang
        self.closed = asyncio.Event()
        self.aclose_calls = 0
        body = {
            "id": "cmpl-sum",
            "model": "grok-4.7",
            "choices": [
                {
                    "index": 0,
                    "finish_reason": "stop",
                    "message": {"role": "assistant", "content": json.dumps(parsed, ensure_ascii=False)},
                }
            ],
            "usage": {
                "prompt_tokens": 20,
                "completion_tokens": 40,
                "completion_tokens_details": {"reasoning_tokens": 3},
            },
        }
        self._raw = json.dumps(body, ensure_ascii=False).encode("utf-8")

    async def aread(self):
        if self.hang:
            await self.closed.wait()
        return self._raw

    async def aclose(self):
        self.aclose_calls += 1
        self.closed.set()

    async def aiter_lines(self):
        if False:
            yield ""


class SseResponse:
    status_code = 200

    def __init__(self, lines):
        self.lines = list(lines)
        self.aclose_calls = 0

    async def aiter_lines(self):
        for line in self.lines:
            yield line

    async def aclose(self):
        self.aclose_calls += 1


class StreamCM:
    def __init__(self, response):
        self.response = response

    async def __aenter__(self):
        return self.response

    async def __aexit__(self, *args):
        return False


class DualClient:
    last = None
    summary_response = None
    hang_summary = False
    summary_body = {"summary": SUMMARY_TEXT}

    def __init__(self, **kwargs):
        self.kwargs = kwargs

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def post(self, url, json=None, headers=None):
        DualClient.last = {"url": url, "json": json, "headers": headers, "mode": "post"}
        return xai_client.httpx.Response(500, json={"error": "summary should use stream"})

    def stream(self, method, url, json=None, headers=None):
        DualClient.last = {"method": method, "url": url, "json": json, "headers": headers}
        payload = json or {}
        if payload.get("stream"):
            return StreamCM(
                SseResponse(
                    [
                        _xai_line("雾先从河面上站起来。"),
                        _xai_line(finish_reason="stop"),
                        "data: [DONE]",
                    ]
                )
            )
        DualClient.summary_response = JsonResponse(DualClient.summary_body, hang=DualClient.hang_summary)
        return StreamCM(DualClient.summary_response)


class NovelAcceptTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from novel import database as novel_db
        from novel import generate as novel_generate

        self.root = Path(tempfile.mkdtemp())
        novel_generate.JOBS.clear()
        DualClient.last = None
        DualClient.summary_response = None
        DualClient.hang_summary = False
        DualClient.summary_body = {"summary": SUMMARY_TEXT}
        self.patches = [
            patch("novel.config.NOVEL_DIR", self.root),
            patch("novel.database.NOVEL_DIR", self.root),
            patch("novel.repository.NOVEL_DIR", self.root),
            patch.object(xai_client, "get_api_key", return_value="sk-test"),
            patch.object(xai_client, "_novels_settings", return_value=SETTINGS),
            patch.object(xai_client.httpx, "AsyncClient", DualClient),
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

        for slot in list(novel_generate.JOBS.values()):
            task = slot.get("task")
            if task is not None and not task.done():
                task.cancel()
                try:
                    await task
                except (asyncio.CancelledError, Exception):
                    pass
        novel_generate.JOBS.clear()
        await novel_db.close_database()
        for item in self.patches:
            item.stop()

    async def _chapter_with_body(self, extra_beats=None):
        from novel.repository import NovelRepository

        async with self.factory() as session:
            repo = NovelRepository(session)
            project = await repo.create_project({"title": "夜航船", "genre": "都市奇幻", "premise": "过期船票"})
            beats = [{"title": "渡口", "summary": "发现过期船票。", "pov": "林晚"}]
            if extra_beats:
                beats.extend(extra_beats)
            outline = await repo.put_outline(project.id, beats, [])
            chapter_id = outline["beats"][0]["chapterId"]
            await repo.put_chapter(project.id, chapter_id, {"body": "雾先从河面上站起来。售票窗还亮着。"})
            await session.commit()
            ids = [beat["chapterId"] for beat in outline["beats"]]
            return project.id, chapter_id, ids

    async def _await_summary(self, chapter_id):
        from novel.generate import JOBS, summary_job_key

        slot = JOBS.get(summary_job_key(chapter_id))
        if slot and slot.get("task"):
            await asyncio.wait_for(slot["task"], timeout=5)

    async def test_accept_writes_summary_and_schema(self):
        from novel.repository import NovelRepository

        project_id, chapter_id, _ids = await self._chapter_with_body()
        async with AsyncClient(transport=self.transport, base_url="http://test") as client:
            response = await client.post(f"/api/novels/projects/{project_id}/chapters/{chapter_id}/accept")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["chapter"]["status"], "accepted")
        self.assertTrue(body["job"]["kind"] == "summary")
        await self._await_summary(chapter_id)
        payload = DualClient.last["json"]
        self.assertEqual(payload["search_parameters"], {"mode": "off"})
        self.assertIn("max_completion_tokens", payload)
        self.assertNotIn("max_tokens", payload)
        self.assertNotIn("tools", payload)
        self.assertEqual(payload["reasoning_effort"], "low")
        self.assertEqual(payload["response_format"], SUMMARY_SCHEMA)
        async with self.factory() as session:
            repo = NovelRepository(session)
            chapter = await repo.get_chapter(project_id, chapter_id, touch=False)
        self.assertEqual(chapter["status"], "accepted")
        self.assertEqual(chapter["summary"], SUMMARY_TEXT)

    async def test_accept_without_key_still_accepts(self):
        project_id, chapter_id, _ids = await self._chapter_with_body()
        with patch.object(xai_client, "get_api_key", return_value=None):
            async with AsyncClient(transport=self.transport, base_url="http://test") as client:
                response = await client.post(f"/api/novels/projects/{project_id}/chapters/{chapter_id}/accept")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["chapter"]["status"], "accepted")
        self.assertIsNone(response.json()["job"])
        self.assertFalse(response.json()["chapter"]["summary"])

    async def test_accept_empty_and_generating_rejected(self):
        from novel.models import Chapter

        project_id, chapter_id, ids = await self._chapter_with_body(
            extra_beats=[{"title": "空章", "summary": "还没写。"}]
        )
        empty_id = ids[1]
        async with AsyncClient(transport=self.transport, base_url="http://test") as client:
            empty_resp = await client.post(f"/api/novels/projects/{project_id}/chapters/{empty_id}/accept")
            self.assertEqual(empty_resp.status_code, 409)
        async with self.factory() as session:
            chapter = await session.get(Chapter, chapter_id)
            chapter.status = "generating"
            await session.commit()
        async with AsyncClient(transport=self.transport, base_url="http://test") as client:
            gen = await client.post(f"/api/novels/projects/{project_id}/chapters/{chapter_id}/accept")
        self.assertEqual(gen.status_code, 409)

    async def test_summarize_requires_accepted(self):
        project_id, chapter_id, _ids = await self._chapter_with_body()
        async with AsyncClient(transport=self.transport, base_url="http://test") as client:
            response = await client.post(f"/api/novels/projects/{project_id}/chapters/{chapter_id}/summarize")
        self.assertEqual(response.status_code, 409)
        self.assertIn("接受", response.json()["detail"])

    async def test_summary_running_does_not_409_next_chapter(self):
        from novel.generate import JOBS, summary_job_key
        from novel.repository import NovelRepository

        DualClient.hang_summary = True
        project_id, chapter_id, ids = await self._chapter_with_body(
            extra_beats=[{"title": "第一张票", "summary": "走进告别。", "pov": "林晚"}]
        )
        second_id = ids[1]
        async with AsyncClient(transport=self.transport, base_url="http://test") as client:
            accepted = await client.post(f"/api/novels/projects/{project_id}/chapters/{chapter_id}/accept")
            self.assertEqual(accepted.status_code, 200)
            slot = JOBS.get(summary_job_key(chapter_id))
            self.assertIsNotNone(slot)
            for _ in range(80):
                if DualClient.summary_response is not None:
                    break
                await asyncio.sleep(0.05)
            self.assertIsNotNone(DualClient.summary_response)
            async with client.stream(
                "POST",
                f"/api/novels/projects/{project_id}/chapters/{second_id}/generate",
                json={"mode": "write", "targetChars": 800},
            ) as streamed:
                self.assertEqual(streamed.status_code, 200)
                await streamed.aread()
        self.assertTrue(slot["cancel_event"].is_set())
        self.assertGreaterEqual(DualClient.summary_response.aclose_calls, 1)
        if slot.get("task") and not slot["task"].done():
            try:
                await asyncio.wait_for(slot["task"], timeout=2)
            except (asyncio.CancelledError, Exception):
                pass
        async with self.factory() as session:
            repo = NovelRepository(session)
            first = await repo.get_chapter(project_id, chapter_id, touch=False)
            second = await repo.get_chapter(project_id, second_id, touch=False)
        self.assertEqual(first["status"], "accepted")
        self.assertFalse(first["summary"])
        self.assertEqual(second["status"], "draft")
        self.assertIn("雾先", second["body"])

    async def test_delete_jobs_keeps_running(self):
        from novel.repository import NovelRepository

        project_id, chapter_id, _ids = await self._chapter_with_body()
        async with self.factory() as session:
            repo = NovelRepository(session)
            done = await repo.create_job(project_id, kind="bible", request_json={})
            await repo.finish_job(done.id, status="done")
            running = await repo.create_job(project_id, kind="summary", chapter_id=chapter_id, request_json={})
            await session.commit()
            running_id = running.id
        async with AsyncClient(transport=self.transport, base_url="http://test") as client:
            deleted = await client.delete(f"/api/novels/projects/{project_id}/jobs")
            listed = await client.get(f"/api/novels/projects/{project_id}/jobs")
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(deleted.json()["deleted"], 1)
        jobs = listed.json()["jobs"]
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]["id"], running_id)
        self.assertEqual(jobs[0]["status"], "running")

    async def test_export_md_and_zip(self):
        from novel.repository import NovelRepository

        project_id, chapter_id, _ids = await self._chapter_with_body()
        async with self.factory() as session:
            repo = NovelRepository(session)
            await repo.put_bible(project_id, {"style_notes": "冷、短句。", "world_notes": "渡口售票处。"})
            await repo.accept_chapter(project_id, chapter_id)
            await repo.set_summary(project_id, chapter_id, SUMMARY_TEXT)
            await session.commit()
        async with AsyncClient(transport=self.transport, base_url="http://test") as client:
            md = await client.get(f"/api/novels/projects/{project_id}/export.md")
            zipped = await client.get(f"/api/novels/projects/{project_id}/export.zip")
        self.assertEqual(md.status_code, 200)
        text = md.text
        self.assertIn("夜航船", text)
        self.assertIn("雾先从河面上站起来", text)
        self.assertIn("发现过期船票", text)
        self.assertIn("attachment", md.headers.get("content-disposition", ""))
        self.assertEqual(zipped.status_code, 200)
        archive = zipfile.ZipFile(io.BytesIO(zipped.content))
        names = set(archive.namelist())
        self.assertIn("project.json", names)
        self.assertIn("bible.md", names)
        self.assertIn("outline.md", names)
        self.assertIn("book.md", names)
        chapter_files = [name for name in names if name.startswith("chapters/")]
        self.assertEqual(len(chapter_files), 1)
        project = json.loads(archive.read("project.json"))
        self.assertEqual(project["title"], "夜航船")
        self.assertNotIn("jobs", project)
        self.assertIn("冷、短句", archive.read("bible.md").decode("utf-8"))
        self.assertIn("雾先", archive.read("book.md").decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
