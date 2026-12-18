"""Exercise independent async SQLite sessions, including rollback and stale clients."""
import asyncio
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException, UploadFile
from sqlalchemy import event, func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from test_booklight_workflow import epub_bytes
from booklight import imports, library, reader, study
from booklight.models import Base, Book, ContentInfo, ImportDraft, Library, Note, Paragraph, ReadingState, ReviewCard


class ConcurrentWorkflowTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temporary = TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{(self.root / 'test.db').as_posix()}", connect_args={"timeout": 10})
        @event.listens_for(self.engine.sync_engine, "connect")
        def configure(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")
            connection.execute("PRAGMA journal_mode=WAL")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with self.sessions() as session:
            session.add(Library(id="local", name="Test"))
            await session.commit()
        settings = SimpleNamespace(data_dir=self.root, max_upload_size=100 * 1024 * 1024)
        self.patches = [patch.object(module, "get_settings", return_value=settings) for module in (imports, library)]
        for item in self.patches:
            item.start()

    async def asyncTearDown(self):
        for item in self.patches:
            item.stop()
        await self.engine.dispose()
        self.temporary.cleanup()

    async def preview(self):
        async with self.sessions() as session:
            return await imports.preview_import(session, imports.PreviewRequest(mode="text", title="材料", text="财政制度改革与土地税收的关系。"))

    async def commit(self, draft):
        async with self.sessions() as session:
            return await imports.commit_import(session, imports.CommitRequest(draft_id=draft["draft_id"], title="材料"))

    async def test_favorites_and_cross_device_reading(self):
        key = (await self.commit(await self.preview()))["id"]
        async with self.sessions() as session:
            before = await library.reading_revision(session)
            initial = await reader.manifest(session, key)
            self.assertFalse(initial["favorite"])
            await library.update_book(session, key, {"favorite": True})
        async with self.sessions() as session:
            self.assertNotEqual(before, await library.reading_revision(session))
            self.assertTrue((await reader.current_state(session, key))["favorite"])
            books = await library.list_books(session, {"favorite": True})
            self.assertEqual([b["id"] for b in books["items"]], [key])
            paragraph = await session.scalar(select(Paragraph).where(Paragraph.book_id == key))

        async def save(progress, revision):
            async with self.sessions() as session:
                return await reader.save_state(session, key, dict(
                    revision=revision, progress=progress, chapter_id=paragraph.chapter_id,
                    paragraph_id=paragraph.id, locator={"paragraph_fraction": 0.4}, scroll_offset=85,
                    reader_settings={"reading_mode": "paged"}))

        revision = initial["state"]["revision"]
        results = await asyncio.gather(save(42, revision), save(71, revision), return_exceptions=True)
        self.assertEqual(sum(isinstance(r, HTTPException) and r.status_code == 409 for r in results), 1, results)
        winner = next(r for r in results if isinstance(r, dict))
        async with self.sessions() as session:
            state = (await reader.manifest(session, key))["state"]
            self.assertEqual(state["revision"], winner["revision"])
            self.assertEqual(state["progress"], winner["progress"])
            self.assertEqual(state["paragraph_id"], paragraph.id)
            self.assertEqual(state["locator"]["paragraph_fraction"], 0.4)
            await library.update_book(session, key, {"favorite": False})
        await save(80, winner["revision"])
        async with self.sessions() as session:
            self.assertEqual((await library.list_books(session, {"favorite": True}))["items"], [])
            self.assertEqual((await library.get_book(session, key))["progress"], 80)

    async def test_same_and_different_drafts_commit_once_concurrently(self):
        first, second = await self.preview(), await self.preview()
        results = await asyncio.gather(self.commit(first), self.commit(first), self.commit(second))
        self.assertEqual(len({item["id"] for item in results}), 1)
        async with self.sessions() as session:
            self.assertEqual(await session.scalar(select(func.count(Book.id))), 1)

    async def test_parallel_local_epub_uploads_deduplicate(self):
        async def upload():
            async with self.sessions() as session:
                return await library.upload_epub(session, UploadFile(filename="test.epub", file=io.BytesIO(epub_bytes())))
        results = await asyncio.gather(upload(), upload())
        self.assertEqual(len({item["id"] for item in results}), 1)
        self.assertEqual(len(list((self.root / "library").iterdir())), 1)

    async def test_commit_failure_rolls_back_and_remains_retryable(self):
        with patch.object(imports, "download_public", return_value=(epub_bytes(), "https://example.org/test.epub", "application/epub+zip")):
            async with self.sessions() as session:
                draft = await imports.preview_import(session, imports.PreviewRequest(mode="url", url="https://example.org/test.epub"))
        with patch.object(library, "_write_parsed_book", new=AsyncMock(side_effect=RuntimeError("simulated disk failure"))):
            with self.assertRaises(RuntimeError):
                await self.commit(draft)
        async with self.sessions() as session:
            self.assertEqual(await session.scalar(select(func.count(Book.id))), 0)
            self.assertIsNone((await session.get(ImportDraft, draft["draft_id"])).book_id)
        self.assertEqual(list((self.root / "library").iterdir()), [])
        self.assertEqual((await self.commit(draft))["status"], "ready")

    async def make_card(self):
        result = await self.commit(await self.preview())
        async with self.sessions() as session:
            paragraph = await session.scalar(select(Paragraph))
            session.add(Note(id="note", book_id=result["id"], chapter_id=paragraph.chapter_id, paragraph_id=paragraph.id, content="笔记"))
            await session.commit()
            return await study.create_card(study.CardRequest(source="note", source_id="note", question="问题", answer="答案"), session)

    async def test_simultaneous_grade_advances_only_once(self):
        card = await self.make_card()
        async def grade():
            async with self.sessions() as session:
                try:
                    return await study.grade_card(card["id"], study.GradeRequest(grade="easy", revision=0), session)
                except HTTPException as exc:
                    return exc.status_code
        results = await asyncio.gather(grade(), grade())
        self.assertEqual(sum(item == 409 for item in results), 1)
        async with self.sessions() as session:
            saved = await session.get(ReviewCard, card["id"])
            self.assertEqual((saved.revision, saved.interval_days), (1, 4))

    async def test_edit_invalidates_grade_from_old_tab(self):
        card = await self.make_card()
        async with self.sessions() as session:
            await study.edit_card(card["id"], study.CardEdit(question="新问题", answer="新答案"), session)
        async with self.sessions() as session:
            with self.assertRaises(HTTPException) as raised:
                await study.grade_card(card["id"], study.GradeRequest(grade="easy", revision=0), session)
            self.assertEqual(raised.exception.status_code, 409)

    async def test_oversized_upload_removes_closed_temporary_file(self):
        with patch.object(library, "get_settings", return_value=SimpleNamespace(data_dir=self.root, max_upload_size=8)):
            async with self.sessions() as session:
                with self.assertRaises(HTTPException) as raised:
                    await library.upload_epub(session, UploadFile(filename="large.epub", file=io.BytesIO(epub_bytes())))
                self.assertEqual(raised.exception.status_code, 413)
        self.assertEqual(list((self.root / "library").iterdir()), [])

    async def test_legacy_books_without_metadata_keep_inferred_status_and_notes(self):
        from datetime import UTC, datetime
        async with self.sessions() as session:
            session.add(Book(id="legacy", library_id="local", title="旧书", status="ready"))
            await session.flush()
            session.add(ReadingState(book_id="legacy", last_read_at=datetime.now(UTC)))
            session.add(Note(book_id="legacy", content="旧笔记"))
            await session.commit()
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with self.sessions() as session:
            self.assertIsNone(await session.get(ContentInfo, "legacy"))
            payload = await library.get_book(session, "legacy")
            self.assertEqual((payload["kind"], payload["reading_status"], payload["note_count"]), ("book", "reading", 1))
            await library.update_book(session, "legacy", {"reading_status": "read"})
            self.assertEqual((await library.get_book(session, "legacy"))["reading_status"], "read")


if __name__ == "__main__":
    unittest.main()
