from __future__ import annotations

import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from services import search


class SearchHelperTests(unittest.TestCase):
    def test_score_prefers_title_matches(self):
        self.assertGreater(search.score_match("bbc", "BBC 中文", ""), search.score_match("bbc", "其它", "bbc 出现在正文"))
        self.assertEqual(search.score_match("solidot", "Solidot", ""), 100)
        self.assertEqual(search.score_match("soli", "Solidot", ""), 86)
        self.assertEqual(search.score_match("missing", "标题", "摘要"), 0)

    def test_snippet_centers_on_query(self):
        text = "前面的铺垫内容 少数派 后面还有更多说明文字用于截取"
        snippet = search.make_snippet(text, "少数派")
        self.assertIn("少数派", snippet)

    def test_search_aggregates_sources(self):
        videos = {"videos": [{"fileName": "demo.mp4", "title": "Alpha 演示", "author": "Ada"}]}
        rss_items = {"items": [{"id": "item_1", "title": "Alpha 快讯", "summary": "简讯", "author": "编辑", "feedName": "少数派"}]}
        with patch("services.video.read_video_info", return_value=videos), patch(
            "services.search.read_json_file", return_value=rss_items
        ), patch.dict(
            search._SEARCHERS,
            {
                "video": search._search_videos,
                "rss": search._search_rss,
            },
            clear=True,
        ):
            result = search.search("Alpha", types=["video", "rss"], per_type=5)
        types = {item["type"] for item in result["items"]}
        self.assertEqual(result["total"], 2)
        self.assertEqual(types, {"video", "rss"})
        self.assertTrue(result["items"][0]["href"].startswith("/"))

    def test_novel_is_registered(self):
        self.assertIn("novel", search.TYPE_META)
        self.assertIn("novel", search._SEARCHERS)
        self.assertEqual(search.TYPE_META["novel"]["label"], "小说")
        self.assertIn("novel", search.DEFAULT_TYPES)

    def test_search_novels_matches_title_and_body(self):
        root = Path(tempfile.mkdtemp())
        (root / "p1" / "chapters").mkdir(parents=True)
        (root / "p1" / "chapters" / "001.md").write_text("雾先从河面上站起来。", encoding="utf-8")
        with sqlite3.connect(root / "novels.db") as connection:
            connection.executescript(
                """
                CREATE TABLE projects (
                    id TEXT PRIMARY KEY,
                    title TEXT,
                    genre TEXT,
                    premise TEXT
                );
                CREATE TABLE chapters (
                    id TEXT PRIMARY KEY,
                    title TEXT,
                    summary TEXT,
                    notes TEXT,
                    body_path TEXT,
                    order_index INTEGER,
                    project_id TEXT
                );
                INSERT INTO projects VALUES ('p1', '夜航船', '都市奇幻', '过期船票');
                INSERT INTO chapters VALUES (
                    'c1', '渡口', '发现船票', '', 'chapters/001.md', 0, 'p1'
                );
                """
            )
        with patch("services.search.NOVEL_DIR", root):
            by_title = search._search_novels("夜航船", 8)
            by_body = search._search_novels("雾先", 8)
            missing = search._search_novels("不存在的词", 8)
        titles = {item["title"] for item in by_title}
        self.assertIn("夜航船", titles)
        self.assertTrue(any(item["href"] == "/novel/p1" for item in by_title))
        self.assertTrue(any(item["href"] == "/novel/p1/write/c1" for item in by_body))
        self.assertEqual(by_body[0]["type"], "novel")
        self.assertEqual(by_body[0]["typeLabel"], "小说")
        self.assertEqual(missing, [])

    def test_search_novels_missing_db(self):
        with patch("services.search.NOVEL_DIR", Path(tempfile.mkdtemp())):
            self.assertEqual(search._search_novels("夜航船", 8), [])


if __name__ == "__main__":
    unittest.main()
