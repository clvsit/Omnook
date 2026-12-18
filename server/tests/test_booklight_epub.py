import sys
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from booklight import library
from booklight.database import LOCAL_LIBRARY_ID
from booklight.epub import parse_epub
from booklight.models import Base, Book, Library, Paragraph


def _epub(html: str) -> tuple[Path, TemporaryDirectory]:
    directory = TemporaryDirectory()
    path = Path(directory.name) / "book.epub"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("mimetype", "application/epub+zip")
        archive.writestr(
            "META-INF/container.xml",
            '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
            '<rootfiles><rootfile full-path="book.opf"/></rootfiles></container>',
        )
        archive.writestr(
            "book.opf",
            '<package xmlns="http://www.idpf.org/2007/opf">'
            '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>测试</dc:title></metadata>'
            '<manifest><item id="a" href="a.xhtml" media-type="application/xhtml+xml"/></manifest>'
            '<spine><itemref idref="a"/></spine></package>',
        )
        archive.writestr("a.xhtml", html)
    return path, directory


def _epub_files(files: dict[str, str]) -> tuple[Path, TemporaryDirectory]:
    directory = TemporaryDirectory()
    path = Path(directory.name) / "book.epub"
    manifest = "".join(
        f'<item id="id{index}" href="{name}" media-type="application/xhtml+xml"/>'
        for index, name in enumerate(files)
    )
    spine = "".join(f'<itemref idref="id{index}"/>' for index in range(len(files)))
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("mimetype", "application/epub+zip")
        archive.writestr(
            "META-INF/container.xml",
            '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
            '<rootfiles><rootfile full-path="book.opf"/></rootfiles></container>',
        )
        archive.writestr(
            "book.opf",
            '<package xmlns="http://www.idpf.org/2007/opf">'
            '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>测试</dc:title></metadata>'
            f"<manifest>{manifest}</manifest><spine>{spine}</spine></package>",
        )
        for name, html in files.items():
            archive.writestr(name, html)
    return path, directory


class EpubTextTests(unittest.TestCase):
    def test_inline_spans_do_not_split_characters(self):
        path, directory = _epub(
            "<html><body>"
            "<h1><span>第</span><span>一</span><span>章</span></h1>"
            "<p><span>另</span><span>一</span><span>方</span><span>面</span>，我们<span>继续</span>。</p>"
            "<p>hello <em>world</em></p>"
            "<p>line<br/>break</p>"
            "<pre>a  b\nc</pre>"
            "</body></html>"
        )
        self.addCleanup(directory.cleanup)
        parsed = parse_epub(path)
        self.assertEqual(parsed.chapters[0].title, "第一章")
        self.assertEqual(
            parsed.chapters[0].paragraphs,
            [
                ("heading", "第一章"),
                ("paragraph", "另一方面，我们继续。"),
                ("paragraph", "hello world"),
                ("paragraph", "line break"),
                ("preformatted", "a  b\nc"),
            ],
        )

    def test_pages_without_headings_stay_in_the_previous_chapter(self):
        path, directory = _epub_files({
            "cover.xhtml": "<html><body><p></p></body></html>",
            "praise.xhtml": "<html><body><h1>赞誉之辞</h1><p>甲</p></body></html>",
            "praise-2.xhtml": "<html><body><p>乙</p></body></html>",
            "praise-3.xhtml": "<html><body><p>丙</p></body></html>",
            "preface.xhtml": "<html><body><h1>序言</h1><p>丁</p></body></html>",
        })
        self.addCleanup(directory.cleanup)
        parsed = parse_epub(path)
        self.assertEqual([chapter.title for chapter in parsed.chapters], ["赞誉之辞", "序言"])
        self.assertEqual(
            [text for _, text in parsed.chapters[0].paragraphs],
            ["赞誉之辞", "甲", "乙", "丙"],
        )


def _write_epub(path: Path, html: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("mimetype", "application/epub+zip")
        archive.writestr(
            "META-INF/container.xml",
            '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
            '<rootfiles><rootfile full-path="book.opf"/></rootfiles></container>',
        )
        archive.writestr(
            "book.opf",
            '<package xmlns="http://www.idpf.org/2007/opf">'
            '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>重解析后的书</dc:title></metadata>'
            '<manifest><item id="a" href="a.xhtml" media-type="application/xhtml+xml"/></manifest>'
            '<spine><itemref idref="a"/></spine></package>',
        )
        archive.writestr("a.xhtml", html)


def run(coroutine):
    try:
        coroutine.send(None)
    except StopIteration as result:
        return result.value
    raise AssertionError("The SQLite test session must complete without async I/O")


class ReprocessExistingBooksTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite:///:memory:")
        self.addCleanup(engine.dispose)
        with engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            Base.metadata.create_all(connection)
        self.db = Session(engine, expire_on_commit=False)
        self.addCleanup(self.db.close)
        self.session = SimpleNamespace(add=self.db.add, add_all=self.db.add_all)
        for method in ("commit", "delete", "execute", "flush", "get", "rollback", "scalar", "scalars"):
            setattr(self.session, method, AsyncMock(side_effect=getattr(self.db, method)))
        self.db.add(Library(id=LOCAL_LIBRARY_ID, name="Library"))
        self.db.flush()
        self.db.add(Book(id="epub", library_id=LOCAL_LIBRARY_ID, title="旧标题", format="epub", status="ready"))
        self.db.add(Book(id="article", library_id=LOCAL_LIBRARY_ID, title="一篇文章", format="article", status="ready"))
        self.db.commit()
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        patched = patch.object(library, "get_settings", return_value=SimpleNamespace(data_dir=Path(self.temporary.name)))
        patched.start()
        self.addCleanup(patched.stop)
        _write_epub(
            Path(self.temporary.name) / "library" / "epub" / "original" / "book.epub",
            "<html><body><p><span>另</span><span>一</span><span>方</span><span>面</span></p></body></html>",
        )

    def test_reprocess_rewrites_epubs_and_skips_other_content(self):
        result = run(library.reprocess_books(self.session, None))
        self.assertEqual(result["affected"], 1)
        self.assertEqual(result["items"][0]["title"], "重解析后的书")
        text = self.db.scalar(select(Paragraph.content).where(Paragraph.book_id == "epub"))
        self.assertEqual(text, "另一方面")

        selected = run(library.reprocess_books(self.session, ["article", "missing"]))
        self.assertEqual((selected["affected"], selected["skipped"]), (0, 2))
        self.assertEqual(run(library.reprocess_books(self.session, [])), {"affected": 0, "failed": 0, "skipped": 0, "items": []})

    def test_missing_original_does_not_stop_the_batch(self):
        self.db.add(Book(id="nofile", library_id=LOCAL_LIBRARY_ID, title="没有原件", format="epub", status="ready"))
        self.db.commit()
        result = run(library.reprocess_books(self.session, ["epub", "nofile"]))
        self.assertEqual(result["affected"], 1)
        self.assertEqual(result["failed"], 1)
        self.assertEqual(result["items"][1]["error"], "找不到原始 EPUB")
        self.assertEqual(self.db.get(Book, "epub").title, "重解析后的书")


if __name__ == "__main__":
    unittest.main()
