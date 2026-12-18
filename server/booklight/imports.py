import asyncio
import hashlib
import json
import re
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import unquote, urlencode, urlsplit
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, or_, select, update

from . import library
from .config import get_settings
from .database import LOCAL_LIBRARY_ID
from .epub import EpubParseError, ParsedChapter, parse_epub
from .epub_content import replace_epub_content
from .models import Book, BookFile, ContentInfo, ImportDraft, new_id
from .web_content import download_public, public_url

_downloads = asyncio.Semaphore(2)


class PreviewRequest(BaseModel):
    mode: Literal["url", "text"]
    url: str = Field(default="", max_length=4000)
    title: str = Field(default="", max_length=500)
    author: str = Field(default="", max_length=300)
    text: str = Field(default="", max_length=500_000)


class CommitRequest(BaseModel):
    draft_id: str = Field(pattern=r"^[a-f0-9-]{36}$")
    title: str = Field(min_length=1, max_length=500)
    author: str = Field(default="", max_length=300)


def plain_blocks(text: str) -> list[tuple[str, str]]:
    return [("paragraph", line.strip()) for line in re.split(r"\n+", text.replace("\r", "")) if line.strip()]


def extract_article(raw: bytes, url: str) -> dict:
    try:
        from trafilatura import extract
    except ImportError:
        from .article_extract import extract_semantic
        try:
            data = extract_semantic(raw)
        except (ValueError, RecursionError):
            raise HTTPException(422, "网页结构过于复杂，请改用粘贴正文") from None
    else:
        extracted = extract(raw, url=url, output_format="json", with_metadata=True, include_comments=False)
        data = json.loads(extracted) if extracted else {}
    text = data.get("text") or ""
    if len(text.strip()) < 40:
        raise HTTPException(422, "未提取到足够的正文，页面可能需要登录或动态加载，请改用粘贴正文")
    if len(text) > 500_000:
        raise HTTPException(413, "文章超过 50 万字，请分篇导入")
    return {"title": (data.get("title") or "未命名文章")[:500],
            "author": (data.get("author") or "")[:300], "text": text}


async def find_duplicate(session, source_url, digest):
    conditions = [Book.file_hash == digest, ContentInfo.content_hash == digest]
    if source_url:
        conditions.append(ContentInfo.source_url == source_url)
    book = await session.scalar(select(Book).outerjoin(ContentInfo).where(
        Book.library_id == LOCAL_LIBRARY_ID, Book.status == "ready", or_(*conditions)
    ).limit(1))
    return {"id": book.id, "title": book.title, "status": book.status, "duplicate": True} if book else None


async def preview_import(session, data: PreviewRequest):
    cutoff = datetime.now(UTC) - timedelta(days=1)
    expired = list((await session.scalars(select(ImportDraft.id).where(ImportDraft.created_at < cutoff))).all())
    root = get_settings().data_dir / "import-drafts"
    for draft_id in expired:
        (root / f"{draft_id}.epub").unlink(missing_ok=True)
    await session.execute(delete(ImportDraft).where(ImportDraft.created_at < cutoff))
    await session.commit()
    draft_id = new_id()
    payload = {"kind": "article", "source_url": public_url(data.url) if data.url.strip() else None}
    raw = None
    if data.mode == "url":
        if not payload["source_url"]:
            raise HTTPException(422, "请填写链接")
        async with _downloads:
            parts = urlsplit(payload["source_url"])
            if parts.hostname == "zh.wikisource.org" and parts.path.startswith("/wiki/"):
                from .sources import fetch_json
                wiki = await fetch_json("https://zh.wikisource.org/w/api.php?" + urlencode({
                    "action": "parse", "page": unquote(parts.path[6:]), "prop": "text", "format": "json", "redirects": 1,
                }))
                if "parse" not in wiki:
                    raise HTTPException(422, "无法读取这篇维基文库页面")
                title = wiki["parse"].get("title", "维基文库")
                from html import escape
                html = wiki["parse"].get("text", {}).get("*", "")
                raw = f'<html><head><meta charset="utf-8"><title>{escape(title)}</title></head><body><article>{html}</article></body></html>'.encode()
                final_url, content_type = payload["source_url"], "text/html"
            else:
                raw, final_url, content_type = await asyncio.to_thread(download_public, data.url, get_settings().max_upload_size)
            payload["source_url"] = final_url
            if raw.startswith(b"PK"):
                root.mkdir(parents=True, exist_ok=True)
                path = root / f"{draft_id}.epub"
                path.write_bytes(raw)
                try:
                    parsed = await asyncio.to_thread(parse_epub, path)
                    payload.update(kind="book", title=parsed.title, author=parsed.author or "",
                                   text="\n\n".join(text for chapter in parsed.chapters for _, text in chapter.paragraphs)[:12000],
                                   chapter_count=len(parsed.chapters), file_hash=hashlib.sha256(raw).hexdigest())
                except EpubParseError as exc:
                    path.unlink(missing_ok=True)
                    raise HTTPException(422, str(exc)) from exc
            else:
                if "html" not in content_type and not raw.lstrip().startswith(b"<"):
                    raise HTTPException(415, "暂时只支持 EPUB 下载链接和文章网页")
                payload.update(await asyncio.to_thread(extract_article, raw, final_url))
    else:
        if not data.title.strip() or not data.text.strip():
            raise HTTPException(422, "请填写标题和正文")
        payload.update(title=data.title.strip(), author=data.author.strip(), text=data.text.strip())
    digest = payload.get("file_hash") or hashlib.sha256("\n".join(t for _, t in plain_blocks(payload["text"])).encode()).hexdigest()
    payload["file_hash"] = digest
    duplicate = await find_duplicate(session, payload["source_url"], digest)
    if duplicate:
        (root / f"{draft_id}.epub").unlink(missing_ok=True)
        return {"duplicate": duplicate}
    session.add(ImportDraft(id=draft_id, payload=payload))
    await session.commit()
    return {"draft_id": draft_id, "kind": payload["kind"], "title": payload["title"],
            "author": payload["author"], "source_url": payload["source_url"],
            "excerpt": payload["text"][:12000], "chapter_count": payload.get("chapter_count", 1),
            "preview_truncated": len(payload["text"]) > 12000 or payload["kind"] == "book"}


