import asyncio
import copy
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import httpx
from fastapi import FastAPI
from models.rss_papers import ClassifyRequest
from routers.rss import router as rss_router
from routers.rss_papers import router
from services import rss, rss_ai, rss_grok_cli, rss_papers
from services.rss_ai_store import SummaryStore, StoreError
from services.rss_papers_store import PaperStore


class PaperClassificationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.feeds_path, self.cache_path = root / "feeds.json", root / "cache.json"
        self.feed = rss._normalize_feed({"url": "https://papers.cool/arxiv/cs.AI/feed", "name": "Papers"})
        self.other = rss._normalize_feed({"url": "https://example.org/feed", "name": "Other"})
        self.feeds_path.write_text(json.dumps({"feeds": [self.feed, self.other]}), encoding="utf-8")
        self.rows = [{"id": f"p{i}", "feedId": self.feed["id"], "feedName": "Papers", "feedUrl": self.feed["url"],
                      "title": f"Agent planning {i}", "summary": "We study agent planning with tools and evaluate a new method.",
                      "contentHtml": "<p>Abstract</p>", "link": f"https://papers.cool/arxiv/2611.{i}",
                      "published": "2026-11-23T00:00:00+00:00", "isRead": False, "archived": False,
                      "isFavorite": False, "readLater": False, "author": ""} for i in range(12)]
        self.save_rows()
        self.store = PaperStore(root / "papers.sqlite3")
        self.quota = SummaryStore(root / "ai.sqlite3")
        self.config = {"enabled": True, "provider": "grok_api", "model": "test-model", "transport": "cli",
                       "fingerprint": "test", "consent_token": "consent", "max_input_chars": 12000,
                       "context_tokens": 32768, "wait_seconds": 2, "timeout_seconds": 5,
                       "daily_limit": 50, "max_pending": 5, "allowed_origins": []}
        self.calls = []
        self.real_call_model = rss_papers.call_model
        self.patches = [patch.object(rss, "RSS_FEEDS_FILE", self.feeds_path), patch.object(rss, "RSS_CACHE_FILE", self.cache_path),
                        patch.object(rss_papers, "store", self.store), patch.object(rss_ai, "store", self.quota),
                        patch.object(rss_ai, "settings", side_effect=lambda: copy.deepcopy(self.config)),
                        patch.object(rss_ai, "status", return_value={"available": True, "consentToken": "consent"}),
                        patch.object(rss_ai, "_slot", asyncio.Semaphore(1)),
                        patch.object(rss_papers, "call_model", self.model)]
        for p in self.patches:
            p.start()
        app = FastAPI()
        app.include_router(router)
        app.include_router(rss_router)
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")

    async def asyncTearDown(self):
        await rss_papers.stop()
        await self.client.aclose()
        for p in reversed(self.patches):
            p.stop()
        self.temp.cleanup()

    def save_rows(self):
        self.cache_path.write_text(json.dumps({"items": self.rows}), encoding="utf-8")

    def request(self, **kwargs):
        return ClassifyRequest(feedId=self.feed["id"], consent=True, consentToken="consent", **kwargs)

    def output(self, papers):
        return {"finish_reason": "stop", "parsed": {"items": [
            {"id": p["id"], "titleZh": "智能体规划", "takeaway": "论文提出一种智能体规划方法。", "topics": ["agents", "reasoning"]}
            for p in papers]}}

    async def model(self, papers, config, dispatch):
        dispatch()
        self.calls.append(copy.deepcopy(papers))
        return self.output(papers)

    async def run_job(self, **kwargs):
        result = await rss_papers.submit(self.request(**kwargs))
        await asyncio.gather(*list(rss_papers._tasks.values()))
        return self.store.read_job(result["job"]["id"]) if result["job"] else None

    async def test_reads_do_not_create_database_or_call_grok(self):
        status = rss_papers.overview(self.feed["id"])
        result = rss.list_items(feed_id=self.feed["id"], include_content=False)
        self.assertEqual(status["pending"], 12)
        self.assertEqual(result["paperTopics"]["unclassified"], 12)
        self.assertEqual(self.calls, [])
        self.assertFalse(self.store.path.exists())
        self.assertFalse(self.quota.path.exists())

    async def test_batching_persistence_and_repeat_skips_completed(self):
        job = await self.run_job(limit=10)
        self.assertEqual((job["state"], job["completed"], job["batches"]), ("succeeded", 10, 2))
        self.assertEqual([len(call) for call in self.calls], [8, 2])
        self.assertEqual(len(self.store.records()), 10)
        await self.run_job(limit=100)
        self.assertEqual(len(self.store.records()), 12)
        self.assertIsNone(await self.run_job())
        self.assertEqual(len(self.calls), 3)

    async def test_topic_filter_before_pagination_and_chinese_search(self):
        await self.run_job(limit=10)
        result = rss.list_items(feed_id=self.feed["id"], paper_topic="agents", page_size=3, page=2, include_content=False)
        self.assertEqual(result["total"], 10)
        self.assertEqual(len(result["items"]), 3)
        self.assertEqual(result["paperTopics"]["agents"], 10)
        self.assertEqual(result["paperTopics"]["reasoning"], 10)
        self.assertNotIn("contentHtml", result["items"][0])
        self.assertEqual(rss.list_items(paper_topic="unclassified")["total"], 2)
        self.assertEqual(rss.list_items(keyword="智能体规划")["total"], 10)
        self.assertFalse(any(row["isRead"] for row in rss._read_cache()["items"]))

    async def test_abstract_changes_invalidate_tags_and_are_reclassified(self):
        await self.run_job(limit=1)
        self.rows[0]["summary"] += " A changed abstract."
        self.save_rows()
        self.assertEqual(rss.list_items(paper_topic="agents")["total"], 0)
        await self.run_job(limit=1)
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(self.calls[1][0]["id"], "p0")

    async def test_scope_unread_date_and_missing_abstract(self):
        self.rows[0]["isRead"] = True
        self.rows[1]["archived"] = True
        self.rows[2]["published"] = "2026-11-22T00:00:00+00:00"
        self.rows[3]["summary"] = ""
        self.rows[3]["contentHtml"] = ""
        self.rows[4]["feedId"] = self.other["id"]
        self.save_rows()
        job = await self.run_job(date=date(2026, 11, 23))
        self.assertEqual(job["completed"], 7)

    async def test_daily_quota_stops_between_batches_and_keeps_progress(self):
        self.config["daily_limit"] = 1
        job = await self.run_job(limit=12)
        self.assertEqual(job["state"], "failed")
        self.assertEqual(job["errorCode"], "daily_limit")
        self.assertEqual(job["completed"], 8)
        self.assertEqual(len(self.calls), 1)
        self.config["daily_limit"] = 50
        resumed = await self.run_job()
        self.assertEqual(resumed["completed"], 4)

    async def test_incomplete_duplicate_unknown_ids_and_invalid_topics_save_nothing(self):
        for fault in ("missing", "duplicate", "unknown", "topic", "truncated"):
            async def bad(papers, config, dispatch):
                dispatch()
                response = self.output(papers)
                items = response["parsed"]["items"]
                if fault == "missing": items.pop()
                if fault == "duplicate": items[1]["id"] = items[0]["id"]
                if fault == "unknown": items[0]["id"] = "unrequested"
                if fault == "topic": items[0]["topics"] = ["invented"]
                if fault == "truncated": response["finish_reason"] = "length"
                return response
            with patch.object(rss_papers, "call_model", bad):
                job = await self.run_job(limit=2)
            self.assertEqual(job["errorCode"], "invalid_output", fault)
            self.assertEqual(self.store.records(), {}, fault)

    async def test_changed_content_during_request_is_not_saved(self):
        async def changing(papers, config, dispatch):
            dispatch()
            self.rows[0]["summary"] += " changed"
            self.save_rows()
            return self.output(papers)
        with patch.object(rss_papers, "call_model", changing):
            job = await self.run_job(limit=2)
        self.assertEqual((job["completed"], job["skipped"]), (1, 1))
        self.assertNotIn("p0", self.store.records())

    async def test_config_change_during_request_discards_batch(self):
        async def changing(papers, config, dispatch):
            dispatch()
            self.config["enabled"] = False
            return self.output(papers)
        with patch.object(rss_papers, "call_model", changing):
            job = await self.run_job(limit=2)
        self.assertEqual(job["errorCode"], "config_changed")
        self.assertEqual(self.store.records(), {})

    async def test_cancel_and_duplicate_submission(self):
        entered, release = asyncio.Event(), asyncio.Event()
        async def waiting(papers, config, dispatch):
            dispatch()
            entered.set()
            await release.wait()
            return self.output(papers)
        with patch.object(rss_papers, "call_model", waiting):
            result = await rss_papers.submit(self.request())
            await asyncio.wait_for(entered.wait(), 2)
            with self.assertRaises(StoreError):
                await rss_papers.submit(self.request())
            job = await rss_papers.cancel(result["job"]["id"])
        self.assertEqual(job["state"], "cancelled")
        self.assertEqual(self.store.records(), {})
        self.assertFalse(rss_ai._slot.locked())

    async def test_restart_keeps_saved_results_and_marks_running_job_interrupted(self):
        await self.run_job(limit=1)
        job = self.store.create(self.feed["id"], 10)
        self.store.recover()
        self.assertEqual(self.store.read_job(job["id"])["state"], "interrupted")
        self.assertEqual(len(self.store.records()), 1)

    async def test_api_consent_origin_unsupported_feed_and_invalid_filter(self):
        body = self.request().model_dump(mode="json")
        response = await self.client.post("/api/rss/papers/jobs", json=body)
        self.assertEqual(response.status_code, 403)
        headers = {"X-RSS-AI-Request": "1"}
        response = await self.client.post("/api/rss/papers/jobs", json=body, headers={**headers, "Origin": "https://untrusted.test"})
        self.assertEqual(response.status_code, 403)
        for change in ({"consent": False}, {"consentToken": "old"}, {"feedId": self.other["id"]}, {"limit": 1001}):
            response = await self.client.post("/api/rss/papers/jobs", json={**body, **change}, headers=headers)
            self.assertEqual(response.status_code, 422)
        response = await self.client.get("/api/rss/items?paperTopic=made-up")
        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.calls, [])

    async def test_combined_utf8_budget_and_truncation(self):
        self.config["max_input_chars"] = 1800
        self.rows[0]["summary"] = "中文摘要。" * 1000
        chunks = list(rss_papers.batches(self.rows[:2], self.config))
        self.assertTrue(chunks[0][0]["inputTruncated"])
        for chunk in chunks:
            size = len(json.dumps({"papers": [entry["source"] for entry in chunk]}, ensure_ascii=False).encode())
            self.assertLessEqual(size, 1800)

    async def test_cli_and_api_transport_use_same_schema_and_no_tools(self):
        called = []
        async def cli(*args, **kwargs):
            called.append((args, kwargs))
            return self.output(args[0]["papers"])
        with patch.object(rss_grok_cli, "structured", cli):
            await self.real_call_model([rss_papers.source(self.rows[0])], self.config, lambda: None)
        self.assertEqual(called[0][1]["direct_key"], "items")
        async def api(**kwargs):
            called.append(kwargs)
            return self.output([])
        with patch.object(rss_papers.xai_client, "chat", api):
            await self.real_call_model([], {**self.config, "transport": "api"}, lambda: None)
        self.assertEqual(called[1]["response_format"]["json_schema"]["schema"], called[0][0][3])
        self.assertNotIn("tools", called[1])
