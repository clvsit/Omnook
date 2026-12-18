from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from services import rss
from services import rss_article


RSS_XML = """<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0">
  <channel>
    <title>Test Feed</title>
    <link>https://example.com</link>
    <item>
      <guid>entry-1</guid>
      <title>Hello &amp; World</title>
      <link>https://example.com/entry-1</link>
      <author>Ada</author>
      <description><![CDATA[<p>Safe <b>summary</b></p><p><img src="https://cdn.example.com/cover.jpg" alt="封面"></p>]]></description>
      <pubDate>Sun, 30 Aug 2026 08:00:00 GMT</pubDate>
    </item>
  </channel>
</rss>
""".encode("utf-8")


class RssArticleTests(unittest.TestCase):
    def test_html_becomes_markdown(self):
        text, image = rss_article.html_to_markdown(
            '<p>你好 <strong>世界</strong></p><ul><li>一</li><li>二</li></ul>'
            '<p><a href="https://example.com/a">链接</a></p>'
            '<p><img src="https://cdn.example.com/a.jpg" alt="封面"></p>'
        )
        self.assertIn("你好 **世界**", text)
        self.assertIn("- 一", text)
        self.assertIn("- 二", text)
        self.assertIn("[链接](https://example.com/a)", text)
        self.assertEqual(image, "https://cdn.example.com/a.jpg")

    def test_plain_summary_keeps_literal_markup(self):
        text, image = rss_article.render_article({"summary": "见 <b>原文</b>", "feedName": "Test"})
        self.assertIn("见 <b>原文</b>", text)
        self.assertNotIn("**原文**", text)
        self.assertIn("来自「Test」", text)
        self.assertIsNone(image)

    def test_empty_item_uses_a_placeholder(self):
        text, image = rss_article.render_article({})
        self.assertEqual(text, "这条订阅没有提供正文。\n")
        self.assertIsNone(image)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.articles = root / "articles"
        self.articles.mkdir()
        self.patches = [
            patch.object(rss, "RSS_FEEDS_FILE", root / "rss_feeds.json"),
            patch.object(rss, "RSS_CACHE_FILE", root / "rss_cache.json"),
            patch.object(rss_article.article, "ARTICLE_DIR", self.articles),
        ]
        for active in self.patches:
            active.start()
        rss._cache_snapshot.cache_clear()

    def tearDown(self):
        for active in reversed(self.patches):
            active.stop()
        rss._cache_snapshot.cache_clear()
        self.temp.cleanup()

    def _seed_item(self):
        feed = rss._normalize_feed({"name": "Test", "url": "https://example.com/feed"})
        rss._write_feeds([feed])
        with patch.object(rss, "_fetch", return_value={"notModified": False, "body": RSS_XML, "etag": '"v1"'}):
            rss.refresh_feed(feed["id"])
        return feed, rss.list_items()["items"][0]

    def test_save_writes_markdown_once_and_survives_refresh(self):
        feed, item = self._seed_item()
        png = b"\x89PNG\r\n\x1a\ncover"
        with patch.object(rss_article, "download_cover", return_value=(".png", png)):
            saved = rss_article.save_item(item["id"])
        self.assertFalse(saved["alreadySaved"])
        path = self.articles / saved["path"]
        body = path.read_text(encoding="utf-8")
        self.assertIn("来自「Test」", body)
        self.assertIn("> Ada", body)
        self.assertIn("[阅读原文](https://example.com/entry-1)", body)
        self.assertIn("**summary**", body)
        self.assertNotIn("cdn.example.com/cover.jpg", body)
        self.assertEqual(path.with_suffix(".png").read_bytes(), png)
        again = rss_article.save_item(item["id"])
        self.assertTrue(again["alreadySaved"])
        self.assertEqual(again["path"], saved["path"])
        self.assertEqual(list(self.articles.glob("*.md")), [path])
        with patch.object(rss, "_fetch", return_value={"notModified": False, "body": RSS_XML, "etag": '"v2"'}):
            rss.refresh_feed(feed["id"])
        kept = rss.get_item(item["id"])
        self.assertEqual(kept["articlePath"], saved["path"])

    def test_existing_title_is_not_overwritten_and_a_deleted_file_can_be_saved_again(self):
        _feed, item = self._seed_item()
        (self.articles / "Hello & World.md").write_text("旧正文\n", encoding="utf-8")
        with patch.object(rss_article, "download_cover", return_value=None):
            saved = rss_article.save_item(item["id"])
        self.assertEqual(saved["path"], "Hello & World 2.md")
        self.assertEqual((self.articles / "Hello & World.md").read_text(encoding="utf-8"), "旧正文\n")
        (self.articles / saved["path"]).unlink()
        with patch.object(rss_article, "download_cover", return_value=None):
            restored = rss_article.save_item(item["id"])
        self.assertFalse(restored["alreadySaved"])
        self.assertTrue((self.articles / restored["path"]).is_file())

    def test_missing_item_is_rejected(self):
        with self.assertRaises(KeyError):
            rss_article.save_item("missing")


if __name__ == "__main__":
    unittest.main()
