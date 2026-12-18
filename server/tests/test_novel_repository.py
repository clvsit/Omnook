from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from novel.text import count_chars


class CountCharsTests(unittest.TestCase):
    def test_counts_unicode_and_normalizes_newlines(self):
        self.assertEqual(count_chars("夜航船"), 3)
        self.assertEqual(count_chars("a\r\nb"), 3)
        self.assertEqual(count_chars(""), 0)


class NovelRepositoryTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from novel import database as novel_db

        self.root = Path(tempfile.mkdtemp())
        self.patches = [
            patch("novel.config.NOVEL_DIR", self.root),
            patch("novel.database.NOVEL_DIR", self.root),
            patch("novel.repository.NOVEL_DIR", self.root),
        ]
        for item in self.patches:
            item.start()
        await novel_db.close_database()
        novel_db.reset_engine()
        await novel_db.initialize_database()
        self.factory = novel_db.get_session_factory()

    async def asyncTearDown(self):
        from novel import database as novel_db

        await novel_db.close_database()
        for item in self.patches:
            item.stop()

    async def _repo(self):
        from novel.repository import NovelRepository

        session = self.factory()
        return session, NovelRepository(session)

    async def test_project_crud_and_patch_skips_last_chapter(self):
        session, repo = await self._repo()
        async with session:
            project = await repo.create_project({"title": "夜航船", "genre": "都市奇幻", "premise": "过期船票"})
            await session.commit()
            project_id = project.id
        session, repo = await self._repo()
        async with session:
            listed = await repo.list_projects()
            self.assertEqual(listed[0].title, "夜航船")
            updated = await repo.update_project(project_id, {"title": "新夜航船", "last_chapter_id": "nope"})
            self.assertEqual(updated.title, "新夜航船")
            self.assertIsNone(updated.last_chapter_id)
            await session.commit()

    async def test_outline_creates_chapters_and_protects_body(self):
        from novel.repository import NovelError, read_body

        session, repo = await self._repo()
        async with session:
            project = await repo.create_project({"title": "夜航船"})
            await session.commit()
            project_id = project.id

        session, repo = await self._repo()
        async with session:
            outline = await repo.put_outline(
                project_id,
                [{"title": "渡口", "summary": "发现船票", "pov": "林晚"}],
                [],
            )
            await session.commit()
            self.assertEqual(len(outline["beats"]), 1)
            chapter_id = outline["beats"][0]["chapterId"]
            self.assertTrue(chapter_id)

        session, repo = await self._repo()
        async with session:
            chapter = await repo.get_chapter(project_id, chapter_id)
            self.assertEqual(chapter["status"], "empty")
            self.assertEqual(chapter["charCount"], 0)
            self.assertEqual(chapter["body"], "")
            project = await repo.require_project(project_id)
            self.assertEqual(project.last_chapter_id, chapter_id)
            await session.commit()

        session, repo = await self._repo()
        async with session:
            saved = await repo.put_chapter(project_id, chapter_id, {"body": "雾先从河面上站起来。"})
            await session.commit()
            self.assertEqual(saved["charCount"], count_chars("雾先从河面上站起来。"))
            self.assertEqual(saved["status"], "draft")
            self.assertIn("雾先", read_body(project_id, saved["bodyPath"]))

        session, repo = await self._repo()
        async with session:
            with self.assertRaises(NovelError) as raised:
                await repo.put_outline(project_id, [], [])
            self.assertEqual(raised.exception.status_code, 409)
            await session.rollback()

        session, repo = await self._repo()
        async with session:
            archived = await repo.put_outline(project_id, [], [chapter_id])
            await session.commit()
            self.assertEqual(archived["beats"], [])
            chapter = await repo.require_chapter(project_id, chapter_id)
            self.assertEqual(chapter.status, "draft")

    async def test_empty_beat_can_be_removed(self):
        session, repo = await self._repo()
        async with session:
            project = await repo.create_project({"title": "删空章"})
            await session.commit()
            project_id = project.id
        session, repo = await self._repo()
        async with session:
            outline = await repo.put_outline(project_id, [{"title": "将删"}], [])
            await session.commit()
            chapter_id = outline["beats"][0]["chapterId"]
        session, repo = await self._repo()
        async with session:
            await repo.put_outline(project_id, [], [])
            await session.commit()
            from novel.repository import NovelError

            with self.assertRaises(NovelError):
                await repo.require_chapter(project_id, chapter_id)

    async def test_generating_chapter_rejects_put(self):
        from novel.models import Chapter
        from novel.repository import NovelError

        session, repo = await self._repo()
        async with session:
            project = await repo.create_project({"title": "生成中"})
            await session.commit()
            project_id = project.id
        session, repo = await self._repo()
        async with session:
            outline = await repo.put_outline(project_id, [{"title": "一"}], [])
            chapter_id = outline["beats"][0]["chapterId"]
            chapter = await session.get(Chapter, chapter_id)
            chapter.status = "generating"
            await session.commit()
        session, repo = await self._repo()
        async with session:
            with self.assertRaises(NovelError) as raised:
                await repo.put_chapter(project_id, chapter_id, {"body": "不该写入"})
            self.assertEqual(raised.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main()
