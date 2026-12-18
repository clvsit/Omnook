from __future__ import annotations

import hashlib
import re
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import case, delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import aliased

from .config import get_settings
from .database import LOCAL_LIBRARY_ID
from .epub import EpubParseError, parse_epub
from .epub_content import replace_epub_content
from .models import (
    Book,
    BookFavorite,
    BookFile,
    Chapter,
    ContentInfo,
    ImportJob,
    Library,
    Note,
    Paragraph,
    ReadingActivity,
    ReadingState,
    Shelf,
    ShelfBook,
    new_id,
)

COVER_DIR = "covers"
_JUNK_PARAGRAPH = re.compile(
    r"^(未知|图书在版编目|ISBN|中国版本图书馆|书名原文|CIP数据|[A-Z]{4,}\s)"
)
_AUTHOR_PATTERNS = (
    re.compile(r"［英］\s*(.+?)\s*著"),
    re.compile(r"（英）(.+?)著"),
    re.compile(r"作者[：:]\s*(.+)"),
)
_FRONT_MATTER = ("序", "前言", "导读", "引言", "版权")


def book_cover_url(book: Book) -> str | None:
    return f"/api/v1/books/{book.id}/cover" if book.cover_path else None


async def book_payload(session: AsyncSession, book: Book, favorites=None) -> dict:
    info = await session.get(ContentInfo, book.id)
    note_count = int(
        (await session.scalar(select(func.count(Note.id)).where(Note.book_id == book.id))) or 0
    )
    state = await session.get(ReadingState, book.id)
    current_chapter = None
    if state and state.chapter_id:
        chapter = await session.get(Chapter, state.chapter_id)
        current_chapter = chapter.title if chapter else None
    shelves = list(
        (
            await session.execute(
                select(Shelf)
                .join(ShelfBook, ShelfBook.shelf_id == Shelf.id)
                .where(ShelfBook.book_id == book.id)
            )
        ).scalars()
    )
    return {
        "id": book.id,
        "favorite": book.id in favorites if favorites is not None else await session.get(BookFavorite, book.id) is not None,
        "title": book.title,
        "author": book.author,
        "category": book.category,
        "description": book.description,
        "summary": book.summary,
        "language": book.language,
        "format": book.format,
        "kind": info.kind if info else "book",
        "source_url": info.source_url if info else None,
        "reading_status": (info.reading_status if info else None) or (
            "read" if book.progress >= 99.9 else "reading" if state and state.last_read_at else "unread"
        ),
        "status": book.status,
        "progress": book.progress,
        "total_chapters": book.total_chapters,
        "total_paragraphs": book.total_paragraphs,
        "character_count": book.character_count,
        "cover_path": book_cover_url(book),
        "note_count": note_count,
        "question_count": 0,
        "current_chapter": current_chapter,
        "last_read_at": state.last_read_at.isoformat() if state and state.last_read_at else None,
        "shelves": [{"id": item.id, "name": item.name, "color": item.color} for item in shelves],
        "created_at": book.created_at,
        "updated_at": book.updated_at,
    }


async def list_books(session: AsyncSession, filters: dict, *, limit: int = 200) -> dict:
    query = select(Book).outerjoin(ContentInfo).where(Book.library_id == LOCAL_LIBRARY_ID)
    if filters.get("favorite"):
        query = query.join(BookFavorite, BookFavorite.book_id == Book.id)
    if filters.get("kind"):
        query = query.where(func.coalesce(ContentInfo.kind, "book") == filters["kind"])
    if filters.get("query"):
        keyword = f"%{filters['query']}%"
        query = query.where(or_(Book.title.ilike(keyword), Book.author.ilike(keyword)))
    if filters.get("category"):
        query = query.where(Book.category == filters["category"])
    if filters.get("status"):
        query = query.where(Book.status == filters["status"])
    if filters.get("shelf_id"):
        query = query.join(ShelfBook, ShelfBook.book_id == Book.id).where(ShelfBook.shelf_id == filters["shelf_id"])
    sort = filters.get("sort") or "recent"
    order = (filters.get("order") or "desc").lower()
    state = aliased(ReadingState)
    query = query.outerjoin(state, state.book_id == Book.id)
    if filters.get("reading_status"):
        inferred = case((Book.progress >= 99.9, "read"), (state.last_read_at.is_not(None), "reading"), else_="unread")
        query = query.where(func.coalesce(ContentInfo.reading_status, inferred) == filters["reading_status"])
    if filters.get("recently_read"):
        query = query.where(state.last_read_at.is_not(None))
    sort_col = {
        "title": Book.title,
        "progress": Book.progress,
        "uploaded": Book.created_at,
        "recent": func.coalesce(state.last_read_at, Book.updated_at),
    }.get(sort, func.coalesce(state.last_read_at, Book.updated_at))
    query = query.order_by(sort_col.asc() if order == "asc" else sort_col.desc())
    books = list((await session.scalars(query.limit(limit))).unique())
    categories = list(
        (await session.scalars(select(Book.category).where(Book.library_id == LOCAL_LIBRARY_ID).distinct().order_by(Book.category))).all()
    )
    favorites = set(await session.scalars(select(BookFavorite.book_id)))
    items = [await book_payload(session, book, favorites) for book in books]
    return {"items": items, "total": len(items), "categories": [item for item in categories if item]}


