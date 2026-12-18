from __future__ import annotations

import json
import sys
import tempfile
import unittest
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from services import rss


RSS_XML = b"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0">
  <channel>
    <title>Test Feed</title>
    <link>https://example.com</link>
    <item>
      <guid>entry-1</guid>
      <title>Hello &amp; World</title>
      <link>https://example.com/entry-1</link>
      <description><![CDATA[<p>Safe <b>summary</b><script>bad()</script></p>]]></description>
      <pubDate>Sun, 30 Aug 2026 08:00:00 GMT</pubDate>
    </item>
  </channel>
</rss>
"""

ATOM_XML = b"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Atom Feed</title>
  <link href="https://example.org" rel="alternate" />
  <entry>
    <id>tag:example.org,2026:1</id>
    <title>Atom entry</title>
    <link href="https://example.org/1" rel="alternate" />
    <updated>2026-08-30T08:00:00Z</updated>
    <summary>Atom summary</summary>
    <author><name>Alice</name></author>
  </entry>
</feed>
"""


class RssServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.feeds_file = root / "rss_feeds.json"
        self.cache_file = root / "rss_cache.json"
        self.path_patches = [
            patch.object(rss, "RSS_FEEDS_FILE", self.feeds_file),
            patch.object(rss, "RSS_CACHE_FILE", self.cache_file),
        ]
        for active_patch in self.path_patches:
            active_patch.start()

    def tearDown(self):
        for active_patch in reversed(self.path_patches):
            active_patch.stop()
        self.temp_dir.cleanup()

    def test_parses_rss_and_removes_dangerous_html(self):
        feed = rss._normalize_feed({"name": "Test", "url": "https://example.com/feed"})
        metadata, items = rss._parse_feed(RSS_XML, feed)
        self.assertEqual(metadata["title"], "Test Feed")
        self.assertEqual(items[0]["title"], "Hello & World")
        self.assertEqual(items[0]["summary"], "Safe summary")
        self.assertIn("<p>", items[0]["contentHtml"])
        self.assertIn("<b>summary</b>", items[0]["contentHtml"])
        self.assertNotIn("<script", items[0]["contentHtml"])
        self.assertNotIn("bad()", items[0]["contentHtml"])
        self.assertTrue(items[0]["id"].startswith("item_"))

    def test_mark_old_unread_scopes_feed_preserves_boundary_and_flags(self):
        feed = rss._normalize_feed({"url": "https://example.com/feed"})
        other = rss._normalize_feed({"url": "https://example.org/feed"})
        rss._write_feeds([feed, other])
        cutoff = "2026-02-28T12:00:00+00:00"
        old = "2026-02-28T11:59:59+00:00"
        rows = [
            {"id": "old", "feedId": feed["id"], "published": old, "isFavorite": True, "readLater": True},
            {"id": "boundary", "feedId": feed["id"], "published": cutoff},
            {"id": "recent", "feedId": feed["id"], "published": "2026-05-01T00:00:00Z"},
            {"id": "other", "feedId": other["id"], "published": old},
            {"id": "archived", "feedId": feed["id"], "published": old, "archived": True},
            {"id": "read", "feedId": feed["id"], "published": old, "isRead": True},
        ]
        rss._write_cache(rows)
        fixed = datetime(2026, 5, 31, 20, tzinfo=timezone(timedelta(hours=8)))
        with patch.object(rss, "datetime", wraps=datetime) as clock:
            clock.now.return_value = fixed
            result = rss.mark_older_unread_read(feed["id"])
            self.assertEqual(rss.mark_older_unread_read(feed["id"])["updated"], 0)
        self.assertEqual(result["updated"], 1)
        self.assertEqual(result["cutoff"], "2026-02-28T20:00:00+08:00")
        saved = {row["id"]: row for row in rss._read_cache()["items"]}
        self.assertTrue(saved["old"]["isRead"])
        self.assertTrue(saved["old"]["isFavorite"])
        self.assertTrue(saved["old"]["readLater"])
        for item_id in ("boundary", "recent", "other", "archived"):
            self.assertFalse(saved[item_id]["isRead"])

    def test_mark_old_unread_date_fallback_and_invalid_dates(self):
        feed = rss._normalize_feed({"url": "https://example.com/feed"})
        rss._write_feeds([feed])
        rss._write_cache([
            {"id": "missing-published", "feedId": feed["id"], "fetchedAt": "2026-01-01T00:00:00Z"},
            {"id": "bad-published", "feedId": feed["id"], "published": "invalid", "fetchedAt": "2026-01-01T00:00:00Z"},
            {"id": "both-bad", "feedId": feed["id"], "published": "invalid", "fetchedAt": "invalid"},
            {"id": "new-published-old-fetch", "feedId": feed["id"], "published": "2026-05-01T00:00:00Z", "fetchedAt": "2026-01-01T00:00:00Z"},
        ])
        with patch.object(rss, "datetime", wraps=datetime) as clock:
            clock.now.return_value = datetime(2026, 5, 31, tzinfo=timezone.utc)
            result = rss.mark_older_unread_read(feed["id"])
        self.assertEqual(result["updated"], 2)
        saved = {row["id"]: row for row in rss._read_cache()["items"]}
        self.assertFalse(saved["both-bad"]["isRead"])
        self.assertFalse(saved["new-published-old-fetch"]["isRead"])

    def test_mark_old_unread_covers_more_than_a_page_or_batch_limit(self):
        feed = rss._normalize_feed({"url": "https://example.com/feed"})
        rss._write_feeds([feed])
        rss._write_cache([{"id": str(i), "feedId": feed["id"], "published": "2025-01-01T00:00:00Z"} for i in range(1005)])
        self.assertEqual(rss.mark_older_unread_read(feed["id"])["updated"], 1005)
        self.assertEqual(rss.list_items(feed_id=feed["id"], status="unread")["total"], 0)

    def test_mark_old_unread_year_leap_day_and_missing_feed(self):
        feed = rss._normalize_feed({"url": "https://example.com/feed"})
        rss._write_feeds([feed])
        for fixed, expected in [
            (datetime(2024, 5, 31, tzinfo=timezone.utc), "2024-02-29"),
            (datetime(2026, 1, 31, tzinfo=timezone.utc), "2025-10-31"),
        ]:
            with patch.object(rss, "datetime", wraps=datetime) as clock:
                clock.now.return_value = fixed
                result = rss.mark_older_unread_read(feed["id"])
            self.assertTrue(result["cutoff"].startswith(expected))
        with self.assertRaises(KeyError):
            rss.mark_older_unread_read("missing")

    def test_mark_old_unread_accepts_each_month_range_and_rejects_invalid_months(self):
        feed = rss._normalize_feed({"url": "https://example.com/feed"})
        rss._write_feeds([feed])
        fixed = datetime(2026, 10, 31, 20, tzinfo=timezone(timedelta(hours=8)))
        for months, date in [(1, "2026-09-30"), (2, "2026-08-31"), (3, "2026-07-31"),
                             (4, "2026-06-30"), (5, "2026-05-31"), (6, "2026-04-30")]:
            cutoff = datetime.fromisoformat(f"{date}T20:00:00+08:00")
            rss._write_cache([
                {"id": "old", "feedId": feed["id"], "published": (cutoff - timedelta(seconds=1)).isoformat()},
                {"id": "boundary", "feedId": feed["id"], "published": cutoff.isoformat()},
            ])
            with patch.object(rss, "datetime", wraps=datetime) as clock:
                clock.now.return_value = fixed
                result = rss.mark_older_unread_read(feed["id"], months)
            self.assertEqual(result["months"], months)
            self.assertEqual(result["cutoff"], cutoff.isoformat())
            self.assertEqual(result["updated"], 1)
            self.assertFalse(rss.get_item("boundary")["isRead"])
        for value in (0, 7, -1, 1.5, True, "3", None):
            with self.assertRaises(rss.RssError):
                rss.mark_older_unread_read(feed["id"], value)

    def test_mark_old_unread_api_requires_existing_feed(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from routers.rss import router
        app = FastAPI()
        app.include_router(router)
        feed = rss._normalize_feed({"url": "https://example.com/feed"})
        rss._write_feeds([feed])
        with TestClient(app) as client:
            self.assertEqual(client.post("/api/rss/feeds/missing/read-older-than-three-months").status_code, 404)
            response = client.post(f"/api/rss/feeds/{feed['id']}/read-older-than-three-months")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["updated"], 0)
            url = f"/api/rss/feeds/{feed['id']}/read-older"
            for months in range(1, 7):
                response = client.post(url, params={"months": months})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["months"], months)
            self.assertEqual(client.post(url).json()["months"], 3)
            for value in (0, 7, "bad", "1.5"):
                self.assertEqual(client.post(url, params={"months": value}).status_code, 422)

    def test_parses_atom(self):
        feed = rss._normalize_feed({"name": "Atom", "url": "https://example.org/feed"})
        metadata, items = rss._parse_feed(ATOM_XML, feed)
        self.assertEqual(metadata["title"], "Atom Feed")
        self.assertEqual(items[0]["author"], "Alice")
        self.assertEqual(items[0]["link"], "https://example.org/1")

    def test_reads_legacy_files_without_manual_migration(self):
        self.feeds_file.write_text(json.dumps({"feeds": [{"name": "Legacy", "url": "https://example.com/feed"}]}), encoding="utf-8")
        self.cache_file.write_text(json.dumps({"items": [{"title": "Old item", "link": "https://example.com/old", "feedName": "Legacy", "feedUrl": "https://example.com/feed"}]}), encoding="utf-8")
        feeds = rss.list_feeds()
        items = rss.list_items()
        self.assertEqual(len(feeds), 1)
        self.assertEqual(feeds[0]["unreadCount"], 1)
        self.assertEqual(items["items"][0]["feedId"], feeds[0]["id"])
        self.assertFalse(items["items"][0]["isRead"])

    def test_refresh_deduplicates_and_preserves_item_state(self):
        feed = rss._normalize_feed({"name": "Test", "url": "https://example.com/feed"})
        rss._write_feeds([feed])
        response = {
            "notModified": False,
            "body": RSS_XML,
            "etag": '"v1"',
            "lastModified": "Sun, 30 Aug 2026 08:00:00 GMT",
        }
        with patch.object(rss, "_fetch", return_value=response):
            first = rss.refresh_feed(feed["id"])
            self.assertEqual(first["newItems"], 1)
            item = rss.list_items()["items"][0]
            rss.update_item(item["id"], {"isFavorite": True, "opened": True})
            second = rss.refresh_feed(feed["id"])
        self.assertEqual(second["newItems"], 0)
        item = rss.list_items(status="favorite")["items"][0]
        self.assertTrue(item["isFavorite"])
        self.assertTrue(item["isRead"])
        self.assertTrue(item["lastReadAt"])

    def test_history_and_favorites_across_clients(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from routers.rss import router
        app = FastAPI()
        app.include_router(router)
        rss._write_cache([{"id": key, "title": key, "published": "2020-01-01T12:00:00Z"}
                          for key in ("a", "b", "c")])
        url = "/api/rss/items"
        with TestClient(app) as first, TestClient(app) as second:
            initial = first.get(url).json()["revision"]
            second.post(url + "/batch", json={"ids": ["a", "b"], "isRead": True}).raise_for_status()
            self.assertEqual(first.get(url + "?status=history").json()["total"], 0)
            with patch.object(rss, "_now", return_value="2026-12-16T15:30:00+00:00"):
                first.patch(url + "/b", json={"opened": True}).raise_for_status()
            with patch.object(rss, "_now", return_value="2026-12-16T16:30:00+00:00"):
                second.patch(url + "/c", json={"opened": True}).raise_for_status()
            second.patch(url + "/c", json={"isFavorite": True}).raise_for_status()
            rss._cache_snapshot.cache_clear()
            snapshot = first.get("/api/rss/reading", params={"revision": initial, "itemId": "c"}).json()
            self.assertNotEqual(snapshot["revision"], initial)
            self.assertTrue(snapshot["selected"]["isFavorite"])
            self.assertTrue(snapshot["selected"]["isRead"])
            self.assertNotIn("contentHtml", snapshot["selected"])
            revision = snapshot["revision"]
            self.assertEqual(first.get("/api/rss/reading", params={"revision": revision}).json(), {"revision": revision})
            history = first.get(url + "?status=history").json()
            self.assertEqual([row["id"] for row in history["items"]], ["c", "b"])
            self.assertEqual(history["counts"]["history"], 2)
            self.assertEqual(first.get(url + "?status=history&date=2026-12-17").json()["total"], 1)
            second.patch(url + "/c", json={"isRead": False}).raise_for_status()
            self.assertEqual(first.get(url + "?status=history").json()["total"], 2)
            self.assertEqual(first.delete("/api/rss/reading/history").json()["cleared"], 2)
            self.assertEqual(second.get(url + "?status=history").json()["total"], 0)
            self.assertEqual(second.get(url + "?status=favorite").json()["total"], 1)
            self.assertTrue(rss.get_item("b")["isRead"])
            self.assertFalse(rss.get_item("c")["isRead"])

    def test_opened_item_survives_ordinary_cache_limit(self):
        with patch.object(rss, "RSS_MAX_ITEMS", 1):
            rss._write_cache([{"id": "new"}, {"id": "seen", "lastReadAt": "2026-12-10T10:00:00Z"}])
            self.assertEqual(rss.list_items(status="history")["items"][0]["id"], "seen")

    def test_rejects_local_network_targets(self):
        local_address = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 80))]
        with patch("services.rss.socket.getaddrinfo", return_value=local_address):
            with self.assertRaisesRegex(rss.RssError, "局域网"):
                rss.validate_public_url("http://localhost/feed")

    def test_sanitizes_html_and_rewrites_relative_urls(self):
        html = rss.sanitize_html(
            '<p>Hi <a href="/post">link</a><a href="javascript:alert(1)">bad</a></p>'
            '<img src="/cover.png" onerror="alert(1)" /><script>x()</script>',
            "https://example.com/feed",
        )
        self.assertIn('href="https://example.com/post"', html)
        self.assertIn('src="https://example.com/cover.png"', html)
        self.assertIn('rel="noopener noreferrer"', html)
        self.assertNotIn("javascript:", html)
        self.assertNotIn("onerror", html)
        self.assertNotIn("<script", html)
        self.assertNotIn("x()", html)
        self.assertIn("bad", html)

    def test_prefers_content_encoded_html(self):
        payload = b"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/">
  <channel>
    <title>Full</title>
    <item>
      <title>Article</title>
      <link>https://example.com/article</link>
      <description>Short teaser</description>
      <content:encoded><![CDATA[<h2>Heading</h2><p>Full <em>body</em>.</p>]]></content:encoded>
    </item>
  </channel>
