from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from services import article


class ArticleUploadTests(unittest.TestCase):
    def test_upload_endpoint_accepts_multipart_metadata(self):
        import json
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from routers.article import router

        app = FastAPI()
        app.include_router(router)
        with tempfile.TemporaryDirectory() as tmp, patch("services.article.ARTICLE_DIR", Path(tmp)), TestClient(app) as client:
            response = client.post("/api/articles/library/upload", files=[("files", ("note.md", b"body", "text/markdown"))], data={"metadata": json.dumps({"note.md": {"title": "逻辑标题", "author": "作者"}})})
            self.assertEqual(response.status_code, 200)
            saved = client.get("/api/articles/library/catalog").json()["articles"][0]
            self.assertEqual(saved["title"], "逻辑标题")
            self.assertEqual(saved["author"], "作者")
            edited = client.put('/api/articles/library/entry/note.md', json={"title": "修改标题", "author": "新作者", "categoryId": ""})
            self.assertEqual(edited.status_code, 200)
            self.assertEqual(edited.json()["entry"]["author"], "新作者")
            self.assertEqual((Path(tmp) / "note.md").read_text(encoding="utf-8"), "body")
            for body in [{"title": "   "}, {"title": "长" * 121}, {"author": "长" * 81}]:
                self.assertIn(client.put('/api/articles/library/entry/note.md', json=body).status_code, [400, 422])
            self.assertEqual(client.get('/api/articles/library/catalog').json()["articles"][0]["author"], "新作者")
            for metadata in ["{", "[]", '{"bad.md":{"categoryId":"missing"}}']:
                invalid = client.post("/api/articles/library/upload", files=[("files", ("bad.md", b"body", "text/markdown"))], data={"metadata": metadata})
                self.assertEqual(invalid.status_code, 400)
                self.assertFalse((Path(tmp) / "bad.md").exists())

    def test_upload_metadata_follows_renamed_file_and_is_searchable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "essay.md").write_text("旧正文", encoding="utf-8")
            with patch("services.article.ARTICLE_DIR", root):
                category = article.create_category("文学")
                result = article.import_library_uploads(
                    [("essay.md", "新正文".encode()), ("essay.png", b"cover"), ("other.txt", b"other")],
                    metadata={"essay.md": {"title": "逻辑标题", "author": "  作者   甲  ", "categoryId": category["id"]}, "other.txt": {"title": "另一篇", "author": "乙"}},
                )
                listed = {item["path"]: item for item in article.list_library_articles()}
                saved = listed["essay 2.md"]
                self.assertEqual(saved["title"], "逻辑标题")
                self.assertEqual(saved["author"], "作者 甲")
                self.assertEqual(saved["categoryName"], "文学")
                self.assertEqual(saved["imagePath"], "essay 2.png")
                self.assertEqual(listed["essay.md"]["author"], "")
                self.assertEqual(listed["other.txt"]["author"], "乙")
                self.assertEqual(article.search_library_articles("作者 甲")[0]["path"], "essay 2.md")
                article.rename_category(category["id"], "随笔")
                article.delete_category(category["id"])
                self.assertEqual(article.read_article_catalog()["entries"]["essay 2.md"]["author"], "作者 甲")
                self.assertEqual(len(result["saved"]), 2)

    def test_invalid_metadata_is_rejected_before_writing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("services.article.ARTICLE_DIR", root):
                for metadata in [[], {"note.md": []}, {"note.md": {"author": 123}}, {"note.md": {"author": "长" * 81}}, {"note.md": {"title": "长" * 121}}, {"note.md": {"categoryId": "missing"}}]:
                    with self.subTest(metadata=metadata), self.assertRaises(ValueError):
                        article.import_library_uploads([("note.md", b"text")], metadata=metadata)
                    self.assertFalse((root / "note.md").exists())

    def test_upload_saves_text_and_matching_cover_without_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "spring.md").write_text("旧正文", encoding="utf-8")
            (root / "spring.png").write_bytes(b"old-cover")
            with patch("services.article.ARTICLE_DIR", root):
                result = article.import_library_uploads([
                    ("../../spring.md", "新正文".encode("utf-8")),
                    ("spring.png", b"new-cover"),
                    ("note.txt", "中文笔记".encode("gb18030")),
                    ("note.jpg", b"jpg-cover"),
                    ("alone.png", b"no-article"),
                    ("slides.exe", b"nope"),
                    ("empty.md", b"  \n"),
                ])
            self.assertEqual((root / "spring.md").read_text(encoding="utf-8"), "旧正文")
            self.assertEqual((root / "spring.png").read_bytes(), b"old-cover")
            saved = {item["name"] for item in result["saved"]}
            self.assertIn("spring 2.md", saved)
            self.assertIn("note.txt", saved)
            self.assertEqual((root / "spring 2.md").read_text(encoding="utf-8"), "新正文")
            self.assertEqual((root / "spring 2.png").read_bytes(), b"new-cover")
            self.assertEqual((root / "note.txt").read_text(encoding="utf-8"), "中文笔记")
            self.assertEqual((root / "note.jpg").read_bytes(), b"jpg-cover")
            self.assertFalse((root / "secret.md").exists())
            self.assertFalse((root / "alone.png").exists())
            reasons = {item["reason"] for item in result["skipped"]}
            self.assertIn("没有同名文章，封面未保存", reasons)
            self.assertIn("只支持 TXT、Markdown 和封面图片", reasons)
            self.assertIn("文件是空的", reasons)
            self.assertTrue(any(item["to"] == "spring 2.md" for item in result["renamed"]))

    def test_cover_upload_replaces_an_existing_article_cover(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "essay.md").write_text("正文", encoding="utf-8")
            (root / "essay.png").write_bytes(b"png")
            with patch("services.article.ARTICLE_DIR", root):
                result = article.import_library_uploads([("essay.webp", b"webp")])
            self.assertEqual(result["saved"], [])
            self.assertEqual((root / "essay.webp").read_bytes(), b"webp")
            self.assertFalse((root / "essay.png").exists())
            self.assertEqual(result["covers"][0]["article"], "essay.md")


if __name__ == "__main__":
    unittest.main()