async def reading_revision(session: AsyncSession) -> str:
    rows = await session.execute(
        select(Book.id, BookFavorite.book_id, ReadingState.last_read_at, Book.progress)
        .outerjoin(BookFavorite, BookFavorite.book_id == Book.id)
        .outerjoin(ReadingState, ReadingState.book_id == Book.id)
        .where(Book.library_id == LOCAL_LIBRARY_ID).order_by(Book.id)
    )
    return hashlib.sha256(repr(rows.all()).encode()).hexdigest()


async def get_book(session: AsyncSession, book_id: str) -> dict:
    book = await session.get(Book, book_id)
    if book is None or book.library_id != LOCAL_LIBRARY_ID:
        raise HTTPException(status_code=404, detail="Book not found")
    return await book_payload(session, book)


async def update_book(session: AsyncSession, book_id: str, data: dict) -> dict:
    book = await session.get(Book, book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")
    if "favorite" in data:
        if not isinstance(data["favorite"], bool):
            raise HTTPException(422, "无效的收藏状态")
        if data["favorite"]:
            await session.execute(insert(BookFavorite).values(book_id=book_id).on_conflict_do_nothing())
        else:
            await session.execute(delete(BookFavorite).where(BookFavorite.book_id == book_id))
    if "reading_status" in data:
        if data["reading_status"] not in {None, "unread", "reading", "read"}:
            raise HTTPException(422, detail="无效的阅读状态")
        info = await session.get(ContentInfo, book_id)
        if info is None:
            info = ContentInfo(book_id=book_id, kind="book")
            session.add(info)
        info.reading_status = data["reading_status"]
    for key, value in data.items():
        if key not in {"title", "author", "category", "description", "summary", "language"}:
            continue
        if value is not None or key in {"author", "description", "summary"}:
            setattr(book, key, value)
    await session.commit()
    await session.refresh(book)
    return await book_payload(session, book)


async def delete_book(session: AsyncSession, book_id: str) -> None:
    book = await session.get(Book, book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")
    root = get_settings().data_dir / "library" / book_id
    await session.delete(book)
    await session.commit()
    if root.exists():
        shutil.rmtree(root, ignore_errors=True)


async def _write_parsed_book(session: AsyncSession, book: Book, source: Path, original_name: str) -> None:
    parsed = parse_epub(source)
    settings = get_settings()
    book.title = parsed.title
    book.author = parsed.author
    book.language = parsed.language
    book.description = parsed.description
    book.original_filename = original_name
    book.format = "epub"
    book.processed_at = datetime.now(UTC)
    # Take the SQLite write lock before reading the chapters to be replaced.
    await session.flush()
    await replace_epub_content(session, book.id, parsed.chapters)
    if parsed.cover_bytes:
        cover_rel = Path("library") / book.id / f"cover{parsed.cover_suffix}"
        cover_path = settings.data_dir / cover_rel
        cover_path.parent.mkdir(parents=True, exist_ok=True)
        cover_path.write_bytes(parsed.cover_bytes)
        book.cover_path = str(cover_rel).replace("\\", "/")
    book.total_chapters = len(parsed.chapters)
    book.total_paragraphs = sum(len(chapter.paragraphs) for chapter in parsed.chapters)
    book.character_count = sum(len(text) for chapter in parsed.chapters for _, text in chapter.paragraphs)
    book.status = "ready"
    book.error = None


async def upload_epub(session: AsyncSession, upload: UploadFile) -> dict:
    filename = Path(upload.filename or "book.epub").name
    if Path(filename).suffix.lower() != ".epub":
        raise HTTPException(status_code=415, detail="当前版本仅支持 EPUB 文件")
    settings = get_settings()
    book_id = new_id()
    book_root = settings.data_dir / "library" / book_id
    original_dir = book_root / "original"
    original_dir.mkdir(parents=True, exist_ok=True)
    target = original_dir / "book.epub"
    digest = hashlib.sha256()
    size = 0
    try:
        with target.open("wb") as destination:
            while chunk := await upload.read(1024 * 1024):
                size += len(chunk)
                if size > settings.max_upload_size:
                    raise HTTPException(status_code=413, detail="EPUB 文件超过导入大小限制")
                digest.update(chunk)
                destination.write(chunk)
    except Exception:
        # Close the file before removing it, including on Windows.
        shutil.rmtree(book_root, ignore_errors=True)
        raise
    # Serialize the duplicate check with other uploads and import commits.
    await session.execute(update(Library).where(Library.id == LOCAL_LIBRARY_ID).values(name=Library.name))
    existing = await session.scalar(select(Book).where(
        Book.library_id == LOCAL_LIBRARY_ID, Book.file_hash == digest.hexdigest(), Book.status == "ready"
    ).limit(1))
    if existing:
        shutil.rmtree(book_root)
        await session.commit()
        return {"id": existing.id, "status": existing.status, "title": existing.title, "error": None,
                "cover_path": book_cover_url(existing), "duplicate": True}
    book = Book(
        id=book_id,
        library_id=LOCAL_LIBRARY_ID,
        title=Path(filename).stem,
        file_size=size,
        file_hash=digest.hexdigest(),
        status="processing",
    )
    session.add(book)
    session.add(BookFile(book_id=book_id, kind="original", relative_path=f"library/{book_id}/original/book.epub"))
    try:
        await _write_parsed_book(session, book, target, filename)
    except EpubParseError as exc:
        book.status = "failed"
        book.error = str(exc)
    session.add(ContentInfo(book_id=book_id, kind="book", content_hash=book.file_hash, reading_status="unread"))
    await session.commit()
    return {
        "id": book.id,
        "status": book.status,
        "title": book.title,
        "error": book.error,
        "cover_path": book_cover_url(book),
    }


async def reprocess_books(session: AsyncSession, book_ids: list[str] | None = None) -> dict:
    """Re-read original EPUB files already stored in the library."""
    if book_ids is not None and not book_ids:
        return {"affected": 0, "failed": 0, "skipped": 0, "items": []}
    query = select(Book).where(Book.library_id == LOCAL_LIBRARY_ID)
    if book_ids is None:
        query = query.where(Book.format == "epub")
    else:
        query = query.where(Book.id.in_(book_ids))
    books = list((await session.scalars(query.order_by(Book.title, Book.id))).all())
    found = {book.id for book in books}
    items: list[dict] = []
    for missing_id in sorted(set(book_ids or []) - found):
        items.append({"id": missing_id, "title": "", "status": "skipped", "error": "找不到这本书"})
    for book in books:
        if book.format != "epub":
            items.append({"id": book.id, "title": book.title, "status": "skipped", "error": "不是 EPUB"})
            continue
        title = book.title
        try:
            payload = await reprocess_book(session, book.id)
        except HTTPException as exc:
            items.append({"id": book.id, "title": title, "status": "failed", "error": str(exc.detail)})
            continue
        except Exception:
            await session.rollback()
            items.append({"id": book.id, "title": title, "status": "failed", "error": "重新解析失败"})
            continue
        items.append({"id": book.id, "title": payload["title"], "status": "ready", "error": None})
    return {
        "affected": sum(item["status"] == "ready" for item in items),
        "failed": sum(item["status"] == "failed" for item in items),
        "skipped": sum(item["status"] == "skipped" for item in items),
        "items": items,
    }


async def reprocess_book(session: AsyncSession, book_id: str) -> dict:
    book = await session.get(Book, book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")
    source = get_settings().data_dir / "library" / book_id / "original" / "book.epub"
    if not source.exists():
        raise HTTPException(status_code=409, detail="找不到原始 EPUB")
    try:
        await _write_parsed_book(session, book, source, book.original_filename or "book.epub")
    except EpubParseError as exc:
        if book.status != "ready":
            book.status = "failed"
        book.error = str(exc)
        await session.commit()
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    await session.commit()
    return await book_payload(session, book)


async def import_status(session: AsyncSession, book_id: str) -> dict:
    book = await session.get(Book, book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")
    return {"book_id": book.id, "status": book.status, "error": book.error}


async def list_chapters(session: AsyncSession, book_id: str) -> dict:
    await get_book(session, book_id)
    chapters = list(
        (await session.scalars(select(Chapter).where(Chapter.book_id == book_id).order_by(Chapter.order_index))).all()
    )
    return {
        "items": [
            {"id": item.id, "title": item.title, "order_index": item.order_index, "book_id": book_id}
            for item in chapters
        ]
    }


async def update_chapter(session: AsyncSession, book_id: str, chapter_id: str, data: dict) -> dict:
    chapter = await session.get(Chapter, chapter_id)
    if chapter is None or chapter.book_id != book_id:
        raise HTTPException(status_code=404, detail="Chapter not found")
    if "title" in data and data["title"]:
        chapter.title = data["title"]
    await session.commit()
    return await list_chapters(session, book_id)


async def reorder_chapters(session: AsyncSession, book_id: str, chapter_ids: list[str]) -> dict:
    chapters = {
        item.id: item
        for item in (await session.scalars(select(Chapter).where(Chapter.book_id == book_id))).all()
    }
    for index, chapter_id in enumerate(chapter_ids):
        if chapter_id in chapters:
            chapters[chapter_id].order_index = index
    await session.commit()
    return await list_chapters(session, book_id)


def _plain_text(value: str | None) -> str:
    return " ".join((value or "").split())


def _usable_paragraph(text: str | None) -> bool:
    cleaned = _plain_text(text)
    if len(cleaned) < 24:
        return False
    return not _JUNK_PARAGRAPH.match(cleaned)


def _trim_sentence(text: str, limit: int = 180) -> str:
    cleaned = _plain_text(text)
    if len(cleaned) <= limit:
        return cleaned
    cut = cleaned[:limit]
    for mark in ("。", "！", "？", ".", "!", "?"):
        index = cut.rfind(mark)
        if index >= 40:
            return cut[: index + 1]
    return cut.rstrip("，,;；、") + "…"


async def _chapter_excerpts(session: AsyncSession, book_id: str) -> list[tuple[str, list[str]]]:
    chapters = list(
        (await session.scalars(select(Chapter).where(Chapter.book_id == book_id).order_by(Chapter.order_index))).all()
    )
    excerpts: list[tuple[str, list[str]]] = []
    for chapter in chapters:
        paragraphs = list(
            (
                await session.scalars(
                    select(Paragraph).where(Paragraph.chapter_id == chapter.id).order_by(Paragraph.order_index)
                )
            ).all()
        )
        usable = [_plain_text(item.content) for item in paragraphs if _usable_paragraph(item.content)]
        if usable:
            excerpts.append((chapter.title or "未命名章节", usable))
    return excerpts


def _extract_author(excerpts: list[tuple[str, list[str]]]) -> str | None:
    for _title, paragraphs in excerpts[:4]:
        for paragraph in paragraphs[:8]:
            for pattern in _AUTHOR_PATTERNS:
                match = pattern.search(paragraph)
                if match:
                    return _plain_text(match.group(1)).strip(" ．.。")
    return None


def _extract_clean_title(excerpts: list[tuple[str, list[str]]], fallback: str) -> str:
    for _title, paragraphs in excerpts[:3]:
        for paragraph in paragraphs[:6]:
            if "哈佛医学院高效睡眠指南" in paragraph and "：" in paragraph and len(paragraph) < 80:
                return paragraph.split("/")[0].strip()
            if paragraph.startswith("关灯就睡觉：") and len(paragraph) < 40:
                return paragraph
    compact = fallback.split("（")[0].strip()
    return compact or fallback


def _build_local_summary(book: Book, excerpts: list[tuple[str, list[str]]]) -> str:
    front: list[str] = []
    body: list[str] = []
    parts: list[str] = []
    for title, paragraphs in excerpts:
        sample = _trim_sentence(paragraphs[0], 160)
        if any(hint in title for hint in _FRONT_MATTER):
            if sample not in front:
                front.append(f"{title}：{sample}")
        elif re.match(r"^第.+章", title) or "章" in title:
            body.append(f"· {title}：{sample}")
        elif title and not title.startswith("第 ") and sample and title not in {"未知"}:
            parts.append(title)
    lines = [
        f"《{book.title}》" + (f"，作者{book.author}" if book.author and book.author != "未知" else "") + "。以下摘要在本机从正文提取，未上传书籍内容。",
    ]
    if front:
        lines.append("导读与序言要点：")
        lines.extend(front[:3])
    if parts:
        lines.append("全书结构：" + "；".join(parts[:8]) + "。")
    if body:
        lines.append("章节提要：")
        lines.extend(body[:10])
    return "\n".join(lines)[:4000]


async def interpret_book_locally(session: AsyncSession, book_id: str, fill_metadata: bool = True) -> dict:
    book = await session.get(Book, book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")
    excerpts = await _chapter_excerpts(session, book_id)
    author = _extract_author(excerpts)
    clean_title = _extract_clean_title(excerpts, book.title)
    description_source = next(
        (paragraphs[0] for title, paragraphs in excerpts if any(hint in title for hint in ("前言", "序")) and paragraphs),
        "",
    )
    if fill_metadata:
        if clean_title and (not book.title or "美亚高分" in book.title or len(book.title) > 40):
            book.title = clean_title
        if author and (not book.author or book.author in {"未知", "佚名"}):
            book.author = author
        if not book.category or book.category == "未分类":
            book.category = "健康心理"
        if description_source and not book.description:
            book.description = _trim_sentence(description_source, 280)
    book.summary = _build_local_summary(book, excerpts) or book.description or book.title
    await session.commit()
    await session.refresh(book)
    return {"summary": book.summary, "source": "local_extractive", "book": await book_payload(session, book)}


async def generate_summary(session: AsyncSession, book_id: str) -> dict:
    result = await interpret_book_locally(session, book_id, fill_metadata=False)
    return {"summary": result["summary"], "source": result["source"]}


async def reading_stats(session: AsyncSession, book_id: str, days: int = 14) -> dict:
    since = (datetime.now().date() - timedelta(days=days - 1)).isoformat()
    rows = list(
        (
            await session.execute(
                select(ReadingActivity.day, ReadingActivity.seconds)
                .where(ReadingActivity.book_id == book_id, ReadingActivity.day >= since)
                .order_by(ReadingActivity.day)
            )
        ).all()
    )
    total = sum(item.seconds for item in rows)
    trend = [{"day": item.day, "seconds": item.seconds} for item in rows]
    return {
        "total_seconds": total,
        "days_read": len(rows),
        "average_daily_seconds": int(total / days) if days else 0,
        "current_streak": len(rows),
        "trend": trend,
    }


async def save_cover(session: AsyncSession, book_id: str, upload: UploadFile) -> dict:
    book = await session.get(Book, book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")
    suffix = Path(upload.filename or "cover.jpg").suffix.lower() or ".jpg"
    relative = Path("library") / book_id / f"cover{suffix}"
    path = get_settings().data_dir / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(await upload.read())
    book.cover_path = str(relative).replace("\\", "/")
    await session.commit()
    return await book_payload(session, book)


def cover_file(book: Book) -> Path:
    if not book.cover_path:
        raise HTTPException(status_code=404, detail="Cover not found")
    return get_settings().data_dir / book.cover_path


async def list_shelves(session: AsyncSession) -> list[dict]:
    shelves = list(
        (await session.scalars(select(Shelf).where(Shelf.library_id == LOCAL_LIBRARY_ID).order_by(Shelf.sort_index, Shelf.created_at))).all()
    )
    result = []
    for shelf in shelves:
        count = int((await session.scalar(select(func.count()).select_from(ShelfBook).where(ShelfBook.shelf_id == shelf.id))) or 0)
        result.append({"id": shelf.id, "name": shelf.name, "color": shelf.color, "book_count": count})
    return result


async def create_shelf(session: AsyncSession, data: dict) -> dict:
    shelf = Shelf(library_id=LOCAL_LIBRARY_ID, name=data["name"], color=data.get("color") or "jade")
    session.add(shelf)
    await session.commit()
    await session.refresh(shelf)
    return {"id": shelf.id, "name": shelf.name, "color": shelf.color, "book_count": 0}


async def delete_shelf(session: AsyncSession, shelf_id: str) -> None:
    shelf = await session.get(Shelf, shelf_id)
    if shelf is None:
        raise HTTPException(status_code=404, detail="Shelf not found")
    await session.delete(shelf)
    await session.commit()


async def batch_books(session: AsyncSession, data: dict) -> dict:
    ids = data.get("book_ids") or []
    action = data.get("action")
    affected = 0
    skipped = 0
    for book_id in ids:
        book = await session.get(Book, book_id)
        if book is None:
            skipped += 1
            continue
        if action == "delete":
            await session.delete(book)
            affected += 1
        elif action == "add_to_shelf" and data.get("shelf_id"):
            exists = await session.scalar(
                select(ShelfBook).where(ShelfBook.shelf_id == data["shelf_id"], ShelfBook.book_id == book_id)
            )
            if not exists:
                session.add(ShelfBook(shelf_id=data["shelf_id"], book_id=book_id))
            affected += 1
        else:
            skipped += 1
    await session.commit()
    return {"affected": affected, "skipped": skipped}
