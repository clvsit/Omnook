"""Register Novel Studio routes on the Omnook FastAPI app."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from urllib.parse import quote

from fastapi import FastAPI, HTTPException
from fastapi.responses import Response

from services.xai_client import XAIError, status as xai_status

from .config import NOVEL_DIR
from .database import close_database, get_session_factory, initialize_database, recover_orphans
from .export import collect_export, render_book, render_zip
from .generate import (
    accept_chapter,
    active_chapter_job_id,
    cancel_chapter,
    generate_bible,
    generate_chapter_sse,
    generate_outline,
    require_generate_ready,
    start_summary,
    stop_all_jobs,
)
from .repository import NovelError, NovelRepository, chapter_brief, character_payload, job_payload, project_brief
from .schemas import (
    BibleUpdate,
    ChapterUpdate,
    CharacterCreate,
    CharacterUpdate,
    GenerateRequest,
    OutlinePut,
    ProjectCreate,
    ProjectUpdate,
)

logger = logging.getLogger(__name__)

router = None


async def _call(handler: Callable[[NovelRepository], Awaitable[Any]]) -> Any:
    factory = get_session_factory()
    async with factory() as session:
        repo = NovelRepository(session)
        try:
            result = await handler(repo)
            await session.commit()
            return result
        except NovelError as exc:
            await session.rollback()
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
        except XAIError as exc:
            await session.rollback()
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
        except HTTPException:
            await session.rollback()
            raise
        except Exception:
            await session.rollback()
            raise


def _http_from(exc: NovelError | XAIError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.message)


async def _project_payload(repo: NovelRepository, project) -> dict:
    first_id = await repo.first_chapter_id(project.id)
    return {"success": True, "project": project_brief(project, first_chapter_id=first_id)}


def _build_router():
    from fastapi import APIRouter

    api = APIRouter(prefix="/api/novels", tags=["小说"])

    @api.get("/status")
    def novels_status():
        return {"success": True, **xai_status()}

    @api.get("/projects")
    async def list_projects():
        async def run(repo: NovelRepository):
            rows = await repo.list_projects()
            projects = []
            for row in rows:
                first_id = await repo.first_chapter_id(row.id)
                projects.append(project_brief(row, first_chapter_id=first_id))
            return {"success": True, "projects": projects}

        return await _call(run)

    @api.post("/projects")
    async def create_project(body: ProjectCreate):
        async def run(repo: NovelRepository):
            project = await repo.create_project(body.model_dump())
            return await _project_payload(repo, project)

        return await _call(run)

    @api.get("/projects/{project_id}")
    async def get_project(project_id: str):
        async def run(repo: NovelRepository):
            project = await repo.require_project(project_id)
            return await _project_payload(repo, project)

        return await _call(run)

    @api.patch("/projects/{project_id}")
    async def patch_project(project_id: str, body: ProjectUpdate):
        async def run(repo: NovelRepository):
            project = await repo.update_project(project_id, body.model_dump(exclude_unset=True))
            return await _project_payload(repo, project)

        return await _call(run)

    @api.delete("/projects/{project_id}")
    async def delete_project(project_id: str):
        async def run(repo: NovelRepository):
            await repo.delete_project(project_id)
            return {"success": True}

        return await _call(run)

    @api.get("/projects/{project_id}/bible")
    async def get_bible(project_id: str):
        async def run(repo: NovelRepository):
            bible = await repo.get_bible(project_id)
            return {"success": True, **bible}

        return await _call(run)

    @api.put("/projects/{project_id}/bible")
    async def put_bible(project_id: str, body: BibleUpdate):
        async def run(repo: NovelRepository):
            bible = await repo.put_bible(project_id, body.model_dump(exclude_unset=True))
            return {"success": True, **bible}

        return await _call(run)

    @api.post("/projects/{project_id}/generate/bible")
    async def post_generate_bible(project_id: str):
        try:
            require_generate_ready()
            return await generate_bible(project_id)
        except NovelError as exc:
            raise _http_from(exc) from exc
        except XAIError as exc:
            raise _http_from(exc) from exc

    @api.post("/projects/{project_id}/characters")
    async def create_character(project_id: str, body: CharacterCreate):
        async def run(repo: NovelRepository):
            row = await repo.create_character(project_id, body.model_dump())
            return {"success": True, "character": character_payload(row)}

        return await _call(run)

    @api.patch("/projects/{project_id}/characters/{character_id}")
    async def patch_character(project_id: str, character_id: str, body: CharacterUpdate):
        async def run(repo: NovelRepository):
            row = await repo.update_character(project_id, character_id, body.model_dump(exclude_unset=True))
            return {"success": True, "character": character_payload(row)}

        return await _call(run)

    @api.delete("/projects/{project_id}/characters/{character_id}")
    async def delete_character(project_id: str, character_id: str):
        async def run(repo: NovelRepository):
            await repo.delete_character(project_id, character_id)
            return {"success": True}

        return await _call(run)

    @api.get("/projects/{project_id}/outline")
    async def get_outline(project_id: str):
        async def run(repo: NovelRepository):
            outline = await repo.get_outline(project_id)
            return {"success": True, **outline}

        return await _call(run)

    @api.put("/projects/{project_id}/outline")
    async def put_outline(project_id: str, body: OutlinePut):
        async def run(repo: NovelRepository):
            outline = await repo.put_outline(
                project_id,
                [item.model_dump() for item in body.beats],
                body.archive_chapter_ids,
            )
            return {"success": True, **outline}

        return await _call(run)

    @api.post("/projects/{project_id}/generate/outline")
    async def post_generate_outline(project_id: str):
        try:
            require_generate_ready()
            return await generate_outline(project_id)
        except NovelError as exc:
            raise _http_from(exc) from exc
        except XAIError as exc:
            raise _http_from(exc) from exc

    @api.get("/projects/{project_id}/chapters")
    async def list_chapters(project_id: str):
        async def run(repo: NovelRepository):
            rows = await repo.list_chapters(project_id)
            return {"success": True, "chapters": [chapter_brief(row) for row in rows]}

        return await _call(run)

    @api.get("/projects/{project_id}/chapters/{chapter_id}")
    async def get_chapter(project_id: str, chapter_id: str):
        async def run(repo: NovelRepository):
            chapter = await repo.get_chapter(project_id, chapter_id)
            chapter["activeJobId"] = active_chapter_job_id(chapter_id)
            return {"success": True, "chapter": chapter}

        return await _call(run)

    @api.put("/projects/{project_id}/chapters/{chapter_id}")
    async def put_chapter(project_id: str, chapter_id: str, body: ChapterUpdate):
        async def run(repo: NovelRepository):
            chapter = await repo.put_chapter(project_id, chapter_id, body.model_dump(exclude_unset=True))
            return {"success": True, "chapter": chapter}

        return await _call(run)

    @api.post("/projects/{project_id}/chapters/{chapter_id}/generate")
    async def post_generate_chapter(project_id: str, chapter_id: str, body: GenerateRequest):
        try:
            require_generate_ready()
            return await generate_chapter_sse(project_id, chapter_id, body)
        except NovelError as exc:
            raise _http_from(exc) from exc
        except XAIError as exc:
            raise _http_from(exc) from exc

    @api.post("/projects/{project_id}/chapters/{chapter_id}/cancel")
    async def post_cancel_chapter(project_id: str, chapter_id: str):
        try:
            return await cancel_chapter(project_id, chapter_id)
        except NovelError as exc:
            raise _http_from(exc) from exc
        except XAIError as exc:
            raise _http_from(exc) from exc

    @api.post("/projects/{project_id}/chapters/{chapter_id}/restore-previous")
    async def post_restore_previous(project_id: str, chapter_id: str):
        async def run(repo: NovelRepository):
            chapter = await repo.restore_previous(project_id, chapter_id)
            return {"success": True, "chapter": chapter}

        return await _call(run)

    @api.post("/projects/{project_id}/chapters/{chapter_id}/accept")
    async def post_accept_chapter(project_id: str, chapter_id: str):
        try:
            return await accept_chapter(project_id, chapter_id)
        except NovelError as exc:
            raise _http_from(exc) from exc
        except XAIError as exc:
            raise _http_from(exc) from exc

    @api.post("/projects/{project_id}/chapters/{chapter_id}/summarize")
    async def post_summarize_chapter(project_id: str, chapter_id: str):
        try:
            require_generate_ready()
            return await start_summary(project_id, chapter_id)
        except NovelError as exc:
            raise _http_from(exc) from exc
        except XAIError as exc:
            raise _http_from(exc) from exc

    @api.get("/projects/{project_id}/jobs")
    async def list_jobs(project_id: str, limit: int = 20):
        async def run(repo: NovelRepository):
            rows = await repo.list_jobs(project_id, limit)
            return {"success": True, "jobs": [job_payload(row) for row in rows]}

        return await _call(run)

    @api.delete("/projects/{project_id}/jobs")
    async def delete_jobs(project_id: str):
        async def run(repo: NovelRepository):
            deleted = await repo.delete_finished_jobs(project_id)
            return {"success": True, "deleted": deleted}

        return await _call(run)

    @api.get("/projects/{project_id}/export.md")
    async def export_markdown(project_id: str):
        async def run(repo: NovelRepository):
            data = await collect_export(repo, project_id)
            return data["project"].title, render_book(data)

        title, text = await _call(run)
        filename = quote(f"{title}.md")
        return Response(
            content=text.encode("utf-8"),
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
        )

    @api.get("/projects/{project_id}/export.zip")
    async def export_zip_file(project_id: str):
        async def run(repo: NovelRepository):
            data = await collect_export(repo, project_id)
            return data["project"].title, render_zip(data)

        title, blob = await _call(run)
        filename = quote(f"{title}.zip")
        return Response(
            content=blob,
            media_type="application/zip",
            headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
        )

    return api


async def start_novel() -> None:
    logger.info("Starting Novel Studio")
    NOVEL_DIR.mkdir(parents=True, exist_ok=True)
    await initialize_database()
    recovered = await recover_orphans()
    if recovered:
        logger.info("Recovered %s leftover novel generation rows", recovered)


async def stop_novel() -> None:
    await stop_all_jobs()
    recovered = await recover_orphans()
    if recovered:
        logger.info("Stopped with %s leftover novel generation rows cancelled", recovered)
    await close_database()
    logger.info("Stopping Novel Studio")


def register_novel_routes(app: FastAPI) -> None:
    global router
    router = _build_router()
    app.include_router(router)
