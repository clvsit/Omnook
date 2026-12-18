from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from . import achievements
from .database import LOCAL_LIBRARY_ID
from .models import Book, Chapter, DetachedAnnotation, Highlight, Note, Paragraph
from .schemas_extra import AchievementItemResponse
from .schemas_notes import (
    ChapterNoteResponse,
    ChapterNoteUpsert,
    DetachedHighlightResponse,
    HighlightCreate,
    HighlightResponse,
    HighlightUpdate,
    NoteCreate,
    NoteListResponse,
    NoteResponse,
    NoteUpdate,
)

CHAPTER_NOTE_SOURCE = "chapter"


async def _require_book(session: AsyncSession, book_id: str) -> None:
    exists = await session.scalar(select(Book.id).where(Book.id == book_id, Book.library_id == LOCAL_LIBRARY_ID))
    if not exists:
        raise HTTPException(status_code=404, detail="Book not found")


def _highlight_response(item: Highlight) -> HighlightResponse:
    return HighlightResponse.model_validate(item, from_attributes=True)


async def create_highlight(session: AsyncSession, data: HighlightCreate) -> HighlightResponse:
    await _require_book(session, data.book_id)
    paragraph = await session.scalar(
        select(Paragraph).where(
            Paragraph.id == data.paragraph_id,
            Paragraph.book_id == data.book_id,
            Paragraph.chapter_id == data.chapter_id,
        )
    )
    if paragraph is None:
        raise HTTPException(status_code=404, detail="Paragraph not found")
    # Browser selection offsets count UTF-16 code units.
    source = paragraph.content.encode("utf-16-le")
    start = data.start_offset * 2
    end = data.end_offset * 2
    if end > len(source) or source[start:end] != data.selected_text.encode("utf-16-le"):
        raise HTTPException(status_code=409, detail="划线范围与原文不匹配")
    item = Highlight(**data.model_dump())
    session.add(item)
    await session.commit()
    await session.refresh(item)
    return _highlight_response(item)


