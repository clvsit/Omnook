from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from .database import LOCAL_LIBRARY_ID, get_session
from .models import Book, Chapter, DetachedAnnotation, Highlight, HighlightTags, Note, NoteTags, Paragraph, ReviewCard

router = APIRouter()


class TagsRequest(BaseModel):
    tags: list[str] = Field(max_length=12)


class CardRequest(BaseModel):
    source: Literal["note", "highlight"]
    source_id: str = Field(max_length=36)
    question: str = Field(min_length=1, max_length=2000)
    answer: str = Field(min_length=1, max_length=12000)


class CardEdit(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    answer: str = Field(min_length=1, max_length=12000)


class GradeRequest(BaseModel):
    grade: Literal["again", "hard", "good", "easy"]
    revision: int = Field(ge=0)


async def all_notes(session, query="", tag="", book_id=None):
    rows = (await session.execute(
        select(Note, Book.title, Chapter.title, Highlight.selected_text, Paragraph.content, NoteTags.tags, DetachedAnnotation)
        .join(Book, Book.id == Note.book_id).outerjoin(Chapter, Chapter.id == Note.chapter_id)
        .outerjoin(Highlight, Highlight.id == Note.highlight_id).outerjoin(Paragraph, Paragraph.id == Note.paragraph_id)
        .outerjoin(NoteTags, NoteTags.note_id == Note.id).outerjoin(DetachedAnnotation, DetachedAnnotation.note_id == Note.id)
        .where(Book.library_id == LOCAL_LIBRARY_ID).order_by(Note.updated_at.desc())
    )).all()
    items, tags = [], set()
    for note, book_title, chapter_title, selected, paragraph, labels, detached in rows:
        labels = labels or []
        tags.update(labels)
        excerpt = (detached.excerpt if detached else None) or selected or paragraph or ""
        if book_id and note.book_id != book_id or tag and tag not in labels:
            continue
        if query and query.casefold() not in " ".join([note.title or "", note.content, excerpt, book_title]).casefold():
            continue
        items.append({"id": note.id, "type": "note", "book_id": note.book_id, "book_title": book_title,
                      "chapter_id": note.chapter_id, "chapter_title": chapter_title or (detached.chapter_title if detached else None),
                      "paragraph_id": note.paragraph_id, "title": note.title or "", "content": note.content,
                      "excerpt": excerpt, "tags": labels, "updated_at": note.updated_at})
    return items, sorted(tags)


@router.get("/notes")
async def notes_center(query: str = Query(default="", max_length=300), tag: str = "", book_id: str | None = None,
                       page: int = Query(default=1, ge=1), session=Depends(get_session)):
    items, tags = await all_notes(session, query, tag, book_id)
    # Highlights without a note remain discoverable and can become review cards.
    rows = (await session.execute(select(Highlight, Book.title, Chapter.title, HighlightTags.tags)
        .select_from(Highlight).join(Book, Book.id == Highlight.book_id).join(Chapter, Chapter.id == Highlight.chapter_id)
        .outerjoin(HighlightTags, HighlightTags.highlight_id == Highlight.id)
        .where(Book.library_id == LOCAL_LIBRARY_ID, ~select(Note.id).where(Note.highlight_id == Highlight.id).exists())
        .order_by(Highlight.updated_at.desc()))).all()
    labels_all = set(tags)
    for mark, title, chapter, labels in rows:
        labels = labels or []
        labels_all.update(labels)
        if (book_id and mark.book_id != book_id or tag and tag not in labels
                or query and query.casefold() not in (mark.selected_text + title).casefold()):
            continue
        items.append({"id": mark.id, "type": "highlight", "book_id": mark.book_id, "book_title": title,
                      "chapter_id": mark.chapter_id, "chapter_title": chapter, "paragraph_id": mark.paragraph_id,
                      "title": "摘录", "content": "", "excerpt": mark.selected_text, "tags": labels, "updated_at": mark.updated_at})
    items.sort(key=lambda item: item["updated_at"], reverse=True)
    return {"items": items[(page - 1) * 40:page * 40], "total": len(items), "tags": sorted(labels_all)}


@router.put("/notes/{note_id}/tags")
async def set_tags(note_id: str, data: TagsRequest, session=Depends(get_session), kind: Literal["note", "highlight"] = "note"):
    note = await session.get(Note if kind == "note" else Highlight, note_id)
    if note is None:
        raise HTTPException(404, "笔记已不存在")
    labels = list(dict.fromkeys(tag.strip() for tag in data.tags if tag.strip()))
    if any(len(tag) > 40 for tag in labels):
        raise HTTPException(422, "每个标签最多 40 个字")
    model = NoteTags if kind == "note" else HighlightTags
    item = await session.get(model, note_id)
    if item is None:
        item = model(**{"note_id" if kind == "note" else "highlight_id": note_id})
        session.add(item)
    item.tags = labels
    await session.commit()
    return {"tags": labels}


def card_payload(card, book_title="", chapter_id=None):
    return {"id": card.id, "book_id": card.book_id, "book_title": book_title, "paragraph_id": card.paragraph_id,
            "chapter_id": chapter_id, "question": card.question, "answer": card.answer,
            "due_at": card.due_at.replace(tzinfo=UTC).isoformat(), "interval_days": card.interval_days, "revision": card.revision}


@router.post("/cards")
async def create_card(data: CardRequest, session=Depends(get_session)):
    if not data.question.strip() or not data.answer.strip():
        raise HTTPException(422, "请填写问题和答案")
    source = await session.get(Note if data.source == "note" else Highlight, data.source_id)
    if source is None:
        raise HTTPException(404, "来源已不存在")
    key = f"{data.source}:{data.source_id}"
    card = await session.scalar(select(ReviewCard).where(ReviewCard.source_key == key))
    if card is None:
        card = ReviewCard(book_id=source.book_id, paragraph_id=source.paragraph_id, source_key=key,
                          question=data.question.strip(), answer=data.answer.strip(), due_at=datetime.now(UTC))
        session.add(card)
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            card = await session.scalar(select(ReviewCard).where(ReviewCard.source_key == key))
    return card_payload(card)


@router.get("/cards")
async def cards(due_only: bool = True, session=Depends(get_session)):
    query = select(ReviewCard, Book.title, Paragraph.chapter_id).select_from(ReviewCard).join(Book, Book.id == ReviewCard.book_id).outerjoin(Paragraph, Paragraph.id == ReviewCard.paragraph_id)
    if due_only:
        query = query.where(ReviewCard.due_at <= datetime.now(UTC))
    rows = (await session.execute(query.order_by(ReviewCard.due_at).limit(200))).all()
    return {"items": [card_payload(card, title, chapter) for card, title, chapter in rows]}


@router.patch("/cards/{card_id}")
async def edit_card(card_id: str, data: CardEdit, session=Depends(get_session)):
    if not data.question.strip() or not data.answer.strip():
        raise HTTPException(422, "请填写问题和答案")
    result = await session.execute(update(ReviewCard).where(ReviewCard.id == card_id).values(
        question=data.question.strip(), answer=data.answer.strip(), revision=ReviewCard.revision + 1))
    if result.rowcount != 1:
        raise HTTPException(404, "复习卡片已不存在")
    card = await session.get(ReviewCard, card_id)
    await session.commit()
    return card_payload(card)


@router.delete("/cards/{card_id}", status_code=204)
async def delete_card(card_id: str, session=Depends(get_session)):
    card = await session.get(ReviewCard, card_id)
    if card is None:
        raise HTTPException(404, "复习卡片已不存在")
    await session.delete(card)
    await session.commit()


@router.post("/cards/{card_id}/grade")
async def grade_card(card_id: str, data: GradeRequest, session=Depends(get_session)):
    # Serialize and reject repeated submissions from stale tabs.
    result = await session.execute(update(ReviewCard).where(ReviewCard.id == card_id, ReviewCard.revision == data.revision)
                                   .values(revision=ReviewCard.revision + 1))
    if result.rowcount != 1:
        raise HTTPException(409, "卡片已更新，请刷新复习列表")
    card = await session.get(ReviewCard, card_id)
    interval = {"again": 0, "hard": max(1, round(card.interval_days * 1.2)),
                "good": max(1, card.interval_days * 2), "easy": max(4, card.interval_days * 3)}[data.grade]
    card.interval_days = min(365, interval)
    card.due_at = datetime.now(UTC) + (timedelta(minutes=10) if data.grade == "again" else timedelta(days=card.interval_days))
    await session.commit()
    return card_payload(card)
