"""CRUD and file-backed chapter bodies for Novel Studio."""

from __future__ import annotations

import shutil
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import delete, select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from services.storage import atomic_write_text

from .config import NOVEL_DIR
from .models import Character, Chapter, GenerationJob, OutlineBeat, Project, new_id
from .text import count_chars

PROTECTED_CHAPTER_STATUSES = {"draft", "accepted", "generating"}


class NovelError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def project_dir(project_id: str) -> Path:
    return NOVEL_DIR / project_id


def chapter_file(project_id: str, body_path: str) -> Path:
    return project_dir(project_id) / body_path


def read_body(project_id: str, body_path: str) -> str:
    path = chapter_file(project_id, body_path)
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8")


def write_body(project_id: str, body_path: str, text: str) -> None:
    path = chapter_file(project_id, body_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(path, text)


def previous_rel(body_path: str) -> str:
    path = Path(body_path)
    return str(path.with_name(path.stem + ".prev.md"))


def copy_previous(project_id: str, body_path: str) -> None:
    src = chapter_file(project_id, body_path)
    dest = chapter_file(project_id, previous_rel(body_path))
    dest.parent.mkdir(parents=True, exist_ok=True)
    if src.is_file():
        shutil.copy2(src, dest)
    else:
        atomic_write_text(dest, "")


def project_brief(project: Project, *, first_chapter_id: str | None = None) -> dict:
    return {
        "id": project.id,
        "title": project.title,
        "genre": project.genre,
        "premise": project.premise,
        "language": project.language,
        "status": project.status,
        "targetChapters": project.target_chapters,
        "stylePromptId": project.style_prompt_id,
        "lastChapterId": project.last_chapter_id,
        "firstChapterId": first_chapter_id,
        "lastOpenedAt": iso(project.last_opened_at),
        "updatedAt": iso(project.updated_at),
        "createdAt": iso(project.created_at),
    }


def character_payload(row: Character) -> dict:
    return {
        "id": row.id,
        "projectId": row.project_id,
        "name": row.name,
        "role": row.role,
        "aliases": row.aliases,
        "appearance": row.appearance,
        "personality": row.personality,
        "goals": row.goals,
        "secrets": row.secrets,
        "notes": row.notes,
        "sortIndex": row.sort_index,
        "updatedAt": iso(row.updated_at),
    }


def beat_payload(row: OutlineBeat) -> dict:
    return {
        "id": row.id,
        "chapterId": row.chapter_id,
        "title": row.title,
        "summary": row.summary,
        "pov": row.pov,
        "orderIndex": row.order_index,
    }


def chapter_brief(row: Chapter) -> dict:
    return {
        "id": row.id,
        "title": row.title,
        "status": row.status,
        "charCount": row.char_count,
        "orderIndex": row.order_index,
        "summary": row.summary,
        "notes": row.notes,
        "model": row.model,
        "bodyPath": row.body_path,
        "updatedAt": iso(row.updated_at),
    }


class NovelRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def require_project(self, project_id: str) -> Project:
        project = await self.session.get(Project, project_id)
        if project is None:
            raise NovelError("没有找到这部小说。", 404)
        return project

    async def require_character(self, project_id: str, character_id: str) -> Character:
        row = await self.session.get(Character, character_id)
        if row is None or row.project_id != project_id:
            raise NovelError("没有找到这个人物。", 404)
        return row

    async def require_chapter(self, project_id: str, chapter_id: str) -> Chapter:
        row = await self.session.get(Chapter, chapter_id)
        if row is None or row.project_id != project_id:
            raise NovelError("没有找到这一章。", 404)
        return row

    async def first_chapter_id(self, project_id: str) -> str | None:
        row = await self.session.scalar(
            select(Chapter.id).where(Chapter.project_id == project_id).order_by(Chapter.order_index, Chapter.created_at)
        )
        return row

    async def list_projects(self) -> list[Project]:
        result = await self.session.scalars(select(Project).order_by(Project.updated_at.desc()))
        return list(result.all())

    async def create_project(self, data: dict) -> Project:
        project = Project(
            id=new_id(),
            title=data["title"].strip(),
            genre=(data.get("genre") or None),
            premise=data.get("premise") or None,
            language=data.get("language") or "zh-CN",
            target_chapters=int(data.get("target_chapters") or 12),
            style_prompt_id=data.get("style_prompt_id"),
        )
        self.session.add(project)
        await self.session.flush()
        await self.session.refresh(project)
        project_dir(project.id).mkdir(parents=True, exist_ok=True)
        (project_dir(project.id) / "chapters").mkdir(parents=True, exist_ok=True)
        return project

    async def update_project(self, project_id: str, changes: dict) -> Project:
        project = await self.require_project(project_id)
        for key, value in changes.items():
            if key in {"last_chapter_id", "last_opened_at"}:
                continue
            setattr(project, key, value)
        await self.session.flush()
        await self.session.refresh(project)
        return project

    async def delete_project(self, project_id: str) -> None:
        project = await self.require_project(project_id)
        folder = project_dir(project_id)
        await self.session.execute(delete(OutlineBeat).where(OutlineBeat.project_id == project_id))
        await self.session.execute(delete(GenerationJob).where(GenerationJob.project_id == project_id))
        await self.session.execute(delete(Character).where(Character.project_id == project_id))
        await self.session.execute(delete(Chapter).where(Chapter.project_id == project_id))
        await self.session.delete(project)
        await self.session.flush()
        if folder.exists():
            shutil.rmtree(folder, ignore_errors=True)

    async def touch_project_chapter(self, project_id: str, chapter_id: str) -> None:
        project = await self.require_project(project_id)
        await self.require_chapter(project_id, chapter_id)
        project.last_chapter_id = chapter_id
        project.last_opened_at = datetime.now(UTC)

    async def get_bible(self, project_id: str) -> dict:
        project = await self.require_project(project_id)
        characters = list(
            (
                await self.session.scalars(
                    select(Character).where(Character.project_id == project_id).order_by(Character.sort_index, Character.created_at)
                )
            ).all()
        )
        return {
            "styleNotes": project.style_notes or "",
            "worldNotes": project.world_notes or "",
            "stylePromptId": project.style_prompt_id,
            "characters": [character_payload(row) for row in characters],
        }

    async def put_bible(self, project_id: str, data: dict) -> dict:
        project = await self.require_project(project_id)
        if "style_notes" in data:
            project.style_notes = data["style_notes"]
        if "world_notes" in data:
            project.world_notes = data["world_notes"]
        if "style_prompt_id" in data:
            project.style_prompt_id = data["style_prompt_id"]
        await self.session.flush()
        return await self.get_bible(project_id)

    async def create_character(self, project_id: str, data: dict) -> Character:
        await self.require_project(project_id)
        sort_index = data.get("sort_index")
        if sort_index is None:
            current = await self.session.scalar(
                select(Character.sort_index).where(Character.project_id == project_id).order_by(Character.sort_index.desc())
            )
            sort_index = int(current or 0) + 1
        row = Character(
            id=new_id(),
            project_id=project_id,
            name=data["name"].strip(),
            role=data.get("role"),
            aliases=data.get("aliases"),
            appearance=data.get("appearance"),
            personality=data.get("personality"),
            goals=data.get("goals"),
            secrets=data.get("secrets"),
            notes=data.get("notes"),
            sort_index=sort_index,
        )
        self.session.add(row)
        await self.session.flush()
        await self.session.refresh(row)
        return row

    async def update_character(self, project_id: str, character_id: str, changes: dict) -> Character:
        row = await self.require_character(project_id, character_id)
        for key, value in changes.items():
            setattr(row, key, value)
        await self.session.flush()
        await self.session.refresh(row)
        return row

    async def delete_character(self, project_id: str, character_id: str) -> None:
        row = await self.require_character(project_id, character_id)
        await self.session.delete(row)
        await self.session.flush()

    async def list_chapters(self, project_id: str) -> list[Chapter]:
        await self.require_project(project_id)
        result = await self.session.scalars(
            select(Chapter).where(Chapter.project_id == project_id).order_by(Chapter.order_index, Chapter.created_at)
        )
        return list(result.all())

    async def get_outline(self, project_id: str) -> dict:
        await self.require_project(project_id)
        beats = list(
            (
                await self.session.scalars(
                    select(OutlineBeat).where(OutlineBeat.project_id == project_id).order_by(OutlineBeat.order_index)
                )
            ).all()
        )
        return {"beats": [beat_payload(row) for row in beats]}

    async def _next_body_path(self, project_id: str) -> str:
        paths = list(
            (await self.session.scalars(select(Chapter.body_path).where(Chapter.project_id == project_id))).all()
        )
        used = set()
        for path in paths:
            stem = Path(path).stem
            if stem.isdigit():
                used.add(int(stem))
        index = 1
        while index in used:
            index += 1
        return f"chapters/{index:03d}.md"

    async def _create_empty_chapter(self, project_id: str, title: str, order_index: int) -> Chapter:
        body_path = await self._next_body_path(project_id)
        chapter = Chapter(
            id=new_id(),
            project_id=project_id,
            order_index=order_index,
            title=title,
            status="empty",
            char_count=0,
            body_path=body_path,
        )
        self.session.add(chapter)
        await self.session.flush()
        write_body(project_id, body_path, "")
        return chapter

    def _chapter_protected(self, chapter: Chapter) -> bool:
        if chapter.status == "generating":
            return True
        if chapter.char_count > 0:
            return True
        if chapter.status in PROTECTED_CHAPTER_STATUSES:
            return True
        return False

    async def put_outline(self, project_id: str, beats: list[dict], archive_chapter_ids: list[str]) -> dict:
        await self.require_project(project_id)
        archive = set(archive_chapter_ids or [])
        existing_beats = list(
            (await self.session.scalars(select(OutlineBeat).where(OutlineBeat.project_id == project_id))).all()
        )
        beats_by_id = {row.id: row for row in existing_beats}
        chapters = {
            row.id: row
            for row in (
                await self.session.scalars(select(Chapter).where(Chapter.project_id == project_id))
            ).all()
        }
        kept_ids: set[str] = set()

        for index, item in enumerate(beats):
            title = (item.get("title") or "").strip()
            if not title:
                raise NovelError("大纲节拍需要标题。", 400)
            summary = item.get("summary") or ""
            pov = item.get("pov")
            beat_id = item.get("id")
            chapter_id = item.get("chapter_id")
            beat = beats_by_id.get(beat_id) if beat_id else None
            chapter = chapters.get(chapter_id) if chapter_id else None
            if beat and beat.chapter_id and not chapter:
                chapter = chapters.get(beat.chapter_id)

            if chapter is None:
                chapter = await self._create_empty_chapter(project_id, title, index)
                chapters[chapter.id] = chapter
            else:
                if chapter.status == "generating":
                    raise NovelError("这一章正在生成，先停止后再改大纲。", 409)
                chapter.title = title
                chapter.order_index = index

            if beat is None:
                beat = OutlineBeat(
                    id=beat_id or new_id(),
                    project_id=project_id,
                    chapter_id=chapter.id,
                    order_index=index,
                    title=title,
                    summary=summary,
                    pov=pov,
                )
                if beat.id in beats_by_id:
                    raise NovelError("大纲节拍 id 冲突。", 400)
                self.session.add(beat)
                beats_by_id[beat.id] = beat
            else:
                beat.chapter_id = chapter.id
                beat.order_index = index
                beat.title = title
                beat.summary = summary
                beat.pov = pov
            kept_ids.add(beat.id)
            await self.session.flush()

        for beat in existing_beats:
            if beat.id in kept_ids:
                continue
            chapter = chapters.get(beat.chapter_id) if beat.chapter_id else None
            if chapter is not None and self._chapter_protected(chapter):
                if chapter.id not in archive:
                    raise NovelError("这一章已有正文，删除节拍前请先归档。", 409)
                await self.session.delete(beat)
                continue
            await self.session.delete(beat)
            if chapter is not None:
                path = chapter_file(project_id, chapter.body_path)
                await self.session.delete(chapter)
                if path.exists():
                    path.unlink(missing_ok=True)

        await self.session.flush()
        return await self.get_outline(project_id)

    async def get_chapter(self, project_id: str, chapter_id: str, *, touch: bool = True) -> dict:
        chapter = await self.require_chapter(project_id, chapter_id)
        if touch:
            await self.touch_project_chapter(project_id, chapter_id)
        body = read_body(project_id, chapter.body_path)
        payload = chapter_brief(chapter)
        payload["body"] = body
        payload["activeJobId"] = None
        payload["projectId"] = project_id
        payload["hasPrevious"] = chapter_file(project_id, previous_rel(chapter.body_path)).is_file()
        return payload

    async def put_chapter(self, project_id: str, chapter_id: str, changes: dict) -> dict:
        chapter = await self.require_chapter(project_id, chapter_id)
        if chapter.status == "generating":
            raise NovelError("这一章正在生成，不能同时手改。", 409)
        if "title" in changes and changes["title"] is not None:
            chapter.title = changes["title"].strip()
        if "notes" in changes:
            chapter.notes = changes["notes"]
        if "body" in changes and changes["body"] is not None:
            body = changes["body"]
            write_body(project_id, chapter.body_path, body)
            chapter.char_count = count_chars(body)
            if chapter.char_count == 0 and chapter.status != "accepted":
                chapter.status = "empty"
            elif chapter.status in {"empty", "failed"}:
                chapter.status = "draft"
        await self.touch_project_chapter(project_id, chapter_id)
        await self.session.flush()
        await self.session.refresh(chapter)
        return await self.get_chapter(project_id, chapter_id, touch=False)

    async def create_job(
        self,
        project_id: str,
        *,
        kind: str,
        request_json: dict,
        model: str | None = None,
        chapter_id: str | None = None,
    ) -> GenerationJob:
        await self.require_project(project_id)
        now = datetime.now(UTC)
        job = GenerationJob(
            id=new_id(),
            project_id=project_id,
            chapter_id=chapter_id,
            kind=kind,
            status="running",
            model=model,
            request_json=request_json,
            started_at=now,
        )
        self.session.add(job)
        await self.session.flush()
        await self.session.refresh(job)
        return job

    async def finish_job(
        self,
        job_id: str,
        *,
        status: str,
        error: str | None = None,
        usage: dict | None = None,
        finish_reason: str | None = None,
        model: str | None = None,
    ) -> GenerationJob | None:
        job = await self.session.get(GenerationJob, job_id)
        if job is None:
            return None
        job.status = status
        job.error = error
        job.finished_at = datetime.now(UTC)
        job.finish_reason = finish_reason
        if model:
            job.model = model
        if usage:
            job.prompt_tokens = usage.get("prompt_tokens")
            job.completion_tokens = usage.get("completion_tokens")
            job.reasoning_tokens = usage.get("reasoning_tokens")
        await self.session.flush()
        await self.session.refresh(job)
        return job

    async def list_jobs(self, project_id: str, limit: int = 20) -> list[GenerationJob]:
        await self.require_project(project_id)
        result = await self.session.scalars(
            select(GenerationJob)
            .where(GenerationJob.project_id == project_id)
            .order_by(desc(GenerationJob.started_at), desc(GenerationJob.created_at))
            .limit(max(1, min(limit, 100)))
        )
        return list(result.all())

    async def begin_chapter_generation(self, project_id: str, chapter_id: str, model: str | None) -> Chapter:
        chapter = await self.require_chapter(project_id, chapter_id)
        chapter.status = "generating"
        if model:
            chapter.model = model
        await self.touch_project_chapter(project_id, chapter_id)
        await self.session.flush()
        await self.session.refresh(chapter)
        return chapter

    async def flush_body(
        self,
        project_id: str,
        chapter_id: str,
        text: str,
        *,
        job_id: str | None = None,
        status: str | None = None,
        model: str | None = None,
    ) -> Chapter:
        chapter = await self.require_chapter(project_id, chapter_id)
        write_body(project_id, chapter.body_path, text)
        chapter.char_count = count_chars(text)
        if status:
            chapter.status = status
        if model:
            chapter.model = model
        if job_id:
            job = await self.session.get(GenerationJob, job_id)
            if job is not None:
                job.last_flush_at = datetime.now(UTC)
        await self.session.flush()
        await self.session.refresh(chapter)
        return chapter

    async def restore_previous(self, project_id: str, chapter_id: str) -> dict:
        chapter = await self.require_chapter(project_id, chapter_id)
        if chapter.status == "generating":
            raise NovelError("这一章正在生成，不能恢复上一稿。", 409)
        prev = chapter_file(project_id, previous_rel(chapter.body_path))
        if not prev.is_file():
            raise NovelError("没有上一稿。", 404)
        text = prev.read_text(encoding="utf-8")
        write_body(project_id, chapter.body_path, text)
        chapter.char_count = count_chars(text)
        if chapter.char_count == 0 and chapter.status != "accepted":
            chapter.status = "empty"
        else:
            chapter.status = "draft"
        await self.touch_project_chapter(project_id, chapter_id)
        await self.session.flush()
        await self.session.refresh(chapter)
        return await self.get_chapter(project_id, chapter_id, touch=False)

    async def accept_chapter(self, project_id: str, chapter_id: str) -> dict:
        chapter = await self.require_chapter(project_id, chapter_id)
        if chapter.status == "generating":
            raise NovelError("这一章正在生成，不能接受。", 409)
        if chapter.char_count == 0:
            raise NovelError("空白章不能接受。", 409)
        chapter.status = "accepted"
        await self.touch_project_chapter(project_id, chapter_id)
        await self.session.flush()
        await self.session.refresh(chapter)
        return await self.get_chapter(project_id, chapter_id, touch=False)

    async def set_summary(self, project_id: str, chapter_id: str, summary: str) -> Chapter:
        chapter = await self.require_chapter(project_id, chapter_id)
        chapter.summary = summary
        await self.session.flush()
        await self.session.refresh(chapter)
        return chapter

    async def delete_finished_jobs(self, project_id: str) -> int:
        await self.require_project(project_id)
        result = await self.session.execute(
            delete(GenerationJob).where(
                GenerationJob.project_id == project_id,
                GenerationJob.status != "running",
            )
        )
        await self.session.flush()
        return int(result.rowcount or 0)


def job_payload(job: GenerationJob) -> dict:
    return {
        "id": job.id,
        "projectId": job.project_id,
        "chapterId": job.chapter_id,
        "kind": job.kind,
        "status": job.status,
        "model": job.model,
        "promptTokens": job.prompt_tokens,
        "completionTokens": job.completion_tokens,
        "reasoningTokens": job.reasoning_tokens,
        "error": job.error,
        "finishReason": job.finish_reason,
        "startedAt": iso(job.started_at),
        "finishedAt": iso(job.finished_at),
    }
