import hashlib
import json
import re
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from .models import Book, BookFavorite, Chapter, ContentInfo, Highlight, Paragraph, ReadingActivity, ReadingState


def _position(state):
    # Heartbeats only update the reading time and must not cause position conflicts.
    result = {
        "chapter_id": state.chapter_id if state else None,
        "paragraph_id": state.paragraph_id if state else None,
        "progress": float(state.progress or 0) if state else 0,
        "scroll_offset": state.scroll_offset if state else 0,
        "locator": state.locator if state else {},
        "reader_settings": state.reader_settings if state else {},
    }
    result["revision"] = hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()
    return result


async def current_state(session: AsyncSession, book_id: str) -> dict:
    if await session.get(Book, book_id) is None:
        raise HTTPException(404, "书籍不存在")
    return {
        "favorite": await session.get(BookFavorite, book_id) is not None,
        "state": _position(await session.get(ReadingState, book_id)),
    }


async def manifest(session: AsyncSession, book_id: str) -> dict:
    book = await session.get(Book, book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")
    chapters = list((await session.scalars(select(Chapter).where(Chapter.book_id == book_id).order_by(Chapter.order_index))).all())
    state = await session.get(ReadingState, book_id)
    return {
        "book_id": book.id,
        "title": book.title,
        "author": book.author,
        "chapters": [
            {"id": item.id, "title": item.title, "order_index": item.order_index, "total_chapters": len(chapters)}
            for item in chapters
        ],
        "favorite": await session.get(BookFavorite, book_id) is not None,
        "state": _position(state),
    }


async def chapter_content(session: AsyncSession, book_id: str, chapter_id: str) -> dict:
    chapter = await session.scalar(
        select(Chapter).where(Chapter.id == chapter_id, Chapter.book_id == book_id)
    )
    if chapter is None:
        raise HTTPException(status_code=404, detail="Chapter not found")
    paragraphs = list(
        (
            await session.scalars(
                select(Paragraph)
                .where(Paragraph.chapter_id == chapter_id)
                .options(selectinload(Paragraph.highlights))
                .order_by(Paragraph.order_index)
            )
        ).all()
    )
    book_chapters = list((await session.scalars(select(Chapter.id).where(Chapter.book_id == book_id))).all())
    return {
        "id": chapter.id,
        "title": chapter.title,
        "order_index": chapter.order_index,
        "total_chapters": len(book_chapters),
        "paragraphs": [
            {
                "id": item.id,
                "content": item.content,
                "kind": item.kind,
                "order_index": item.order_index,
                "highlights": [
                    {
                        "id": mark.id,
                        "paragraph_id": mark.paragraph_id,
                        "start_offset": mark.start_offset,
                        "end_offset": mark.end_offset,
                        "selected_text": mark.selected_text,
                        "color": mark.color,
                    }
                    for mark in item.highlights
                ],
            }
            for item in paragraphs
        ],
    }


async def search(session: AsyncSession, book_id: str, query: str) -> dict:
    keyword = query.strip()
    if not keyword:
        return {"items": [], "has_more": False}
    match_keyword = re.compile(re.escape(keyword), re.IGNORECASE)
    rows = list(
        (
            await session.execute(
                select(Paragraph, Chapter.title)
                .join(Chapter, Chapter.id == Paragraph.chapter_id)
                .where(Paragraph.book_id == book_id, Paragraph.content.icontains(keyword, autoescape=True))
                .order_by(Chapter.order_index, Chapter.id, Paragraph.order_index, Paragraph.id)
                .limit(41)
            )
        ).all()
    )
    return {
        "items": [
            {
                "paragraph_id": paragraph.id,
                "chapter_id": paragraph.chapter_id,
                "chapter_title": title,
                "excerpt": _search_excerpt(paragraph.content, match_keyword),
            }
            for paragraph, title in rows[:40]
        ],
        "has_more": len(rows) > 40,
    }


def _search_excerpt(content: str, keyword: re.Pattern[str]) -> str:
    match = keyword.search(content)
    if match is None:
        return content[:240]
    size = max(240, len(match.group()))
    start = max(0, min(match.start() - (size - len(match.group())) // 2, len(content) - size))
    end = start + size
    return ("…" if start else "") + content[start:end] + ("…" if end < len(content) else "")


async def save_state(session: AsyncSession, book_id: str, data: dict) -> dict:
    if "revision" in data:
        # Serialize the compare and write in this request's SQLite transaction.
        await session.execute(text("BEGIN IMMEDIATE"))
        existing = await session.get(ReadingState, book_id)
        if data["revision"] != _position(existing)["revision"]:
            await session.rollback()
            raise HTTPException(409, "其他设备已更新阅读位置")
    book = await session.get(Book, book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")
    chapter_id = data.get("chapter_id")
    paragraph_id = data.get("paragraph_id")
    if paragraph_id:
        paragraph_chapter = await session.scalar(
            select(Paragraph.chapter_id).where(Paragraph.id == paragraph_id, Paragraph.book_id == book_id)
        )
        if paragraph_chapter is None or (chapter_id and chapter_id != paragraph_chapter):
            raise HTTPException(status_code=409, detail="阅读位置已变化，请重新打开这本书")
        chapter_id = paragraph_chapter
    elif chapter_id:
        chapter = await session.get(Chapter, chapter_id)
        if chapter is None or chapter.book_id != book_id:
            raise HTTPException(status_code=409, detail="阅读位置已变化，请重新打开这本书")
    seconds = int(data.get("active_seconds") or data.get("seconds") or 0)
    activity = None
    if seconds > 0:
        day = datetime.now().date().isoformat()
        activity = await session.scalar(
            select(ReadingActivity).where(ReadingActivity.book_id == book_id, ReadingActivity.day == day)
        )
    state = await session.get(ReadingState, book_id)
    if state is None:
        state = ReadingState(book_id=book_id)
        session.add(state)
    if chapter_id and chapter_id != state.chapter_id:
        state.chapter_id = chapter_id
        state.paragraph_id = None
        state.locator = {}
    if "paragraph_id" in data:
        state.paragraph_id = paragraph_id or None
    if "progress" in data and data["progress"] is not None:
        state.progress = float(data["progress"])
        book.progress = state.progress
    if "scroll_offset" in data and data["scroll_offset"] is not None:
        state.scroll_offset = int(data["scroll_offset"])
    if "locator" in data and data["locator"] is not None:
        state.locator = data["locator"]
    if "reader_settings" in data and data["reader_settings"] is not None:
        state.reader_settings = data["reader_settings"]
    state.last_read_at = datetime.now(UTC)
    if seconds > 0:
        info = await session.get(ContentInfo, book_id)
        if info and info.reading_status in {"unread", "reading"}:
            info.reading_status = "read" if book.progress >= 99.9 else "reading"
        if activity is None:
            session.add(ReadingActivity(book_id=book_id, day=datetime.now().date().isoformat(), seconds=seconds))
        else:
            activity.seconds += seconds
    await session.commit()
    return {"ok": True, "progress": state.progress, "revision": _position(state)["revision"]}
