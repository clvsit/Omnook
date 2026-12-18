import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from booklight import ai, library, notes, reader
from booklight.database import LOCAL_LIBRARY_ID
from booklight.epub import EpubParseError, ParsedChapter
from booklight.models import Base, Book, Chapter, DetachedAnnotation, Highlight, Library, Note, Paragraph, ReadingState
from booklight.providers import ProviderAnswer, ProviderCitation
from booklight.schemas_ai import AskBookRequest
from booklight.schemas_notes import HighlightCreate


def run(coroutine):
    try:
        coroutine.send(None)
    except StopIteration as result:
        return result.value
    raise AssertionError("The SQLite test session must complete without async I/O")


class BooklightReaderTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite:///:memory:")
        self.addCleanup(engine.dispose)
        with engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            Base.metadata.create_all(connection)
        self.db = Session(engine, expire_on_commit=False)
        self.addCleanup(self.db.close)
        self.session = SimpleNamespace(add=self.db.add, add_all=self.db.add_all)
        for method in ("commit", "delete", "execute", "flush", "get", "refresh", "scalar", "scalars"):
            setattr(self.session, method, AsyncMock(side_effect=getattr(self.db, method)))

        self.db.add(Library(id=LOCAL_LIBRARY_ID, name="Library"))
        self.db.flush()
        self.db.add(Book(id="book", library_id=LOCAL_LIBRARY_ID, title="Book", status="ready"))
        self.db.flush()
        self.add_chapter("first", 0, ["before", "repeat", "after", "repeat", "tail", "changed text"])
        self.add_chapter("second", 1, ["gone"])
        self.db.commit()

    def add_chapter(self, chapter_id, order, texts):
        self.db.add(Chapter(
            id=chapter_id, book_id="book", title=chapter_id, order_index=order,
            source_locator=f"{chapter_id}.xhtml",
        ))
        self.db.flush()
        self.db.add_all([
            Paragraph(id=f"{chapter_id}-{index}", book_id="book", chapter_id=chapter_id, content=text, order_index=index)
            for index, text in enumerate(texts)
        ])
        self.db.flush()

    def reprocess(self, parsed=None, failure=None):
        with TemporaryDirectory() as directory:
            data_dir = Path(directory)
            source = data_dir / "library" / "book" / "original" / "book.epub"
            source.parent.mkdir(parents=True)
            source.touch()
            with (
                patch.object(library, "get_settings", return_value=SimpleNamespace(data_dir=data_dir)),
                patch.object(library, "parse_epub", return_value=parsed, side_effect=failure),
            ):
                return run(library.reprocess_book(self.session, "book"))

    def test_reprocess_keeps_exact_matches_and_archives_uncertain_annotations(self):
        self.db.add_all([
            Highlight(
                id=highlight_id, book_id="book", chapter_id="first", paragraph_id=paragraph_id,
                start_offset=0, end_offset=6, selected_text="repeat", color="green",
            )
            for highlight_id, paragraph_id in [("keep", "first-1"), ("detach", "first-3")]
        ])
        self.db.flush()
        self.db.add_all([
            Note(
                id="anchored-note", book_id="book", chapter_id="first", paragraph_id="first-1",
                highlight_id="keep", content="still linked",
            ),
            Note(
                id="detached-note", book_id="book", chapter_id="first", paragraph_id="first-3",
                highlight_id="detach", content="keep my note",
            ),
            Note(id="chapter-note", book_id="book", chapter_id="second", source="chapter", content="keep this too"),
            ReadingState(book_id="book", chapter_id="first", paragraph_id="first-1", locator={"page_index": 1}),
        ])
        self.db.commit()
        parsed = SimpleNamespace(
            title="Book", author=None, language=None, description=None, cover_bytes=None,
            chapters=[ParsedChapter("First", "first.xhtml", [
                ("paragraph", value)
                for value in ["intro", "before", "repeat", "after", "repeat", "different tail"]
            ])],
        )

        self.reprocess(parsed)
        self.reprocess(parsed)
        self.db.expire_all()
        self.assertEqual(self.db.get(Paragraph, "first-1").order_index, 2)
        self.assertEqual(self.db.get(Highlight, "keep").paragraph_id, "first-1")
        self.assertIsNone(self.db.get(Highlight, "detach"))
        self.assertEqual(self.db.get(ReadingState, "book").paragraph_id, "first-1")

        result = run(notes.list_notes(self.session, "book", query=None, chapter_id=None))
        by_id = {item.id: item for item in result.items}
        self.assertFalse(by_id["anchored-note"].location_pending)
        self.assertEqual(by_id["anchored-note"].highlight_id, "keep")
        self.assertTrue(by_id["detached-note"].location_pending)
        self.assertEqual(by_id["detached-note"].paragraph_excerpt, "repeat")
        self.assertEqual(by_id["detached-note"].content, "keep my note")
        self.assertEqual(by_id["chapter-note"].chapter_title, "second")
        self.assertEqual([item.selected_text for item in result.detached_highlights], ["repeat"])
        self.assertEqual(len(self.db.scalars(select(DetachedAnnotation)).all()), 3)
        _, markdown = run(notes.export_notes(self.session, "book", "test"))
        self.assertIn("待重新定位的划线", markdown)

    def test_parse_failure_keeps_an_existing_book_readable(self):
        with self.assertRaises(HTTPException) as error:
            self.reprocess(failure=EpubParseError("damaged EPUB"))
        self.assertEqual(error.exception.status_code, 422)
        self.assertEqual(self.db.get(Book, "book").status, "ready")
        self.assertIsNotNone(self.db.get(Paragraph, "first-1"))

    def test_search_orders_chapters_and_centers_literal_hits(self):
        self.db.get(Paragraph, "first-0").content = "a" * 400 + " %_Hit "
        self.db.get(Paragraph, "second-0").content = "%_hit"
        self.db.commit()
        result = run(reader.search(self.session, "book", "%_hit"))
        self.assertEqual([item["chapter_id"] for item in result["items"]], ["first", "second"])
        self.assertIn("%_Hit", result["items"][0]["excerpt"])
        self.assertEqual(run(reader.search(self.session, "book", " "))["items"], [])

    def test_state_round_trips_the_anchor_and_clears_it_on_chapter_change(self):
        run(reader.save_state(self.session, "book", {
            "chapter_id": "first", "paragraph_id": "first-1", "progress": 25,
            "locator": {"page_index": 2, "paragraph_fraction": 0.4},
        }))
        result = run(reader.manifest(self.session, "book"))["state"]
        self.assertEqual(result["paragraph_id"], "first-1")
        self.assertEqual(result["locator"], {"page_index": 2, "paragraph_fraction": 0.4})
        self.assertEqual(result["progress"], 25)

        run(reader.save_state(self.session, "book", {"chapter_id": "second", "paragraph_id": None}))
        result = run(reader.manifest(self.session, "book"))["state"]
        self.assertIsNone(result["paragraph_id"])
        self.assertEqual(result["locator"], {})
        with self.assertRaises(HTTPException) as error:
            run(reader.save_state(self.session, "book", {"chapter_id": "second", "paragraph_id": "first-1"}))
        self.assertEqual(error.exception.status_code, 409)

    def test_highlight_accepts_browser_offsets_after_a_surrogate_pair(self):
        self.db.get(Paragraph, "first-0").content = "起😀尾"
        self.db.commit()
        data = HighlightCreate(
            book_id="book", chapter_id="first", paragraph_id="first-0",
            start_offset=3, end_offset=4, selected_text="尾",
        )
        result = run(notes.create_highlight(self.session, data))
        self.assertEqual((result.start_offset, result.end_offset), (3, 4))

    def test_ai_citations_only_include_verified_excerpts_from_allowed_chapters(self):
        self.db.get(Paragraph, "first-0").content = "未提供的开头。" + "历史背景。" * 100 + "目标制度的实际内容。"
        self.db.get(Paragraph, "second-0").content = "目标制度的后续结局，不应提前透露。"
        self.db.commit()
        quote = "目标制度的实际内容。"
        provider = SimpleNamespace(name="test", generate=AsyncMock(return_value=ProviderAnswer(
            answer="这是解释。",
            citations=[
                ProviderCitation("first-0", quote),
                ProviderCitation("first-0", quote),
                ProviderCitation("first-0", "未提供的开头。"),
                ProviderCitation("second-0", "目标制度的后续结局"),
            ],
        )))
        with (
            patch.object(ai, "get_provider", return_value=provider),
            patch.object(ai, "get_settings", return_value=SimpleNamespace(ai_context_characters=120, ai_context_paragraphs=2)),
        ):
            result = run(ai.ask_book(self.session, "book", AskBookRequest(question="目标制度", chapter_id="first")))
        prompt = provider.generate.await_args.args[0]
        self.assertIn(quote, prompt)
        self.assertNotIn("未提供的开头。", prompt)
        self.assertNotIn("后续结局", prompt)
        self.assertEqual([citation.quote for citation in result.assistant_message.citations], [quote])
        history = run(ai.conversation(self.session, "book", result.session_id, "first"))
        self.assertEqual(history.messages[-1].citations[0].paragraph_id, "first-0")


if __name__ == "__main__":
    unittest.main()