async def update_highlight(session: AsyncSession, highlight_id: str, data: HighlightUpdate) -> HighlightResponse:
    item = await session.get(Highlight, highlight_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Highlight not found")
    item.color = data.color
    await session.commit()
    await session.refresh(item)
    return _highlight_response(item)


async def delete_highlight(session: AsyncSession, highlight_id: str) -> None:
    item = await session.get(Highlight, highlight_id)
    if item is None:
        item = await session.get(DetachedAnnotation, highlight_id)
        if item is None or item.note_id is not None:
            raise HTTPException(status_code=404, detail="Highlight not found")
    await session.delete(item)
    await session.commit()


async def _note_response(session: AsyncSession, note_id: str) -> NoteResponse:
    row = (
        await session.execute(
            select(Note, Chapter.title, Paragraph.content, Highlight.selected_text, Highlight.color, DetachedAnnotation)
            .outerjoin(Chapter, Chapter.id == Note.chapter_id)
            .outerjoin(Paragraph, Paragraph.id == Note.paragraph_id)
            .outerjoin(Highlight, Highlight.id == Note.highlight_id)
            .outerjoin(DetachedAnnotation, DetachedAnnotation.note_id == Note.id)
            .where(Note.id == note_id)
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Note not found")
    note, chapter_title, paragraph_content, selected_text, color, detached = row
    return NoteResponse(
        id=note.id,
        book_id=note.book_id,
        chapter_id=note.chapter_id,
        chapter_title=detached.chapter_title if detached else chapter_title,
        paragraph_id=note.paragraph_id,
        paragraph_excerpt=detached.excerpt if detached else paragraph_content[:180] if paragraph_content else None,
        highlight_id=note.highlight_id,
        selected_text=detached.excerpt if detached and detached.highlight_color else selected_text,
        highlight_color=detached.highlight_color if detached else color,
        title=note.title,
        content=note.content,
        source=note.source,
        created_at=note.created_at,
        updated_at=note.updated_at,
        location_pending=detached is not None,
    )


async def list_notes(session: AsyncSession, book_id: str, *, query: str | None, chapter_id: str | None) -> NoteListResponse:
    await _require_book(session, book_id)
    filters = [Note.book_id == book_id]
    if chapter_id:
        filters.append(Note.chapter_id == chapter_id)
    if query and query.strip():
        keyword = f"%{query.strip()}%"
        filters.append(or_(Note.title.ilike(keyword), Note.content.ilike(keyword)))
    ids = list((await session.scalars(select(Note.id).where(*filters).order_by(Note.updated_at.desc()))).all())
    detached_highlights = []
    if not chapter_id:
        archived = select(DetachedAnnotation).where(
            DetachedAnnotation.book_id == book_id, DetachedAnnotation.note_id.is_(None),
        )
        if query and query.strip():
            archived = archived.where(DetachedAnnotation.excerpt.icontains(query.strip(), autoescape=True))
        detached_highlights = [
            DetachedHighlightResponse(
                id=item.id, chapter_title=item.chapter_title, selected_text=item.excerpt, color=item.highlight_color,
            )
            for item in (await session.scalars(archived.order_by(DetachedAnnotation.chapter_title, DetachedAnnotation.id))).all()
        ]
    return NoteListResponse(
        items=[await _note_response(session, note_id) for note_id in ids],
        total=len(ids), detached_highlights=detached_highlights,
    )


async def create_note(session: AsyncSession, data: NoteCreate) -> NoteResponse:
    await _require_book(session, data.book_id)
    item = Note(**data.model_dump(), source="user")
    session.add(item)
    await session.flush()
    await achievements.recalculate(session, commit=False)
    await session.commit()
    return await _note_response(session, item.id)


async def update_note(session: AsyncSession, note_id: str, data: NoteUpdate) -> NoteResponse:
    item = await session.get(Note, note_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Note not found")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(item, field, value)
    await session.flush()
    await achievements.recalculate(session, commit=False)
    await session.commit()
    return await _note_response(session, item.id)


async def delete_note(session: AsyncSession, note_id: str) -> None:
    item = await session.get(Note, note_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Note not found")
    await session.delete(item)
    await session.commit()


async def record_note_return(session: AsyncSession, note_id: str) -> tuple[bool, list[AchievementItemResponse]]:
    item = await session.get(Note, note_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Note not found")
    recorded = False
    newly_unlocked: list[AchievementItemResponse] = []
    await session.commit()
    return recorded, newly_unlocked


async def export_notes(session: AsyncSession, book_id: str, export_id: str) -> tuple[str, str]:
    book = await session.get(Book, book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")
    result = await list_notes(session, book_id, query=None, chapter_id=None)
    sections = [f"# {book.title}", ""]
    for item in result.items:
        sections.extend([f"## {item.title or '无标题笔记'}", ""])
        if item.location_pending:
            sections.extend(["待重新定位", ""])
            if item.paragraph_excerpt:
                sections.extend([f"> {item.paragraph_excerpt}", ""])
        sections.extend([item.content, "", "---", ""])
    if result.detached_highlights:
        sections.extend(["## 待重新定位的划线", ""])
        for item in result.detached_highlights:
            sections.extend([f"### {item.chapter_title or '原章节未知'}", "", f"> {item.selected_text}", ""])
    return f"{book.title} - 笔记.md", "\n".join(sections).rstrip() + "\n"


async def get_chapter_note(session: AsyncSession, book_id: str, chapter_id: str) -> ChapterNoteResponse:
    await _require_book(session, book_id)
    chapter = await session.get(Chapter, chapter_id)
    if chapter is None or chapter.book_id != book_id:
        raise HTTPException(status_code=404, detail="Chapter not found")
    note = await session.scalar(
        select(Note)
        .where(Note.book_id == book_id, Note.chapter_id == chapter_id, Note.source == CHAPTER_NOTE_SOURCE, Note.paragraph_id.is_(None))
        .order_by(Note.updated_at.desc())
    )
    return ChapterNoteResponse(
        id=note.id if note else None,
        book_id=book_id,
        chapter_id=chapter_id,
        chapter_title=chapter.title,
        content=note.content if note else "",
        updated_at=note.updated_at if note else None,
    )


async def upsert_chapter_note(session: AsyncSession, book_id: str, chapter_id: str, data: ChapterNoteUpsert) -> ChapterNoteResponse:
    await _require_book(session, book_id)
    chapter = await session.get(Chapter, chapter_id)
    if chapter is None or chapter.book_id != book_id:
        raise HTTPException(status_code=404, detail="Chapter not found")
    content = data.content or ""
    note = await session.scalar(
        select(Note).where(Note.book_id == book_id, Note.chapter_id == chapter_id, Note.source == CHAPTER_NOTE_SOURCE, Note.paragraph_id.is_(None))
    )
    if note is None:
        if not content.strip():
            return await get_chapter_note(session, book_id, chapter_id)
        note = Note(book_id=book_id, chapter_id=chapter_id, title=chapter.title[:300], content=content, source=CHAPTER_NOTE_SOURCE)
        session.add(note)
    else:
        note.content = content
        note.title = chapter.title[:300]
    await session.commit()
    await session.refresh(note)
    return await get_chapter_note(session, book_id, chapter_id)
