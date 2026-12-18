from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession

from . import achievements, ai, library, notes, reader
from . import imports
from .database import get_session
from .models import Book
from .schemas_ai import AIConversationResponse, AIStatusResponse, AskBookRequest, AskBookResponse
from .schemas_extra import AchievementActionResponse, NoteExportRequest
from .schemas_notes import (
    ChapterNoteResponse,
    ChapterNoteUpsert,
    HighlightCreate,
    HighlightResponse,
    HighlightUpdate,
    NoteCreate,
    NoteListResponse,
    NoteResponse,
    NoteUpdate,
)

Session = Annotated[AsyncSession, Depends(get_session)]

books_router = APIRouter()
shelves_router = APIRouter()
reading_router = APIRouter()
notes_router = APIRouter()
ai_router = APIRouter()
achievements_router = APIRouter()


@books_router.get("")
async def list_books(
    session: Session,
    query: str | None = None,
    category: str | None = None,
    status: str | None = None,
    shelf_id: str | None = None,
    sort: str = "recent",
    order: str = "desc",
    kind: str | None = None,
    reading_status: str | None = None,
    favorite: bool = False,
):
    return await library.list_books(session, {"query": query, "category": category, "status": status, "shelf_id": shelf_id, "sort": sort, "order": order, "kind": kind, "reading_status": reading_status, "favorite": favorite})


@books_router.post("/imports/preview")
async def preview_import(data: imports.PreviewRequest, session: Session):
    return await imports.preview_import(session, data)


@books_router.post("/imports/commit")
async def commit_import(data: imports.CommitRequest, session: Session):
    return await imports.commit_import(session, data)


@books_router.post("/upload")
async def upload_book(session: Session, file: UploadFile = File(...)):
    return await library.upload_epub(session, file)


@books_router.get("/recent")
async def recent_books(session: Session):
    result = await library.list_books(session, {"status": "ready", "recently_read": True}, limit=3)
    return {"items": result["items"]}


@books_router.get("/reading-revision")
async def reading_revision(session: Session):
    return {"revision": await library.reading_revision(session)}


@books_router.get("/{book_id}")
async def get_book(book_id: str, session: Session):
    return await library.get_book(session, book_id)


@books_router.patch("/{book_id}")
async def patch_book(book_id: str, data: dict, session: Session):
    return await library.update_book(session, book_id, data)


@books_router.delete("/{book_id}", status_code=204)
async def remove_book(book_id: str, session: Session):
    await library.delete_book(session, book_id)
    return Response(status_code=204)


@books_router.post("/reprocess")
async def reprocess_many(data: dict, session: Session):
    book_ids = data.get("book_ids")
    if book_ids is not None and not isinstance(book_ids, list):
        raise HTTPException(status_code=422, detail="book_ids 必须是书籍编号列表")
    return await library.reprocess_books(session, book_ids)


@books_router.post("/{book_id}/reprocess")
async def reprocess(book_id: str, session: Session):
    return await library.reprocess_book(session, book_id)


@books_router.get("/{book_id}/import-status")
async def import_status(book_id: str, session: Session):
    return await library.import_status(session, book_id)


@books_router.get("/{book_id}/chapters")
async def chapters(book_id: str, session: Session):
    return await library.list_chapters(session, book_id)


@books_router.put("/{book_id}/chapters/reorder")
async def reorder(book_id: str, data: dict, session: Session):
    return await library.reorder_chapters(session, book_id, data.get("chapter_ids") or [])


@books_router.patch("/{book_id}/chapters/{chapter_id}")
async def patch_chapter(book_id: str, chapter_id: str, data: dict, session: Session):
    return await library.update_chapter(session, book_id, chapter_id, data)


@books_router.get("/{book_id}/chapters/{chapter_id}/structure")
async def chapter_structure(book_id: str, chapter_id: str, session: Session):
    content = await reader.chapter_content(session, book_id, chapter_id)
    return {"paragraphs": content["paragraphs"]}


@books_router.post("/{book_id}/summary/generate")
async def summary(book_id: str, session: Session):
    return await library.generate_summary(session, book_id)


@books_router.get("/{book_id}/reading-stats")
async def stats(book_id: str, session: Session, days: int = 14):
    return await library.reading_stats(session, book_id, days)


@books_router.get("/{book_id}/cover")
async def cover(book_id: str, session: Session):
    book = await session.get(Book, book_id)
    if book is None:
        return Response(status_code=404)
    path = library.cover_file(book)
    return FileResponse(path)


@books_router.put("/{book_id}/cover")
async def put_cover(book_id: str, session: Session, file: UploadFile = File(...)):
    return await library.save_cover(session, book_id, file)


@books_router.post("/batch")
async def batch(data: dict, session: Session):
    return await library.batch_books(session, data)


@shelves_router.get("")
async def list_shelves(session: Session):
    return await library.list_shelves(session)


