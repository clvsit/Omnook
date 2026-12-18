import hashlib
import io
import json
import socket
import sys
import unittest
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import FastAPI, HTTPException
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from booklight import imports, library, reader, study, topics, sources, web_content
from booklight.article_extract import extract_semantic
from booklight.models import Base, Book, Chapter, ContentInfo, Highlight, ImportDraft, Library, Note, Paragraph, ReadingState, ReviewCard, Shelf, ShelfBook
from booklight.providers import ProviderAnswer, ProviderCitation


def run(coroutine):
    try:
        coroutine.send(None)
    except StopIteration as result:
        return result.value
    raise AssertionError("Unexpected asynchronous I/O in fixture")


def epub_bytes():
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr("mimetype", "application/epub+zip")
        archive.writestr("META-INF/container.xml", '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="book.opf"/></rootfiles></container>')
        archive.writestr("book.opf", '<package xmlns="http://www.idpf.org/2007/opf"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>测试书籍</dc:title></metadata><manifest><item id="a" href="a.xhtml" media-type="application/xhtml+xml"/></manifest><spine><itemref idref="a"/></spine></package>')
        archive.writestr("a.xhtml", '<html><body><h1>第一章</h1><p>这是中文书籍的测试正文。</p></body></html>')
    return output.getvalue()


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        self.addCleanup(self.engine.dispose)
        with self.engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            Base.metadata.create_all(connection)
        self.db = Session(self.engine, expire_on_commit=False)
        self.addCleanup(self.db.close)
        self.session = SimpleNamespace(add=self.db.add, add_all=self.db.add_all)
        for method in ("commit", "delete", "execute", "flush", "get", "refresh", "scalar", "scalars", "rollback"):
            setattr(self.session, method, AsyncMock(side_effect=getattr(self.db, method)))
        self.db.add(Library(id="local", name="Library"))
        self.db.commit()
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        settings = SimpleNamespace(data_dir=Path(temporary.name), max_upload_size=100 * 1024 * 1024)
        for module in (imports, library):
            patched = patch.object(module, "get_settings", return_value=settings)
            patched.start(); self.addCleanup(patched.stop)
        thread = patch.object(imports.asyncio, "to_thread", new=AsyncMock(side_effect=lambda fn, *args: fn(*args)))
        thread.start(); self.addCleanup(thread.stop)

    def paste(self, text="第一段正文。\n\n第二段正文。", title="文章", url="https://example.org/article#part"):
        result = run(imports.preview_import(self.session, imports.PreviewRequest(mode="text", title=title, text=text, url=url)))
        return result

    def save(self, preview):
        return run(imports.commit_import(self.session, imports.CommitRequest(draft_id=preview["draft_id"], title=preview["title"], author=preview["author"])))

    def test_preview_commit_idempotency_and_duplicate_content(self):
        preview = self.paste()
        self.assertEqual(self.db.scalar(select(func.count(Book.id))), 0)
        self.assertEqual(preview["source_url"], "https://example.org/article")
        result = self.save(preview)
        self.assertEqual(result["status"], "ready")
        self.assertEqual(self.save(preview)["id"], result["id"])
        self.assertEqual(self.paste(text="第一段正文。\r\n第二段正文。", url="")["duplicate"]["id"], result["id"])
        paragraphs = self.db.scalars(select(Paragraph).order_by(Paragraph.order_index)).all()
        self.assertEqual([p.content for p in paragraphs], ["第一段正文。", "第二段正文。"])
        book = run(library.get_book(self.session, result["id"]))
        self.assertEqual((book["kind"], book["reading_status"], book["total_paragraphs"]), ("article", "unread", 2))

    def test_reading_status_inference_overrides_and_type_filter(self):
        book_id = self.save(self.paste())["id"]
        self.db.add(ReadingState(book_id=book_id, last_read_at=datetime.now(UTC)))
        self.db.commit()
        self.assertEqual(run(library.get_book(self.session, book_id))["reading_status"], "unread")
        run(reader.save_state(self.session, book_id, {"active_seconds": 0, "progress": 10}))
        self.assertEqual(run(library.get_book(self.session, book_id))["reading_status"], "unread")
        run(reader.save_state(self.session, book_id, {"active_seconds": 20, "progress": 10}))
        self.assertEqual(len(run(library.list_books(self.session, {"reading_status": "reading", "kind": "article"}))["items"]), 1)
        run(library.update_book(self.session, book_id, {"reading_status": "read", "file_hash": "do not allow"}))
        self.assertEqual(run(library.list_books(self.session, {"reading_status": "reading"}))["items"], [])
        self.assertEqual(len(run(library.list_books(self.session, {"reading_status": "read"}))["items"]), 1)
        self.assertNotEqual(self.db.get(Book, book_id).file_hash, "do not allow")
        run(library.update_book(self.session, book_id, {"reading_status": "unread"}))
        run(reader.save_state(self.session, book_id, {"active_seconds": 20, "progress": 10}))
        self.assertEqual(run(library.get_book(self.session, book_id))["reading_status"], "reading")

    def test_expired_preview_is_not_imported(self):
        preview = self.paste()
        draft = self.db.get(ImportDraft, preview["draft_id"])
        draft.created_at = datetime.now(UTC) - timedelta(days=2)
        self.db.commit()
        with self.assertRaises(HTTPException) as raised:
            self.save(preview)
        self.assertEqual(raised.exception.status_code, 410)
        self.db.rollback()
        self.assertEqual(self.db.scalar(select(func.count(Book.id))), 0)

    def test_remote_epub_uses_existing_reader_and_keeps_original(self):
        with patch.object(imports, "download_public", return_value=(epub_bytes(), "https://example.org/book", "application/epub+zip")):
            preview = run(imports.preview_import(self.session, imports.PreviewRequest(mode="url", url="https://example.org/book")))
        self.assertEqual(preview["kind"], "book")
        preview["title"] = "修改后的书名"
        result = self.save(preview)
        self.assertEqual(result["title"], "修改后的书名")
        self.assertEqual(self.db.scalar(select(func.count(Paragraph.id))), 2)
        self.assertTrue((imports.get_settings().data_dir / "library" / result["id"] / "original" / "book.epub").exists())
        upload = SimpleNamespace(filename="same.epub", read=AsyncMock(side_effect=[epub_bytes(), b""]))
        duplicate = run(library.upload_epub(self.session, upload))
        self.assertEqual(duplicate["id"], result["id"])
        self.assertTrue(duplicate["duplicate"])

    def test_remote_article_is_previewed_and_imported(self):
        raw = ('<html><meta charset="utf-8"><title>文章测试</title><article><p>' + '财政制度改革与社会变迁。' * 8 + '</p></article></html>').encode()
        with patch.object(imports, "download_public", return_value=(raw, "https://example.org/final", "text/html")):
            preview = run(imports.preview_import(self.session, imports.PreviewRequest(mode="url", url="https://example.org/start")))
        saved = self.save(preview)
        self.assertEqual(self.db.get(ContentInfo, saved["id"]).source_url, "https://example.org/final")
        self.assertEqual(preview["title"], "文章测试")

    def add_notes(self):
        book_id = self.save(self.paste())["id"]
        paragraph = self.db.scalar(select(Paragraph).where(Paragraph.book_id == book_id))
        self.db.add(Note(id="n", book_id=book_id, chapter_id=paragraph.chapter_id, paragraph_id=paragraph.id, title="税制", content="制度改革的笔记"))
        self.db.add(Highlight(id="h", book_id=book_id, chapter_id=paragraph.chapter_id, paragraph_id=paragraph.id, selected_text="第一段正文。", start_offset=0, end_offset=6))
        self.db.commit()
        return book_id

    def test_notes_tags_and_card_scheduling_rejects_duplicate_grade(self):
        self.add_notes()
        run(study.set_tags("n", study.TagsRequest(tags=["制度", " 制度 ", "财政"]), self.session))
        result = run(study.notes_center(query="", tag="制度", book_id=None, page=1, session=self.session))
        self.assertEqual([item["id"] for item in result["items"]], ["n"])
        self.assertEqual(result["items"][0]["tags"], ["制度", "财政"])
        run(study.set_tags("h", study.TagsRequest(tags=["摘录主题"]), self.session, kind="highlight"))
        highlights = run(study.notes_center(query="", tag="摘录主题", book_id=None, page=1, session=self.session))
        self.assertEqual([item["id"] for item in highlights["items"]], ["h"])
        all_items = run(study.notes_center(query="", tag="", book_id=None, page=1, session=self.session))
        self.assertEqual(len(all_items["items"]), 2)
        request = study.CardRequest(source="note", source_id="n", question="改革有何影响？", answer="制度变化")
        card = run(study.create_card(request, self.session))
        self.assertEqual(run(study.create_card(request, self.session))["id"], card["id"])
        graded = run(study.grade_card(card["id"], study.GradeRequest(grade="easy", revision=0), self.session))
        self.assertEqual(graded["interval_days"], 4)
        self.assertEqual(run(study.cards(True, self.session))["items"], [])
        with self.assertRaises(HTTPException) as raised:
            run(study.grade_card(card["id"], study.GradeRequest(grade="easy", revision=0), self.session))
        self.assertEqual(raised.exception.status_code, 409)
        self.db.rollback()
        self.db.delete(self.db.get(Book, card["book_id"]))
        self.db.commit()
        self.assertEqual(self.db.scalar(select(func.count(ReviewCard.id))), 0)

    def test_topic_answer_uses_selected_books_and_only_verified_quotes(self):
        ids = [self.save(self.paste(text=text, title=title, url=""))["id"] for title, text in [
            ("材料甲", "财政制度改革与土地税收之间的关系。"), ("材料乙", "财政制度改革影响地方社会和官僚结构。"), ("未选择", "财政制度改革的另一种说明。")]]
        self.db.add(Shelf(id="s", library_id="local", name="制度史")); self.db.flush()
        self.db.add_all([ShelfBook(shelf_id="s", book_id=book_id) for book_id in ids]); self.db.commit()
        paragraphs = [self.db.scalar(select(Paragraph).where(Paragraph.book_id == book_id)) for book_id in ids]
        answer = ProviderAnswer("比较分析", citations=[ProviderCitation(paragraphs[0].id, "财政制度改革"), ProviderCitation(paragraphs[1].id, "不存在的引用"), ProviderCitation(paragraphs[2].id, "财政制度改革")])
        provider = SimpleNamespace(generate=AsyncMock(return_value=answer))
        with patch.object(topics.ai, "get_provider", return_value=provider):
            result = run(topics.ask_topic("s", topics.TopicQuestion(question="财政制度改革", book_ids=ids[:2]), self.session))
        prompt = provider.generate.call_args.args[0]
        self.assertIn("材料甲", prompt); self.assertIn("材料乙", prompt); self.assertNotIn("另一种说明", prompt)
        self.assertEqual(len(result["citations"]), 1)
        self.assertEqual(len(result["covered_books"]), 2)
        self.assertEqual(run(topics.history("s", self.session))["items"][0]["answer"], "比较分析")
        self.db.delete(paragraphs[0]); self.db.commit()
        self.assertFalse(run(topics.history("s", self.session))["items"][0]["citations"][0]["available"])

    def test_new_tables_are_additive_to_an_existing_library(self):
        result = self.save(self.paste())
        Base.metadata.create_all(self.engine)
        self.assertEqual(self.db.get(Book, result["id"]).title, "文章")


