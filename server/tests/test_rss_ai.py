from __future__ import annotations

import asyncio
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import httpx
from fastapi import FastAPI
from models.rss_ai import SummaryRequest
from routers.rss_ai import router
from services import rss_ai, rss_grok_cli, xai_client
from services.ai_provider import GrokSummaryProvider
from services.rss_ai_store import SummaryStore, StoreError

RESULT = {"overview": "本文讨论信息聚合的阅读方式。", "keyPoints": ["手动生成摘要", "复用缓存结果"], "limitations": []}


class FakeProvider:
    def __init__(self):
        self.calls = 0
        self.entered = asyncio.Event()
        self.release = None
        self.error = None
        self.result = copy.deepcopy(RESULT)
        self.finish_reason = "stop"

    async def summarize(self, source, settings, on_dispatch):
        on_dispatch()
        self.calls += 1
        self.entered.set()
        if self.release is not None:
            await self.release.wait()
        if self.error:
            raise self.error
        return {"parsed": self.result, "finish_reason": self.finish_reason, "usage": {"prompt_tokens": 100, "completion_tokens": 50}}


class RssAiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = SummaryStore(Path(self.temp.name) / "rss-ai.sqlite3")
        self.config = {"rssAi": {"enabled": True, "model": "test-model", "dailyRequestLimit": 50}}
        self.items = {"one": {"id": "one", "title": "文章", "feedName": "Test RSS", "summary": "Short teaser",
                              "contentHtml": "<p>" + "正文包含明确的论点和足够的阅读内容。" * 20 + "</p>"}}
        self.fake = FakeProvider()
        self.patches = [patch.object(rss_ai, "store", self.db), patch.object(rss_ai, "provider", self.fake),
                        patch.object(rss_ai, "MODEL_CONFIG", self.config), patch.object(rss_ai, "_slot", asyncio.Semaphore(1)),
                        patch.object(rss_ai.rss, "get_item", side_effect=lambda item_id: copy.deepcopy(self.items[item_id])),
                        patch.object(xai_client, "get_api_key", return_value="test-key")]
        for active in self.patches:
            active.start()
        app = FastAPI()
        app.include_router(router)
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")

    async def asyncTearDown(self):
        await rss_ai.stop()
        await self.client.aclose()
        for active in reversed(self.patches):
            active.stop()
        self.temp.cleanup()

    def request(self, force=False):
        return SummaryRequest(force=force, consent=True, consentToken=rss_ai.settings()["consent_token"])

    async def finish(self):
        await asyncio.gather(*list(rss_ai._tasks.values()), return_exceptions=True)

    async def generate(self):
        code, response = await rss_ai.submit("one", self.request())
        self.assertEqual(code, 202)
        await self.finish()
        return response["job"]["id"]

    async def test_read_status_and_summary_do_not_call_provider_or_create_database(self):
        self.assertTrue(rss_ai.status()["available"])
        self.assertIsNone(rss_ai.get_summary("one")["summary"])
        self.assertFalse(self.db.path.exists())
        self.assertEqual(self.fake.calls, 0)
        self.assertNotIn("test-key", json.dumps(rss_ai.status()))

    async def test_consent_configuration_and_short_content_block_calls(self):
        with self.assertRaises(StoreError):
            await rss_ai.submit("one", SummaryRequest())
        with self.assertRaises(StoreError):
            await rss_ai.submit("one", SummaryRequest(consent=True, consentToken="old-target"))
        self.config["rssAi"]["enabled"] = False
        with self.assertRaises(StoreError):
            await rss_ai.submit("one", self.request())
        self.config["rssAi"]["enabled"] = True
        self.items["one"]["contentHtml"] = "<p>short</p>"
        self.items["one"]["summary"] = ""
        with self.assertRaises(StoreError):
            await rss_ai.submit("one", self.request())
        self.assertFalse(self.db.path.exists())
        self.assertEqual(self.fake.calls, 0)

    async def test_duplicate_force_reuses_running_task_and_cache(self):
        self.fake.release = asyncio.Event()
        _, first = await rss_ai.submit("one", self.request())
        await self.fake.entered.wait()
        _, second = await rss_ai.submit("one", self.request(force=True))
        self.assertEqual(first["job"]["id"], second["job"]["id"])
        self.fake.release.set()
        await self.finish()
        code, result = await rss_ai.submit("one", self.request())
        self.assertEqual(code, 200)
        self.assertTrue(result["cacheHit"])
        self.assertEqual(self.fake.calls, 1)
        self.items["one"]["isRead"] = True
        self.assertFalse(rss_ai.get_summary("one")["stale"])

    async def test_content_model_and_destination_changes_mark_stale(self):
        await self.generate()
        original = copy.deepcopy(self.items["one"])
        self.items["one"]["title"] += " updated"
        self.assertTrue(rss_ai.get_summary("one")["stale"])
        self.items["one"] = original
        self.config["rssAi"]["model"] = "different-model"
        self.assertTrue(rss_ai.get_summary("one")["stale"])
        self.config["rssAi"]["model"] = "test-model"
        old_token = rss_ai.settings()["consent_token"]
        self.config["rssAi"]["baseUrl"] = "https://other.example/v1"
        self.assertTrue(rss_ai.get_summary("one")["stale"])
        self.assertNotEqual(old_token, rss_ai.settings()["consent_token"])

    async def test_changed_tail_invalidates_truncated_content(self):
        self.config["rssAi"]["maxInputChars"] = 100
        await self.generate()
        self.assertTrue(rss_ai.get_summary("one")["summary"]["truncated"])
        self.items["one"]["contentHtml"] += "<p>changed tail</p>"
        self.assertTrue(rss_ai.get_summary("one")["stale"])

    async def test_force_failure_keeps_previous_success_and_redacts_error(self):
        await self.generate()
        old = rss_ai.get_summary("one")["summary"]["id"]
        self.fake.error = xai_client.XAIError("SECRET upstream content and credential", 502)
        _, response = await rss_ai.submit("one", self.request(force=True))
        await self.finish()
        data = rss_ai.get_summary("one")
        self.assertEqual(data["summary"]["id"], old)
        self.assertEqual(data["job"]["state"], "failed")
        self.assertNotIn("SECRET", json.dumps(data))

    async def test_running_cancel_is_idempotent_and_preserves_old_result(self):
        await self.generate()
        old = rss_ai.get_summary("one")["summary"]["id"]
        self.fake.entered.clear()
        self.fake.release = asyncio.Event()
        _, response = await rss_ai.submit("one", self.request(force=True))
        await self.fake.entered.wait()
        job_id = response["job"]["id"]
        self.assertEqual((await rss_ai.cancel(job_id))["state"], "cancelled")
        self.assertEqual((await rss_ai.cancel(job_id))["state"], "cancelled")
        await self.finish()
        self.assertEqual(rss_ai.get_summary("one")["summary"]["id"], old)
        self.assertFalse(self.db.finish(job_id, "succeeded", result=RESULT))

    async def test_queued_cancel_releases_quota_but_running_cancel_is_charged(self):
        self.config["rssAi"]["dailyRequestLimit"] = 1
        await rss_ai._slot.acquire()
        _, response = await rss_ai.submit("one", self.request())
        await rss_ai.cancel(response["job"]["id"])
        await self.finish()
        rss_ai._slot.release()
        await self.generate()
        with self.assertRaises(StoreError) as raised:
            await rss_ai.submit("one", self.request(force=True))
        self.assertEqual(raised.exception.code, "daily_limit")

    async def test_daily_limit_is_atomic_under_concurrent_submissions(self):
        self.config["rssAi"]["dailyRequestLimit"] = 1
        self.items["two"] = {**self.items["one"], "id": "two"}
        results = await asyncio.gather(rss_ai.submit("one", self.request()), rss_ai.submit("two", self.request()), return_exceptions=True)
        self.assertEqual(sum(isinstance(value, StoreError) for value in results), 1)
        await self.finish()
        self.assertEqual(self.fake.calls, 1)

    async def test_queue_limit_prevents_excess_tasks(self):
        self.config["rssAi"]["maxQueuedJobs"] = 1
        self.items["two"] = {**self.items["one"], "id": "two"}
        await rss_ai._slot.acquire()
        try:
            await rss_ai.submit("one", self.request())
            with self.assertRaises(StoreError) as raised:
                await rss_ai.submit("two", self.request())
            self.assertEqual(raised.exception.code, "queue_full")
        finally:
            rss_ai._slot.release()
        await self.finish()

    async def test_queue_timeout_releases_undispatched_reservation(self):
        self.config["rssAi"]["queueTimeoutSeconds"] = 1
        self.config["rssAi"]["dailyRequestLimit"] = 1
        await rss_ai._slot.acquire()
        try:
            _, response = await rss_ai.submit("one", self.request())
            await self.finish()
            self.assertEqual(self.db.read_job(response["job"]["id"])["errorCode"], "queue_timeout")
            self.assertEqual(self.fake.calls, 0)
        finally:
            rss_ai._slot.release()
        await self.generate()

    async def test_running_cancel_keeps_quota_charge(self):
        self.config["rssAi"]["dailyRequestLimit"] = 1
        self.fake.release = asyncio.Event()
        _, response = await rss_ai.submit("one", self.request())
        await self.fake.entered.wait()
        await rss_ai.cancel(response["job"]["id"])
        await self.finish()
        with self.assertRaises(StoreError) as raised:
            await rss_ai.submit("one", self.request())
        self.assertEqual(raised.exception.code, "daily_limit")

    async def test_config_change_while_waiting_never_dispatches_old_input(self):
        await rss_ai._slot.acquire()
        _, response = await rss_ai.submit("one", self.request())
        self.config["rssAi"]["model"] = "new-model"
        rss_ai._slot.release()
        await self.finish()
        self.assertEqual(self.fake.calls, 0)
        self.assertEqual(self.db.read_job(response["job"]["id"])["state"], "discarded")

    async def test_content_change_or_deletion_discards_running_result(self):
        for deleted in (False, True):
            self.fake.entered.clear()
            self.fake.release = asyncio.Event()
            _, response = await rss_ai.submit("one", self.request(force=True))
            await self.fake.entered.wait()
            saved = self.items["one"]
            if deleted:
                del self.items["one"]
            else:
                self.items["one"] = {**saved, "title": "Changed"}
            self.fake.release.set()
            await self.finish()
            self.assertEqual(self.db.read_job(response["job"]["id"])["state"], "discarded")
            self.items["one"] = saved
        self.assertIsNone(rss_ai.get_summary("one")["summary"])

    async def test_invalid_output_is_not_cached(self):
        for value in ({**RESULT, "extra": "not allowed"}, {**RESULT, "overview": "<script>x()</script>"}, {**RESULT, "keyPoints": []}):
            self.fake.result = value
            job_id = await self.generate()
            self.assertEqual(self.db.read_job(job_id)["errorCode"], "invalid_output")
            self.assertIsNone(rss_ai.get_summary("one")["summary"])

    async def test_truncated_output_is_rejected_even_with_valid_json(self):
        self.fake.finish_reason = "length"
        job_id = await self.generate()
        self.assertEqual(self.db.read_job(job_id)["errorCode"], "invalid_output")
        self.assertIsNone(rss_ai.get_summary("one")["summary"])

    async def test_recovery_marks_jobs_interrupted_without_reissuing(self):
        config = rss_ai.settings()
        prepared = rss_ai.prepare("one", config)
        _, queued = self.db.reserve("one", prepared["cache_key"], prepared["variant"], prepared["metadata"], force=True, day="2026-10-14", limit=50, max_pending=5)
        self.db.recover()
        self.assertEqual(self.db.read_job(queued["id"])["state"], "interrupted")
        self.assertEqual(self.fake.calls, 0)

    async def test_recovery_preserves_successful_results(self):
        await self.generate()
        old = rss_ai.get_summary("one")["summary"]["id"]
        self.db.recover()
        self.assertEqual(rss_ai.get_summary("one")["summary"]["id"], old)

    async def test_disabled_or_invalid_config_keeps_cached_results_readable(self):
        await self.generate()
        self.config["rssAi"]["enabled"] = False
        self.assertFalse(rss_ai.status()["available"])
        self.assertEqual(rss_ai.get_summary("one")["summary"]["overview"], RESULT["overview"])
        self.config["rssAi"]["baseUrl"] = "https://user:password@example.com/v1"
        self.assertEqual(rss_ai.status()["reasonCode"], "invalid_config")
        self.assertIsNotNone(rss_ai.get_summary("one")["summary"])
        self.assertNotIn("password", json.dumps(rss_ai.status()))

    async def test_text_scope_and_html_extraction(self):
        item = self.items["one"]
        item["contentHtml"] = "<p>" + "纯摘要文本，" * 30 + "</p>"
        item["summary"] = "纯摘要文本，" * 30
        data = rss_ai.prepare("one", rss_ai.settings())
        self.assertEqual(data["metadata"]["inputScope"], "rss_summary")
        self.assertEqual(rss_ai.visible_text("<p>A</p><script>bad()</script><p>B</p>"), "A\nB")

    async def test_api_origin_header_and_consent_checks(self):
        url = "/api/rss/ai/items/one/summary"
        body = self.request().model_dump()
        self.assertEqual((await self.client.post(url, json=body)).status_code, 403)
        headers = {"X-RSS-AI-Request": "1", "Origin": "https://evil.example"}
        self.assertEqual((await self.client.post(url, json=body, headers=headers)).status_code, 403)
        headers["Origin"] = "http://localhost:5174"
        bad = {**body, "consent": False}
        self.assertEqual((await self.client.post(url, json=bad, headers=headers)).status_code, 422)
        response = await self.client.post(url, json=body, headers=headers)
        self.assertEqual(response.status_code, 202)
        await self.finish()
        self.assertEqual((await self.client.post(url, json=body, headers=headers)).status_code, 200)
        data = (await self.client.get("/api/rss/ai/items/one/summary")).json()
        self.assertEqual(data["summary"]["overview"], RESULT["overview"])
        self.assertNotIn("cacheKey", data["job"])
        self.assertEqual((await self.client.get("/api/rss/ai/items/missing/summary")).status_code, 404)

    async def test_missing_rss_block_uses_novel_grok_settings(self):
        self.config.clear()
        novel = {
            "enabled": True, "http_proxy": "http://127.0.0.1:7890", "api_key_env": "XAI_API_KEY",
            "model": "grok-4.7", "base_url": "https://api.x.ai/v1",
        }
        with patch.object(xai_client, "_novels_settings", return_value=novel):
            config = rss_ai.settings()
            payload = rss_ai.status()
        self.assertTrue(config["enabled"])
        self.assertEqual(config["model"], "grok-4.7")
        self.assertEqual(config["base_url"], "https://api.x.ai/v1")
        self.assertEqual(config["http_proxy"], "http://127.0.0.1:7890")
        self.assertEqual(config["api_key_env"], "XAI_API_KEY")
        self.assertTrue(payload["available"])
        self.assertEqual(payload["model"], "grok-4.7")
        self.assertEqual(payload["provider"], "grok_api")

    async def test_missing_api_key_uses_logged_in_grok_cli(self):
        captured = {}

        async def fake_cli(source, settings, system_prompt, on_dispatch):
            on_dispatch()
            captured["model"] = settings["model"]
            captured["source"] = source
            self.assertIn("sourceData", system_prompt or "你是阅读摘要助手")
            return {"parsed": RESULT, "finish_reason": "stop", "usage": {}, "model": settings["model"]}

        with patch.object(xai_client, "get_api_key", return_value=None), patch.object(
            rss_grok_cli, "cli_status", return_value={"available": True, "message": "改为调用本机已登录的 Grok。", "executable": "grok"}
        ), patch.object(rss_grok_cli, "summarize", fake_cli):
            payload = rss_ai.status()
            self.assertTrue(payload["available"])
            self.assertEqual(payload["provider"], "grok")
            self.assertEqual(payload["destination"], "本机 Grok")
            config = rss_ai.settings()
            self.assertEqual(config["transport"], "cli")
            response = await GrokSummaryProvider().summarize({"text": "正文"}, config, lambda: captured.setdefault("dispatched", True))
        self.assertEqual(response["parsed"], RESULT)
        self.assertEqual(captured["model"], "test-model")
        self.assertTrue(captured["dispatched"])
        self.assertNotIn("tools", json.dumps(captured))

    async def test_grok_adapter_uses_explicit_settings_no_novel_config_or_tools(self):
        class Client:
            def __init__(self, **kwargs): pass
            async def __aenter__(self): return self
            async def __aexit__(self, *args): pass
            async def post(self, url, *, json, headers):
                self_outer.assertEqual(json["model"], "test-model")
                self_outer.assertEqual(json["search_parameters"], {"mode": "off"})
                self_outer.assertNotIn("tools", json)
                self_outer.assertNotIn("max_tokens", json)
                self_outer.assertEqual(json["response_format"]["type"], "json_schema")
                return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {"content": __import__('json').dumps(RESULT)}}]})
        self_outer = self
        dispatched = []
        config = rss_ai.settings()
        with patch.object(xai_client.httpx, "AsyncClient", Client), patch.object(xai_client, "_novels_settings", side_effect=AssertionError("Novel settings used")), patch.object(xai_client, "_semaphore", asyncio.Semaphore(1)):
            response = await GrokSummaryProvider().summarize({"text": "test"}, config, lambda: dispatched.append(True))
        self.assertEqual(response["parsed"], RESULT)
        self.assertEqual(dispatched, [True])

    async def test_provider_total_timeout_releases_shared_semaphore(self):
        class Client:
            def __init__(self, **kwargs): pass
            async def __aenter__(self): return self
            async def __aexit__(self, *args): pass
            async def post(self, *args, **kwargs): await asyncio.Event().wait()
        semaphore = asyncio.Semaphore(1)
        config = {**rss_ai.settings(), "timeout_seconds": .01}
        with patch.object(xai_client.httpx, "AsyncClient", Client), patch.object(xai_client, "_semaphore", semaphore):
            with self.assertRaises(xai_client.XAIError) as raised:
                await GrokSummaryProvider().summarize({"text": "test"}, config, lambda: None)
        self.assertEqual(raised.exception.status_code, 504)
        self.assertFalse(semaphore.locked())

    async def test_refusal_and_tool_output_are_rejected(self):
        for message in ({"content": json.dumps(RESULT), "tool_calls": [{"id": "bad"}]}, {"content": json.dumps(RESULT), "refusal": "no"}):
            response = httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": message}]})
            with self.assertRaises(xai_client.XAIError):
                xai_client._parse_chat_response(response, {"model": "test"}, {"type": "json_schema"})


if __name__ == "__main__":
    unittest.main()
