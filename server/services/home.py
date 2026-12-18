"""Assemble a living-room snapshot for the home dashboard."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import quote, urlencode

from config import NOVEL_DIR, PROJECT_ROOT

ITEM_LIMIT = 3
REVIEW_LOOKBACK_DAYS = 7
BOOKLIGHT_DB = PROJECT_ROOT / "data" / "booklight" / "booklight.db"


def _href(route: str, **params: object) -> str:
    query = urlencode(
        {key: value for key, value in params.items() if value not in (None, "")},
        quote_via=quote,
    )
    return f"{route}?{query}" if query else route


def _as_datetime(value: object) -> datetime | None:
    if isinstance(value, datetime):
        return value
    text = str(value or "").strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = f"{text[:-1]}+00:00"
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def _most_recent(items: list[dict], key: str = "lastPlayed") -> dict | None:
    ranked: list[tuple[datetime, dict]] = []
    for item in items:
        stamp = _as_datetime(item.get(key))
        if stamp is None:
            continue
        ranked.append((stamp, item))
    if not ranked:
        return None
    ranked.sort(key=lambda row: row[0], reverse=True)
    return ranked[0][1]


def _clip(text: object, limit: int = 140) -> str:
    compact = " ".join(str(text or "").split())
    if len(compact) <= limit:
        return compact
    return f"{compact[: limit - 1].rstrip()}…"


def _level_title(level: int) -> str:
    if level >= 20:
        return "冒险大师"
    if level >= 10:
        return "远征者"
    if level >= 5:
        return "坚定旅者"
    return "见习者"


def _continue_video() -> dict | None:
    from services.video import read_video_info

    video = _most_recent(read_video_info().get("videos") or [])
    if not video:
        return None
    file_name = video.get("fileName") or ""
    preview = video.get("url") if video.get("sourceType") == "network" else video.get("path")
    return {
        "fileName": file_name,
        "title": video.get("title") or Path(file_name).stem,
        "author": video.get("author") or "",
        "duration": video.get("duration") or 0,
        "resume": video.get("resume"),
        "lastPlayed": video.get("lastPlayed"),
        "orientation": video.get("orientation") or "",
        "sourceType": video.get("sourceType") or "local",
        "previewUrl": preview or "",
        "href": _href("/video", file=file_name),
    }


def _continue_audio() -> dict | None:
    from services.audio import read_audio_info

    audio = _most_recent(read_audio_info().get("audios") or [])
    if not audio:
        return None
    file_name = audio.get("fileName") or ""
    return {
        "fileName": file_name,
        "title": audio.get("title") or Path(file_name).stem,
        "author": audio.get("author") or "",
        "lastPlayed": audio.get("lastPlayed"),
        "listenDuration": audio.get("listenDuration") or 0,
        "resume": audio.get("resume"),
        "href": _href("/audio", file=file_name),
    }


def _rss_card(item: dict, status: str) -> dict:
    return {
        "id": item.get("id") or "",
        "title": item.get("title") or "未命名",
        "feedName": item.get("feedName") or "",
        "published": item.get("published") or item.get("fetchedAt") or "",
        "summary": _clip(item.get("summary") or ""),
        "href": _href("/rss", status=status, item=item.get("id")),
    }


def _rss_brief() -> dict:
    from services.rss import list_items

    unread = list_items(status="unread", page=1, page_size=ITEM_LIMIT)
    later = list_items(status="later", page=1, page_size=ITEM_LIMIT)
    counts = unread.get("counts") or {}
    return {
        "unread": int(counts.get("unread") or 0),
        "later": int(counts.get("later") or 0),
        "unreadItems": [_rss_card(item, "unread") for item in unread.get("items") or []],
        "laterItems": [_rss_card(item, "later") for item in later.get("items") or []],
        "href": _href("/rss", status="unread"),
        "laterHref": _href("/rss", status="later"),
    }


def _quest_brief() -> dict | None:
    from quest.config import get_settings
    from quest.models import PenaltyStatus, TaskType
    from quest.repository import FileRepository
    from quest.services import QuestService, level_for

    settings = get_settings()
    service = QuestService(FileRepository(settings.data_dir, settings.backup_limit))
    state = service.repository.load()
    today = service._today(state)
    stats = service._stats(state, today)
    scheduled = [task for task in state.tasks if service._scheduled(task, today)]
    focus = [task for task in scheduled if task.focus_date == today][:3]
    pending = [record for record in state.penalty_records if record.status == PenaltyStatus.PENDING]
    level = level_for(state.player.total_xp)

    tomorrow_focus = ""
    tomorrow_focus_date = ""
    for offset in range(1, REVIEW_LOOKBACK_DAYS + 1):
        key = (today - timedelta(days=offset)).isoformat()
        review = state.reviews.get(key)
        text = (review.tomorrow_focus if review else "") or ""
        if text.strip():
            tomorrow_focus = text.strip()
            tomorrow_focus_date = key
            break

    def is_done(task) -> bool:
        count = service._check_in_count(task, today, state)
        if task.type == TaskType.HABIT:
            return count >= task.target_count
        return count > 0

    return {
        "nickname": state.player.nickname or "冒险者",
        "level": level,
        "levelTitle": _level_title(level),
        "xp": state.player.total_xp,
        "coins": state.player.coins,
        "streak": state.player.current_streak,
        "today": today.isoformat(),
        "stats": {
            "completed": stats.completed,
            "coins": stats.coins,
            "rate": stats.rate,
        },
        "taskCount": len(scheduled),
        "focusTasks": [
            {
                "id": task.id,
                "title": task.title,
                "note": task.note,
                "done": is_done(task),
            }
            for task in focus
        ],
        "pendingPenalties": len(pending),
        "pendingPenaltyTitle": pending[0].penalty_title if pending else "",
        "tomorrowFocus": tomorrow_focus,
        "tomorrowFocusDate": tomorrow_focus_date,
        "href": "/plan-todo/today",
    }


def _recent_book(db_path: Path = BOOKLIGHT_DB) -> dict | None:
    if not db_path.exists():
        return None
    try:
        with sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True) as connection:
            connection.row_factory = sqlite3.Row
            row = connection.execute(
                """
                SELECT
                    books.id,
                    books.title,
                    books.author,
                    books.progress AS book_progress,
                    books.cover_path,
                    reading_states.progress AS reading_progress,
                    reading_states.last_read_at,
                    chapters.title AS chapter_title
                FROM books
                JOIN reading_states ON reading_states.book_id = books.id
                LEFT JOIN chapters ON chapters.id = reading_states.chapter_id
                WHERE reading_states.last_read_at IS NOT NULL
                ORDER BY reading_states.last_read_at DESC
                LIMIT 1
                """
            ).fetchone()
    except sqlite3.Error:
        return None
    if row is None:
        return None
    book_id = row["id"]
    progress = row["reading_progress"]
    if progress is None:
        progress = row["book_progress"] or 0
    last_read = _as_datetime(row["last_read_at"])
    return {
        "id": book_id,
        "title": row["title"] or "未命名书籍",
        "author": row["author"] or "",
        "progress": float(progress or 0),
        "currentChapter": row["chapter_title"] or "",
        "lastReadAt": last_read.isoformat() if last_read else "",
        "coverUrl": f"/api/v1/books/{book_id}/cover" if row["cover_path"] else "",
        "href": f"/booklight/read/{book_id}",
    }


def _continue_writing(db_path: Path | None = None) -> dict | None:
    path = db_path if db_path is not None else (NOVEL_DIR / "novels.db")
    if not path.exists():
        return None
    try:
        with sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True) as connection:
            connection.row_factory = sqlite3.Row
            row = connection.execute(
                """
                SELECT
                    projects.id,
                    projects.title,
                    projects.genre,
                    projects.premise,
                    projects.last_chapter_id,
                    projects.last_opened_at,
                    chapters.id AS chapter_id,
                    chapters.title AS chapter_title,
                    chapters.status AS chapter_status,
                    chapters.char_count,
                    chapters.order_index
                FROM projects
                LEFT JOIN chapters ON chapters.id = projects.last_chapter_id
                WHERE projects.last_opened_at IS NOT NULL
                ORDER BY projects.last_opened_at DESC
                LIMIT 1
                """
            ).fetchone()
    except sqlite3.Error:
        return None
    if row is None:
        return None
    project_id = row["id"]
    chapter_id = row["chapter_id"] or row["last_chapter_id"]
    last_opened = _as_datetime(row["last_opened_at"])
    if chapter_id:
        href = f"/novel/{project_id}/write/{chapter_id}"
    else:
        href = f"/novel/{project_id}"
    return {
        "id": project_id,
        "title": row["title"] or "未命名小说",
        "genre": row["genre"] or "",
        "premise": _clip(row["premise"] or "", 80),
        "chapterId": chapter_id or "",
        "chapterTitle": row["chapter_title"] or "",
        "chapterStatus": row["chapter_status"] or "",
        "charCount": int(row["char_count"] or 0),
        "orderIndex": int(row["order_index"] or 0),
        "lastOpenedAt": last_opened.isoformat() if last_opened else "",
        "href": href,
    }


def _safe(factory, fallback):
    try:
        return factory()
    except Exception:
        return fallback


def build_home() -> dict:
    from time import perf_counter

    started = perf_counter()
    timings = []

    def timed(name, factory, fallback):
        before = perf_counter()
        result = _safe(factory, fallback)
        timings.append(f"{name}={(perf_counter()-before)*1000:.1f}")
        return result

    video = timed("continue_video", _continue_video, None)
    audio = timed("continue_audio", _continue_audio, None)
    from services.article import last_read_article
    article = timed("continue_article", last_read_article, None)
    if article:
        article["href"] = _href("/articles", path=article["path"])
    snapshot = {
        "success": True,
        "generatedAt": datetime.now().astimezone().isoformat(),
        "continueWatching": {
            "article": article,
            "video": video,
            "audio": audio,
        },
        "quest": timed("quest_brief", _quest_brief, None),
        "rss": timed("rss_brief", _rss_brief, {"unread": 0, "later": 0, "unreadItems": [], "laterItems": [], "href": "/rss", "laterHref": "/rss?status=later"}),
        "book": timed("recent_book", _recent_book, None),
        "continueWriting": timed("continue_writing", _continue_writing, None),
    }
    print(f"[startup] /api/home (ms) {' '.join(timings)} total={(perf_counter()-started)*1000:.1f}", flush=True)
    return snapshot
