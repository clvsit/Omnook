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

from services import home


class HomeHelperTests(unittest.TestCase):
    def test_most_recent_picks_latest_timestamp(self):
        videos = [
            {"fileName": "old.mp4", "lastPlayed": "2026-08-01T10:00:00Z"},
            {"fileName": "new.mp4", "lastPlayed": "2026-09-26T16:22:21.249Z"},
            {"fileName": "never.mp4", "lastPlayed": None},
        ]
        picked = home._most_recent(videos)
        self.assertEqual(picked["fileName"], "new.mp4")

    def test_href_preserves_plus_in_file_names(self):
        href = home._href("/video", file="a+b c.mp4")
        self.assertIn("file=a%2Bb%20c.mp4", href)
        self.assertNotIn("file=a+b", href)

    def test_clip_keeps_short_text(self):
        self.assertEqual(home._clip("  今晚继续  "), "今晚继续")
        self.assertTrue(home._clip("字" * 200).endswith("…"))
        self.assertLessEqual(len(home._clip("字" * 200)), 140)


class HomeSnapshotTests(unittest.TestCase):
    def test_build_home_aggregates_modules(self):
        videos = {
            "videos": [
                {
                    "fileName": "dance.mp4",
                    "title": "夜场",
                    "author": "Ada",
                    "lastPlayed": "2026-09-26T16:22:21Z",
                    "duration": 120,
                    "path": "/api/video/file/dance.mp4",
                }
            ]
        }
        audios = {
            "audios": [
                {
                    "fileName": "voice.wav",
                    "title": "夜读",
                    "author": "未知",
                    "lastPlayed": "2026-09-25T07:47:20Z",
                    "listenDuration": 40,
                }
            ]
        }
        unread = {
            "items": [
                {
                    "id": "item_1",
                    "title": "AI 快讯",
                    "feedName": "少数派",
                    "published": "2026-09-29T15:00:00+00:00",
                    "summary": "一则摘要",
                }
            ],
            "counts": {"unread": 4, "later": 2},
        }
        later = {"items": [{"id": "item_2", "title": "稍后这篇", "feedName": "机核", "summary": "待读"}], "counts": unread["counts"]}
        quest = {
            "nickname": "旅人",
            "level": 3,
            "levelTitle": "见习者",
            "xp": 255,
            "coins": 85,
            "streak": 4,
            "today": "2026-09-30",
            "stats": {"completed": 1, "coins": 10, "rate": 33},
            "taskCount": 5,
            "focusTasks": [{"id": "t1", "title": "列三件事", "note": "", "done": True}],
            "pendingPenalties": 0,
            "pendingPenaltyTitle": "",
            "tomorrowFocus": "先把回家页做完",
            "tomorrowFocusDate": "2026-09-29",
            "href": "/plan-todo/today",
        }
        book = {
            "id": "book-1",
            "title": "夜航船",
            "author": "张岱",
            "progress": 12.5,
            "currentChapter": "卷一",
            "lastReadAt": "2026-09-29T10:00:00+00:00",
            "coverUrl": "/api/v1/books/book-1/cover",
            "href": "/booklight/read/book-1",
        }
        with (
            patch("services.video.read_video_info", return_value=videos),
            patch("services.audio.read_audio_info", return_value=audios),
            patch("services.rss.list_items", side_effect=[unread, later]),
            patch("services.home._quest_brief", return_value=quest),
            patch("services.home._recent_book", return_value=book),
            patch(
                "services.home._continue_writing",
                return_value={
                    "id": "n1",
                    "title": "夜航船",
                    "genre": "都市奇幻",
                    "premise": "过期船票",
                    "chapterId": "c1",
                    "chapterTitle": "渡口",
                    "chapterStatus": "draft",
                    "charCount": 12,
                    "orderIndex": 0,
                    "lastOpenedAt": "2026-09-30T10:00:00+00:00",
                    "href": "/novel/n1/write/c1",
                },
            ),
        ):
            snapshot = home.build_home()
        self.assertTrue(snapshot["success"])
        self.assertEqual(snapshot["continueWatching"]["video"]["title"], "夜场")
        self.assertTrue(snapshot["continueWatching"]["video"]["href"].startswith("/video?"))
        self.assertEqual(snapshot["continueWatching"]["audio"]["fileName"], "voice.wav")
        self.assertEqual(snapshot["rss"]["unread"], 4)
        self.assertEqual(snapshot["rss"]["laterItems"][0]["title"], "稍后这篇")
        self.assertIn("status=later", snapshot["rss"]["laterItems"][0]["href"])
        self.assertEqual(snapshot["quest"]["tomorrowFocus"], "先把回家页做完")
        self.assertEqual(snapshot["book"]["title"], "夜航船")
        self.assertEqual(snapshot["continueWriting"]["href"], "/novel/n1/write/c1")

    def test_module_failure_does_not_break_home(self):
        with (
            patch("services.home._continue_video", side_effect=RuntimeError("video down")),
            patch("services.home._continue_audio", return_value=None),
            patch("services.home._rss_brief", side_effect=RuntimeError("rss down")),
            patch("services.home._quest_brief", return_value=None),
            patch("services.home._recent_book", return_value=None),
            patch("services.home._continue_writing", side_effect=RuntimeError("novel down")),
        ):
            snapshot = home.build_home()
        self.assertTrue(snapshot["success"])
        self.assertIsNone(snapshot["continueWatching"]["video"])
        self.assertEqual(snapshot["rss"]["unread"], 0)
        self.assertIsNone(snapshot["book"])
        self.assertIsNone(snapshot["continueWriting"])

    def test_recent_book_reads_sqlite(self):
        root = Path(tempfile.mkdtemp())
        db_path = root / "booklight.db"
        with sqlite3.connect(db_path) as connection:
            connection.executescript(
                """
                CREATE TABLE books (
                    id TEXT PRIMARY KEY,
                    title TEXT,
                    author TEXT,
                    progress REAL,
                    cover_path TEXT
                );
                CREATE TABLE chapters (
                    id TEXT PRIMARY KEY,
                    title TEXT
                );
                CREATE TABLE reading_states (
                    book_id TEXT PRIMARY KEY,
                    chapter_id TEXT,
                    progress REAL,
                    last_read_at TEXT
                );
                INSERT INTO books VALUES ('b1', '夜航船', '张岱', 12.5, 'cover.jpg');
                INSERT INTO chapters VALUES ('c1', '卷一');
                INSERT INTO reading_states VALUES ('b1', 'c1', 18.0, '2026-09-29T10:00:00+00:00');
                """
            )
        book = home._recent_book(db_path)
        self.assertEqual(book["title"], "夜航船")
        self.assertEqual(book["currentChapter"], "卷一")
        self.assertEqual(book["progress"], 18.0)
        self.assertEqual(book["coverUrl"], "/api/v1/books/b1/cover")
        self.assertEqual(book["href"], "/booklight/read/b1")
        self.assertIn("T", book["lastReadAt"])

    def test_continue_writing_reads_sqlite(self):
        root = Path(tempfile.mkdtemp())
        db_path = root / "novels.db"
        with sqlite3.connect(db_path) as connection:
            connection.executescript(
                """
                CREATE TABLE projects (
                    id TEXT PRIMARY KEY,
                    title TEXT,
                    genre TEXT,
                    premise TEXT,
                    last_chapter_id TEXT,
                    last_opened_at TEXT
                );
                CREATE TABLE chapters (
                    id TEXT PRIMARY KEY,
                    title TEXT,
                    status TEXT,
                    char_count INTEGER,
                    order_index INTEGER
                );
                INSERT INTO projects VALUES (
                    'p1', '夜航船', '都市奇幻', '过期船票通向没做完的一生。',
                    'c1', '2026-09-30T18:00:00+00:00'
                );
                INSERT INTO chapters VALUES ('c1', '渡口', 'draft', 18, 0);
                """
            )
        writing = home._continue_writing(db_path)
        self.assertEqual(writing["title"], "夜航船")
        self.assertEqual(writing["chapterTitle"], "渡口")
        self.assertEqual(writing["charCount"], 18)
        self.assertEqual(writing["href"], "/novel/p1/write/c1")
        self.assertIn("T", writing["lastOpenedAt"])

    def test_continue_writing_missing_db_is_none(self):
        self.assertIsNone(home._continue_writing(Path(tempfile.mkdtemp()) / "missing.db"))


if __name__ == "__main__":
    unittest.main()