</rss>
"""
        feed = rss._normalize_feed({"name": "Full", "url": "https://example.com/feed"})
        _, items = rss._parse_feed(payload, feed)
        self.assertEqual(items[0]["summary"], "Short teaser")
        self.assertIn("<h2>Heading</h2>", items[0]["contentHtml"])
        self.assertIn("<em>body</em>", items[0]["contentHtml"])

    def test_export_and_import_opml(self):
        rss._write_feeds([
            rss._normalize_feed({
                "name": "Cool Papers",
                "url": "https://example.com/ai.xml",
                "category": "研究",
                "siteUrl": "https://example.com",
            }),
            rss._normalize_feed({
                "name": "News",
                "url": "https://news.example.org/rss",
                "category": "资讯",
            }),
        ])
        xml = rss.export_opml()
        self.assertIn("<opml", xml)
        self.assertIn('xmlUrl="https://example.com/ai.xml"', xml)
        self.assertIn('text="研究"', xml)
        self.assertIn("Cool Papers", xml)

        rss._write_feeds([])
        public_address = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]
        with patch("services.rss.socket.getaddrinfo", return_value=public_address):
            result = rss.import_opml(xml)
        self.assertEqual(result["imported"], 2)
        self.assertEqual(result["skipped"], 0)
        names = {feed["name"] for feed in rss.list_feeds()}
        self.assertEqual(names, {"Cool Papers", "News"})
        categories = {feed["category"] for feed in rss.list_feeds()}
        self.assertEqual(categories, {"研究", "资讯"})

        with patch("services.rss.socket.getaddrinfo", return_value=public_address):
            again = rss.import_opml(xml)
        self.assertEqual(again["imported"], 0)
        self.assertEqual(again["skipped"], 2)

    def test_import_opml_skips_local_urls(self):
        xml = """<?xml version="1.0"?>