async def commit_import(session, data: CommitRequest):
    if not data.title.strip():
        raise HTTPException(422, "标题不能为空")
    # Acquire the SQLite writer lock before checking duplicates / consuming a draft.
    await session.execute(update(ImportDraft).where(ImportDraft.id == data.draft_id).values(updated_at=datetime.now(UTC)))
    draft = await session.get(ImportDraft, data.draft_id)
    if draft is None or draft.created_at.replace(tzinfo=UTC) < datetime.now(UTC) - timedelta(days=1):
        raise HTTPException(410, "导入预览已过期，请重新预览")
    if draft.book_id:
        book = await session.get(Book, draft.book_id)
        await session.commit()
        return {"id": book.id, "title": book.title, "status": book.status, "duplicate": True}
    payload = draft.payload
    duplicate = await find_duplicate(session, payload["source_url"], payload["file_hash"])
    if duplicate:
        draft.book_id = duplicate["id"]
        await session.commit()
        return duplicate
    book_id = new_id()
    book = Book(id=book_id, library_id=LOCAL_LIBRARY_ID, title=data.title.strip(), author=data.author.strip() or None,
                status="processing", format="epub" if payload["kind"] == "book" else "article", file_hash=payload["file_hash"])
    session.add(book)
    await session.flush()
    target_root = get_settings().data_dir / "library" / book_id
    try:
        if payload["kind"] == "book":
            source = get_settings().data_dir / "import-drafts" / f"{draft.id}.epub"
            if not source.exists():
                raise HTTPException(410, "临时文件已过期，请重新预览")
            target = target_root / "original" / "book.epub"
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            book.file_size = target.stat().st_size
            session.add(BookFile(book_id=book_id, kind="original", relative_path=f"library/{book_id}/original/book.epub"))
            await library._write_parsed_book(session, book, target, data.title.strip() + ".epub")
            book.title, book.author = data.title.strip(), data.author.strip() or None
        else:
            blocks = plain_blocks(payload["text"])
            await replace_epub_content(session, book_id, [ParsedChapter(data.title.strip(), "article", blocks)])
            book.total_chapters, book.total_paragraphs = 1, len(blocks)
            book.character_count = sum(len(text) for _, text in blocks)
            book.file_size = len(payload["text"].encode())
            book.description = payload["text"][:200]
            book.processed_at = datetime.now(UTC)
            book.status = "ready"
        session.add(ContentInfo(book_id=book_id, kind=payload["kind"], source_url=payload["source_url"],
                                content_hash=payload["file_hash"], reading_status="unread"))
        draft.book_id = book_id
        await session.commit()
    except Exception:
        await session.rollback()
        if target_root.exists():
            shutil.rmtree(target_root)
        raise
    return {"id": book_id, "title": book.title, "status": book.status, "duplicate": False}
