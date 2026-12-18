from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from services import article


class LibraryCatalogTests(unittest.TestCase):
    def test_short_file_stats_match_the_body(self):
        content = "这是一篇短文。It has two words."
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "note.md").write_text(content, encoding="utf-8")
            with patch("services.article.ARTICLE_DIR", root):
                listed = article.list_library_articles()
        self.assertEqual(len(listed), 1)
        word_count, minutes = article.library_text_stats(content)
        self.assertEqual(listed[0]["wordCount"], word_count)
        self.assertEqual(listed[0]["readingMinutes"], minutes)
        self.assertFalse(listed[0]["statsEstimated"])
        self.assertEqual(listed[0]["folder"], "")
        self.assertGreater(listed[0]["mtime"], 0)

    def test_catalog_keeps_folder_and_search_reads_body_matches(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "笔记"
            folder.mkdir()
            (folder / "spring.md").write_text("标题无关。\n正文里有猕猴桃。\n", encoding="utf-8")
            (root / "other.md").write_text("另一篇完全不同的内容。", encoding="utf-8")
            with patch("services.article.ARTICLE_DIR", root):
                listed = article.list_library_articles()
                matches = article.search_library_articles("猕猴桃")
        spring = next(item for item in listed if item["name"] == "spring.md")
        self.assertEqual(spring["folder"], "笔记")
        self.assertEqual([item["path"] for item in matches], ["笔记/spring.md"])
        self.assertIn("猕猴桃", matches[0]["snippet"])

    def test_catalog_file_assigns_category_without_moving_the_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "笔记"
            folder.mkdir()
            article_path = folder / "spring.md"
            article_path.write_text("正文", encoding="utf-8")
            with patch("services.article.ARTICLE_DIR", root):
                category = article.create_category("随笔")
                entry = article.set_article_entry("笔记/spring.md", category_id=category["id"], title="春天")
                listed = article.list_library_articles()
                article.delete_library_article("笔记/spring.md")
                after_delete = json.loads((root / "catalog.json").read_text(encoding="utf-8"))
                self.assertTrue(article_path.parent.exists())
                self.assertFalse(article_path.exists())
        self.assertEqual(entry["categoryId"], category["id"])
        self.assertEqual(listed[0]["title"], "春天")
        self.assertEqual(listed[0]["categoryName"], "随笔")
        self.assertEqual(listed[0]["folder"], "笔记")
        self.assertNotIn("笔记/spring.md", after_delete["entries"])

    def test_unknown_category_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "note.md").write_text("正文", encoding="utf-8")
            with patch("services.article.ARTICLE_DIR", root):
                with self.assertRaises(ValueError):
                    article.set_article_entry("note.md", category_id="missing")

    def test_category_lifecycle_preserves_article_and_display_title(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "note.md"
            source.write_text("原始正文", encoding="utf-8")
            with patch("services.article.ARTICLE_DIR", root):
                category = article.create_category("  技术   笔记  ")
                self.assertEqual(category["name"], "技术 笔记")
                article.set_article_entry("note.md", category_id=category["id"], title="阅读笔记")
                article.rename_category(category["id"], "开发")
                self.assertEqual(article.list_library_articles()[0]["categoryName"], "开发")
                article.delete_category(category["id"])
                saved = article.list_library_articles()[0]
                self.assertEqual(saved["categoryId"], "")
                self.assertEqual(saved["categoryName"], "")
                self.assertEqual(saved["title"], "阅读笔记")
                self.assertEqual(source.read_text(encoding="utf-8"), "原始正文")
                self.assertEqual(article.read_article_catalog()["categories"], [])

    def test_category_validation_does_not_change_catalog_on_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch("services.article.ARTICLE_DIR", Path(tmp)):
                first = article.create_category("随笔")
                second = article.create_category("技术")
                before = article.read_article_catalog()
                for name in ["", "  ", "长" * 41, "随笔"]:
                    with self.assertRaises(ValueError):
                        article.create_category(name)
                with self.assertRaises(ValueError):
                    article.rename_category(second["id"], first["name"])
                with self.assertRaises(FileNotFoundError):
                    article.rename_category("missing", "新名称")
                with self.assertRaises(FileNotFoundError):
                    article.delete_category("missing")
                self.assertEqual(article.read_article_catalog(), before)

    def test_long_file_is_estimated_from_a_sample(self):
        sentence = "中文阅读速度测试。"
        content = sentence * 8000
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "long.md").write_text(content, encoding="utf-8")
            with patch("services.article.ARTICLE_DIR", root), patch.object(
                Path, "read_bytes", side_effect=AssertionError("catalog read a full body")
            ):
                listed = article.list_library_articles()
        exact_count, exact_minutes = article.library_text_stats(content)
        self.assertTrue(listed[0]["statsEstimated"])
        self.assertLess(abs(listed[0]["wordCount"] - exact_count) / exact_count, 0.05)
        self.assertLessEqual(abs(listed[0]["readingMinutes"] - exact_minutes), 1)