@shelves_router.post("")
async def add_shelf(data: dict, session: Session):
    return await library.create_shelf(session, data)


@shelves_router.delete("/{shelf_id}", status_code=204)
async def remove_shelf(shelf_id: str, session: Session):
    await library.delete_shelf(session, shelf_id)
    return Response(status_code=204)


@reading_router.get("/{book_id}")
async def reading_manifest(book_id: str, session: Session):
    return await reader.manifest(session, book_id)


@reading_router.get("/{book_id}/chapters/{chapter_id}")
async def reading_chapter(book_id: str, chapter_id: str, session: Session):
    return await reader.chapter_content(session, book_id, chapter_id)


@reading_router.get("/{book_id}/search")
async def reading_search(book_id: str, session: Session, query: str = ""):
    return await reader.search(session, book_id, query)


@reading_router.get("/{book_id}/state")
async def get_reading_state(book_id: str, session: Session):
    return await reader.current_state(session, book_id)


@reading_router.put("/{book_id}/state")
async def reading_state(book_id: str, data: dict, session: Session):
    return await reader.save_state(session, book_id, data)


@notes_router.post("/highlights", response_model=HighlightResponse, status_code=201)
async def create_highlight(data: HighlightCreate, session: Session):
    return await notes.create_highlight(session, data)


@notes_router.patch("/highlights/{highlight_id}", response_model=HighlightResponse)
async def update_highlight(highlight_id: str, data: HighlightUpdate, session: Session):
    return await notes.update_highlight(session, highlight_id, data)


@notes_router.delete("/highlights/{highlight_id}", status_code=204)
async def delete_highlight(highlight_id: str, session: Session):
    await notes.delete_highlight(session, highlight_id)
    return Response(status_code=204)


@notes_router.get("/books/{book_id}/chapters/{chapter_id}", response_model=ChapterNoteResponse)
async def get_chapter_note(book_id: str, chapter_id: str, session: Session):
    return await notes.get_chapter_note(session, book_id, chapter_id)


@notes_router.put("/books/{book_id}/chapters/{chapter_id}", response_model=ChapterNoteResponse)
async def put_chapter_note(book_id: str, chapter_id: str, data: ChapterNoteUpsert, session: Session):
    return await notes.upsert_chapter_note(session, book_id, chapter_id, data)


@notes_router.get("/books/{book_id}", response_model=NoteListResponse)
async def list_notes(book_id: str, session: Session, query: str | None = Query(default=None), chapter_id: str | None = None):
    return await notes.list_notes(session, book_id, query=query, chapter_id=chapter_id)


@notes_router.post("", response_model=NoteResponse, status_code=201)
async def create_note(data: NoteCreate, session: Session):
    return await notes.create_note(session, data)


@notes_router.post("/books/{book_id}/exports")
async def export_notes(book_id: str, data: NoteExportRequest, session: Session):
    filename, content = await notes.export_notes(session, book_id, data.export_id)
    return Response(
        content=content.encode("utf-8"),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )


@notes_router.post("/{note_id}/return-events", response_model=AchievementActionResponse)
async def note_return(note_id: str, session: Session):
    recorded, unlocked = await notes.record_note_return(session, note_id)
    return AchievementActionResponse(recorded=recorded, newly_unlocked=unlocked)


@notes_router.patch("/{note_id}", response_model=NoteResponse)
async def update_note(note_id: str, data: NoteUpdate, session: Session):
    return await notes.update_note(session, note_id, data)


@notes_router.delete("/{note_id}", status_code=204)
async def delete_note(note_id: str, session: Session):
    await notes.delete_note(session, note_id)
    return Response(status_code=204)


@ai_router.get("/status", response_model=AIStatusResponse)
async def ai_status():
    return AIStatusResponse.model_validate(await ai.provider_status())


@ai_router.get("/books/{book_id}/conversation", response_model=AIConversationResponse)
async def ai_conversation(
    book_id: str,
    session: Session,
    session_id: str | None = Query(default=None),
    chapter_id: str | None = Query(default=None),
):
    return await ai.conversation(session, book_id, session_id, chapter_id)


@ai_router.post("/books/{book_id}/ask", response_model=AskBookResponse)
async def ai_ask(book_id: str, data: AskBookRequest, session: Session):
    return await ai.ask_book(session, book_id, data)


@ai_router.delete("/books/{book_id}/conversation", status_code=204)
async def ai_clear(book_id: str, session: Session, chapter_id: str | None = Query(default=None)):
    await ai.clear_conversation(session, book_id, chapter_id)
    return Response(status_code=204)


@achievements_router.get("")
async def list_achievements(session: Session):
    return await achievements.summary(session)


@achievements_router.post("/recalculate")
async def recalculate(session: Session):
    return await achievements.recalculate(session)


@achievements_router.patch("/{key}/seen")
async def seen(key: str, session: Session):
    return await achievements.mark_seen(session, key)