<opml version="2.0"><body>
  <outline text="Local" xmlUrl="http://127.0.0.1/feed" />
  <outline text="Ok" xmlUrl="https://example.com/ok.xml" />
</body></opml>
"""
        local_address = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 80))]
        public_address = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]

        def fake_getaddrinfo(host, port, *args, **kwargs):
            if host in {"127.0.0.1", "localhost"}:
                return local_address
            return public_address

        with patch("services.rss.socket.getaddrinfo", side_effect=fake_getaddrinfo):
            result = rss.import_opml(xml)
        self.assertEqual(result["imported"], 1)
        self.assertEqual(result["failed"], 1)
        self.assertEqual(rss.list_feeds()[0]["url"], "https://example.com/ok.xml")

    def test_failed_feed_retries_with_backoff(self):
        now = datetime.now(timezone.utc)
        due = rss._normalize_feed({
            "name": "Retry",
            "url": "https://example.com/feed",
            "enabled": True,
            "failureCount": 1,
            "refreshIntervalMinutes": 30,
            "lastCheckedAt": (now - timedelta(minutes=6)).isoformat(),
        })
        too_soon = {**due, "lastCheckedAt": (now - timedelta(minutes=2)).isoformat()}
        self.assertEqual(rss.retry_delay_minutes(due), 5)
        self.assertTrue(rss._is_due(due))
        self.assertFalse(rss._is_due(too_soon))

    def test_auto_pauses_after_consecutive_failures_and_force_retry_recovers(self):
        feed = rss._normalize_feed({"name": "Flaky", "url": "https://example.com/feed", "enabled": True})
        rss._write_feeds([feed])
        with patch.object(rss, "RSS_AUTO_PAUSE_FAILURES", 3):
            with patch.object(rss, "_fetch", side_effect=rss.RssError("boom")):
                last = None
                for _ in range(3):
                    last = rss.refresh_feed(feed["id"])
        self.assertFalse(last["success"])
        self.assertTrue(last["autoPaused"])
        stored = rss.list_feeds()[0]
        self.assertFalse(stored["enabled"])
        self.assertTrue(stored["autoPaused"])
        self.assertIn("自动停用", stored["lastError"])

        with patch.object(rss, "_fetch", return_value={"notModified": False, "body": RSS_XML}):
            recovered = rss.refresh_feed(feed["id"], force=True)
        self.assertTrue(recovered["success"])
        stored = rss.list_feeds()[0]
        self.assertTrue(stored["enabled"])
        self.assertFalse(stored["autoPaused"])
        self.assertEqual(stored["failureCount"], 0)

    def test_retry_failed_includes_auto_paused_feeds(self):
        paused = rss._normalize_feed({
            "name": "Paused",
            "url": "https://example.com/a",
            "enabled": False,
            "autoPaused": True,
            "failureCount": 8,
            "lastError": "boom",
        })
        healthy = rss._normalize_feed({"name": "Ok", "url": "https://example.com/b", "enabled": True})
        rss._write_feeds([paused, healthy])
        with patch.object(rss, "_fetch", return_value={"notModified": True, "body": b""}) as fetch:
            result = rss.refresh_all(failed_only=True)
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(len(result["results"]), 1)
        self.assertEqual(result["results"][0]["feedId"], paused["id"])

    def test_category_rename_merge_and_delete(self):
        rss._write_feeds([
            rss._normalize_feed({"name": "A", "url": "https://example.com/a", "category": "研究"}),
            rss._normalize_feed({"name": "B", "url": "https://example.com/b", "category": "资讯"}),
        ])
        created = rss.add_category("收藏")
        self.assertEqual(created["name"], "收藏")
        names = [row["name"] for row in rss.list_categories()]
        self.assertIn("未分类", names)
        self.assertIn("收藏", names)

        renamed = rss.rename_category("研究", "论文")
        self.assertEqual(renamed["feedCount"], 1)
        self.assertEqual(rss.list_feeds()[0]["category"], "论文")
        with self.assertRaisesRegex(rss.RssError, "默认分类"):
            rss.rename_category("未分类", "其它")

        merged = rss.merge_categories("资讯", "论文")
        self.assertEqual(merged["moved"], 1)
        self.assertEqual({feed["category"] for feed in rss.list_feeds()}, {"论文"})
        self.assertNotIn("资讯", [row["name"] for row in rss.list_categories()])

        deleted = rss.delete_category("论文")
        self.assertEqual(deleted["moved"], 2)
        self.assertEqual({feed["category"] for feed in rss.list_feeds()}, {"未分类"})
        with self.assertRaisesRegex(rss.RssError, "默认分类"):
            rss.delete_category("未分类")

    def test_refresh_does_not_resurrect_deleted_feed(self):
        feed = rss._normalize_feed({"url": "https://example.com/feed"})
        rss._write_feeds([feed])
        def fetch(*args):
            rss.delete_feed(feed["id"])
            return {"notModified": False, "body": RSS_XML}
        with patch.object(rss, "_fetch", side_effect=fetch):
            result = rss.refresh_feed(feed["id"])
        self.assertFalse(result["success"])
        self.assertEqual(rss.list_feeds(), [])
        self.assertEqual(rss.list_items()["items"], [])

    def test_refresh_merges_latest_feed_and_item_state(self):
        feed = rss._normalize_feed({"name": "Test", "url": "https://example.com/feed"})
        rss._write_feeds([feed])
        _, items = rss._parse_feed(RSS_XML, feed)
        rss._write_cache(items)
        def fetch(*args):
            rss.update_feed(feed["id"], {"name": "Renamed", "category": "News", "enabled": False})
            rss.update_item(items[0]["id"], {"isRead": True, "isFavorite": True})
            return {"notModified": False, "body": RSS_XML}
        with patch.object(rss, "_fetch", side_effect=fetch):
            rss.refresh_feed(feed["id"])
        stored = rss.list_feeds()[0]
        self.assertEqual(stored["name"], "Renamed")
        self.assertEqual(stored["category"], "News")
        self.assertFalse(stored["enabled"])
        item = rss.get_item(items[0]["id"])
        self.assertTrue(item["isRead"])
        self.assertTrue(item["isFavorite"])

    def test_url_change_resets_validators_and_discards_inflight_response(self):
        feed = rss._normalize_feed({"url": "https://example.com/feed", "etag": "old", "lastModified": "old", "failureCount": 3})
        rss._write_feeds([feed])
        def fetch(*args):
            with patch.object(rss, "validate_public_url", side_effect=lambda url: url):
                rss.update_feed(feed["id"], {"url": "https://example.org/new"})
            return {"notModified": False, "body": RSS_XML}
        with patch.object(rss, "_fetch", side_effect=fetch):
            result = rss.refresh_feed(feed["id"])
        self.assertFalse(result["success"])
        stored = rss.list_feeds()[0]
        self.assertIsNone(stored["etag"])
        self.assertIsNone(stored["lastModified"])
        self.assertEqual(stored["failureCount"], 0)
        self.assertEqual(rss.list_items()["total"], 0)

    def test_retention_protects_favorite_and_read_later(self):
        rows = [{"id": str(i), "title": str(i)} for i in range(4)]
        rows.extend([{"id": "favorite", "isFavorite": True}, {"id": "later", "readLater": True}])
        with patch.object(rss, "RSS_MAX_ITEMS", 2):
            rss._write_cache(rows)
        self.assertEqual({item["id"] for item in rss._read_cache()["items"]}, {"0", "1", "favorite", "later"})

    def test_concurrent_item_updates_preserve_both_changes(self):
        rss._write_cache([{"id": "one", "title": "one"}])
        barrier = threading.Barrier(2)
        def update(changes):
            barrier.wait(timeout=3)
            return rss.update_item("one", changes)
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(update, changes) for changes in ({"isRead": True}, {"isFavorite": True})]
            for future in futures:
                future.result(timeout=5)
        item = rss.get_item("one")
        self.assertTrue(item["isRead"])
        self.assertTrue(item["isFavorite"])

    def test_same_feed_refresh_is_not_duplicated(self):
        feed = rss._normalize_feed({"url": "https://example.com/feed"})
        rss._write_feeds([feed])
        entered, release = threading.Event(), threading.Event()
        def fetch(*args):
            entered.set()
            self.assertTrue(release.wait(timeout=5))
            return {"notModified": True}
        with patch.object(rss, "_fetch", side_effect=fetch) as mocked:
            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(rss.refresh_feed, feed["id"])
                try:
                    self.assertTrue(entered.wait(timeout=3))
                    self.assertTrue(rss.refresh_feed(feed["id"])["skipped"])
                finally:
                    release.set()
                self.assertTrue(future.result(timeout=5)["success"])
            self.assertEqual(mocked.call_count, 1)

    def test_list_can_exclude_content_and_detail_remains_sanitized(self):
        rss._write_cache([{"id": "one", "contentHtml": "<p>Hello</p><script>bad()</script>"}])
        self.assertNotIn("contentHtml", rss.list_items(include_content=False)["items"][0])
        self.assertEqual(rss.get_item("one")["contentHtml"], "<p>Hello</p>")
        with self.assertRaises(KeyError):
            rss.get_item("missing")

    def test_list_api_filters_by_beijing_date_before_paginating(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from routers.rss import router

        rss._write_cache([
            {"id": "previous-day", "title": "News", "published": "2026-11-11T15:59:59Z", "fetchedAt": "2026-11-12T03:00:00Z"},
            {"id": "midnight", "title": "News", "published": "2026-11-11T16:00:00Z"},
            {"id": "fallback", "title": "News", "published": "invalid", "fetchedAt": "2026-11-12T11:30:00+08:00"},
            {"id": "read", "title": "News", "published": "2026-11-12T04:00:00Z", "isRead": True},
            {"id": "different-keyword", "title": "Elsewhere", "published": "2026-11-12T05:00:00Z"},
            {"id": "next-day", "title": "News", "published": "2026-11-12T16:00:00Z"},
            {"id": "undated", "title": "News"},
        ])
        app = FastAPI()
        app.include_router(router)
        with TestClient(app) as client:
            url = "/api/rss/items"
            params = {"date": "2026-11-12", "status": "unread", "keyword": "news", "pageSize": 1}
            for page, expected_id in [(1, "fallback"), (2, "midnight")]:
                response = client.get(url, params={**params, "page": page})
                self.assertEqual(response.status_code, 200)
                result = response.json()
                self.assertEqual(result["total"], 2)
                self.assertEqual(result["counts"]["unread"], 6)
                self.assertEqual(result["items"][0]["id"], expected_id)
                self.assertEqual(result["items"][0]["date"], "2026-11-12")
            result = client.get(url).json()["items"]
            self.assertEqual(result[0]["date"], "2026-11-13")
            self.assertEqual(result[-2]["date"], "2026-11-11")
            self.assertEqual(result[-1]["id"], "undated")
            self.assertIsNone(result[-1]["date"])
            self.assertEqual(client.get(url, params={"date": "2026-02-30"}).status_code, 422)

    def test_refresh_all_fetches_different_feeds_concurrently(self):
        rss._write_feeds([rss._normalize_feed({"url": f"https://example.com/{i}"}) for i in range(3)])
        barrier = threading.Barrier(3)
        def fetch(*args):
            barrier.wait(timeout=3)
            return {"notModified": True}
        with patch.object(rss, "_fetch", side_effect=fetch):
            result = rss.refresh_all()
        self.assertTrue(result["success"])
        self.assertEqual(len(result["results"]), 3)

    def test_cached_snapshot_isolated_and_invalidated_on_write(self):
        rss._write_cache([{"id": "one", "contentHtml": "<p>body</p>"}])
        with patch.object(rss, "_normalize_item", wraps=rss._normalize_item) as normalize:
            first = rss._read_cache()
            first["items"][0]["isFavorite"] = True
            second = rss._read_cache()
            self.assertFalse(second["items"][0]["isFavorite"])
            self.assertEqual(normalize.call_count, 1)
            rss.update_item("one", {"isRead": True})
            self.assertTrue(rss.get_item("one")["isRead"])
            self.assertEqual(normalize.call_count, 2)

    def test_background_job_returns_before_fetch_and_reuses_running_job(self):
        feed = rss._normalize_feed({"url": "https://example.com/feed"})
        rss._write_feeds([feed])
        entered, release, finished = threading.Event(), threading.Event(), threading.Event()
        original = rss.refresh_all
        def fetch(*args):
            entered.set()
            release.wait(timeout=5)
            return {"notModified": True}
        def run(*args):
            try:
                return original(*args)
            finally:
                finished.set()
        with patch.object(rss, "_fetch", side_effect=fetch), patch.object(rss, "refresh_all", side_effect=run):
            job = rss.start_refresh_job()
            try:
                self.assertEqual(job["state"], "running")
                self.assertTrue(entered.wait(timeout=3))
                self.assertEqual(rss.start_refresh_job()["id"], job["id"])
                self.assertEqual(rss.refresh_job(job["id"])["activeFeedIds"], [feed["id"]])
            finally:
                release.set()
                self.assertTrue(finished.wait(timeout=5))
        deadline = time.monotonic() + 3
        while rss.refresh_job(job["id"])["state"] == "running" and time.monotonic() < deadline:
            time.sleep(0.01)
        final = rss.refresh_job(job["id"])
        self.assertEqual(final["state"], "complete")
        self.assertTrue(final["result"]["success"])


if __name__ == "__main__":
    unittest.main()