class DownloadTests(unittest.TestCase):
    def test_grok_home_honors_cli_home_and_explicit_booklight_override(self):
        import os
        from booklight.config import Settings
        from booklight.grok import GrokProvider
        with patch.dict(os.environ, {"GROK_HOME": "D:/test-grok", "BOOKLIGHT_GROK_HOME": "D:/test-booklight-grok"}):
            settings = Settings(_env_file=None)
            self.assertEqual(settings.grok_home, Path("D:/test-booklight-grok"))
            del os.environ["BOOKLIGHT_GROK_HOME"]
            settings = Settings(_env_file=None)
            self.assertEqual(settings.grok_home, Path("D:/test-grok"))
            provider = GrokProvider.__new__(GrokProvider)
            provider.settings = settings
            self.assertEqual(provider._process_env()["GROK_HOME"], str(settings.grok_home))

    def test_html_extraction_preserves_inline_text_and_omits_navigation(self):
        data = extract_semantic('<html><title>测试</title><nav>导航广告</nav><article><h1>制度变迁</h1><p>秦<b>汉</b>制度的变化。</p><script>bad()</script><p>第二段。</p></article></html>'.encode())
        self.assertIn("秦汉制度", data["text"])
        self.assertNotIn("导航广告", data["text"])
        self.assertNotIn("bad()", data["text"])

    def test_url_and_dns_validation(self):
        for url in ["file:///etc/passwd", "http://a:b@example.org/", "http://example.org:1234/", "https://example.org/\npath", "http://example.org\\@localhost"]:
            with self.subTest(url=url), self.assertRaises(HTTPException):
                web_content.public_url(url)
        for ip in ["127.0.0.1", "10.0.0.1", "169.254.169.254", "::1", "::ffff:127.0.0.1"]:
            with patch.object(socket, "getaddrinfo", return_value=[(2, 1, 6, "", (ip, 80))]), self.assertRaises(HTTPException):
                web_content.public_addresses("example.org", 80)

    def test_redirect_is_checked_before_connecting_and_download_is_bounded(self):
        response = MagicMock(status=302)
        response.getheader.side_effect = lambda key, default=None: "http://127.0.0.1/private" if key == "Location" else default
        connection = MagicMock(); connection.getresponse.return_value = response
        def dns(host, port):
            if host == "127.0.0.1":
                raise HTTPException(422, "private")
            return ["93.184.216.34"]
        with patch.object(web_content, "public_addresses", side_effect=dns), patch.object(web_content.http.client, "HTTPConnection", return_value=connection), patch.object(web_content.socket, "create_connection", return_value=MagicMock()) as connect:
            with self.assertRaises(HTTPException): web_content.download_public("http://example.org")
            self.assertEqual(connect.call_count, 1)
            self.assertEqual(connect.call_args.args[0][0], "93.184.216.34")
        response.status = 200
        response.getheader.side_effect = lambda key, default=None: "text/html" if key == "Content-Type" else default
        response.read.side_effect = [b"x" * 20, b""]
        with patch.object(web_content, "public_addresses", return_value=["93.184.216.34"]), patch.object(web_content.http.client, "HTTPConnection", return_value=connection), patch.object(web_content.socket, "create_connection", return_value=MagicMock()):
            with self.assertRaises(HTTPException) as raised: web_content.download_public("http://example.org", 10)
            self.assertEqual(raised.exception.status_code, 413)

    def test_source_search_maps_only_downloadable_books(self):
        data = {"next": None, "results": [{"id": 1, "title": "Book", "authors": [{"name": "Author"}], "formats": {"application/epub+zip": "https://example.org/book.epub"}}, {"id": 2, "formats": {}}]}
        with patch.object(sources, "fetch_json", new=AsyncMock(return_value=data)):
            result = run(sources.search("Book", "gutenberg", 1))
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["author"], "Author")

    def test_routes_are_registered_and_generate_openapi(self):
        from booklight_embed import register_booklight_routes
        app = FastAPI()
        register_booklight_routes(app)
        paths = app.openapi()["paths"]
        for path in ["/api/v1/books/imports/preview", "/api/v1/study/cards", "/api/v1/topics/{shelf_id}/ask", "/api/v1/sources/search"]:
            self.assertIn(path, paths)


if __name__ == "__main__":
    unittest.main()
