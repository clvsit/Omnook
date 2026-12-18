"""Bible/outline JSON generation and chapter SSE streaming."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi.responses import StreamingResponse
from services.xai_client import XAIError, chat, status as xai_status, stream_chat

from .config import (
    CHAPTER_TEMPERATURE,
    FLUSH_EVERY_DELTAS,
    FLUSH_INTERVAL_SECONDS,
    STYLE_PROMPT_CHAR_LIMIT,
)
from .continuity import build_messages, validate_mode
from .database import get_session_factory, recover_orphans
from .prompts import (
    BIBLE_SCHEMA,
    BIBLE_SYSTEM,
    OUTLINE_SCHEMA,
    OUTLINE_SYSTEM,
    SUMMARY_SCHEMA,
    SUMMARY_SYSTEM,
)
from .repository import (
    NovelError,
    NovelRepository,
    copy_previous,
    job_payload,
    read_body,
)
from .text import count_chars

JOBS: dict[str, dict[str, Any]] = {}

logger = logging.getLogger(__name__)


async def _with_repo(handler: Callable[[NovelRepository], Awaitable[Any]]) -> Any:
    factory = get_session_factory()
    async with factory() as session:
        repo = NovelRepository(session)
        try:
            result = await handler(repo)
            await session.commit()
            return result
        except Exception:
            await session.rollback()
            raise


async def _finish_job(job_id: str, **kwargs: Any) -> dict | None:
    async def run(repo: NovelRepository):
        job = await repo.finish_job(job_id, **kwargs)
        return job_payload(job) if job else None

    try:
        return await _with_repo(run)
    except Exception:
        logger.exception("failed to finish novel job %s", job_id)
        return None


def load_style_prompt(prompt_id: str | None) -> str:
    if not prompt_id:
        return ""
    try:
        from services.prompt import list_prompts

        for item in list_prompts():
            if item.get("id") != prompt_id:
                continue
            if item.get("type") != "standard":
                return ""
            content = str(item.get("content") or "").replace("\r\n", "\n")
            if count_chars(content) > STYLE_PROMPT_CHAR_LIMIT:
                content = content[:STYLE_PROMPT_CHAR_LIMIT]
            return content
    except Exception:
        logger.debug("style prompt %s unavailable", prompt_id, exc_info=True)
        return ""
    return ""


def _settings() -> dict:
    from services.xai_client import _novels_settings

    return _novels_settings()


def _clip(value: str | None, limit: int = 2000) -> str:
    text = (value or "").replace("\r\n", "\n").strip()
    if count_chars(text) > limit:
        return text[:limit]
    return text


def bible_user_message(project, bible: dict, style_prompt: str) -> str:
    characters = bible.get("characters") or []
    lines = [
        f"书名：{project.title}",
        f"类型：{project.genre or '未指定'}",
        f"语言：{project.language or 'zh-CN'}",
        f"目标章数：{project.target_chapters}",
        f"一句话设定：{_clip(project.premise) or '（无）'}",
    ]
    if style_prompt:
        lines.append(f"文风指令（来自 Prompt 库，只作风格参考）：\n{_clip(style_prompt, STYLE_PROMPT_CHAR_LIMIT)}")
    if bible.get("styleNotes"):
        lines.append(f"现有文风备注（可改写，不要丢掉作者意图）：\n{_clip(bible.get('styleNotes'))}")
    if bible.get("worldNotes"):
        lines.append(f"现有世界观（可改写，不要丢掉作者意图）：\n{_clip(bible.get('worldNotes'))}")
    if characters:
        rows = []
        for row in characters:
            rows.append(
                f"- {row.get('name') or '未命名'}（{row.get('role') or '未标明'}）："
                f"{_clip(row.get('personality') or row.get('goals') or '', 200)}"
            )
        lines.append("现有人物卡（可增补，不要无故改名）：\n" + "\n".join(rows))
    lines.append("请产出完整的文风说明、世界观短注和人物卡。只使用简体中文。不要写章节正文。")
    return "\n\n".join(lines)


def outline_user_message(project, bible: dict, style_prompt: str) -> str:
    characters = bible.get("characters") or []
    target = project.target_chapters
    lines = [
        f"书名：{project.title}",
        f"类型：{project.genre or '未指定'}",
        f"语言：{project.language or 'zh-CN'}",
        f"targetChapters：{target}",
        f"一句话设定：{_clip(project.premise) or '（无）'}",
    ]
    if style_prompt:
        lines.append(f"文风指令：\n{_clip(style_prompt, STYLE_PROMPT_CHAR_LIMIT)}")
    if bible.get("styleNotes"):
        lines.append(f"文风备注：\n{_clip(bible.get('styleNotes'))}")
    if bible.get("worldNotes"):
        lines.append(f"世界观：\n{_clip(bible.get('worldNotes'))}")
    if characters:
        rows = []
        for row in characters:
            rows.append(f"- {row.get('name') or '未命名'}（{row.get('role') or '未标明'}）")
        lines.append("人物：\n" + "\n".join(rows))
    lines.append(f"请产出接近 {target} 章的线性大纲。每章一个标题和 80–150 字的节拍。不要写正文。")
    return "\n\n".join(lines)


def bible_suggestion(parsed: dict) -> dict:
    characters = []
    for item in parsed.get("characters") or []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        characters.append(
            {
                "name": name,
                "role": str(item.get("role") or ""),
                "aliases": str(item.get("aliases") or ""),
                "appearance": str(item.get("appearance") or ""),
                "personality": str(item.get("personality") or ""),
                "goals": str(item.get("goals") or ""),
                "secrets": str(item.get("secrets") or ""),
            }
        )
    return {
        "styleNotes": str(parsed.get("style_notes") or ""),
        "worldNotes": str(parsed.get("world_notes") or ""),
        "characters": characters,
    }


def outline_suggestion(parsed: dict) -> dict:
    beats = []
    for item in parsed.get("beats") or []:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        if not title:
            continue
        beats.append(
            {
                "title": title,
                "summary": str(item.get("summary") or ""),
                "pov": str(item.get("pov") or "") or None,
            }
        )
    return {"beats": beats}


async def _start_job(project_id: str, kind: str, model: str) -> tuple[Any, dict, str, str, dict]:
    async def run(repo: NovelRepository):
        project = await repo.require_project(project_id)
        bible = await repo.get_bible(project_id)
        style_prompt = load_style_prompt(project.style_prompt_id)
        job = await repo.create_job(
            project_id,
            kind=kind,
            model=model,
            request_json={"kind": kind, "model": model},
        )
        return project, bible, style_prompt, job.id, job_payload(job)

    project, bible, style_prompt, job_id, job = await _with_repo(run)
    return project, bible, style_prompt, job_id, job


async def generate_bible(project_id: str) -> dict:
    settings = _settings()
    model = settings.get("outline_model") or settings["model"]
    project, bible, style_prompt, job_id, _job = await _start_job(project_id, "bible", model)
    try:
        result = await chat(
            messages=[
                {"role": "system", "content": BIBLE_SYSTEM},
                {"role": "user", "content": bible_user_message(project, bible, style_prompt)},
            ],
            response_format=BIBLE_SCHEMA,
            reasoning_effort=settings.get("outline_reasoning_effort") or "medium",
            model=model,
            max_completion_tokens=settings["max_output_tokens"],
        )
        parsed = result.get("parsed") or {}
        suggestion = bible_suggestion(parsed)
        job = await _finish_job(
            job_id,
            status="done",
            usage=result.get("usage"),
            finish_reason=result.get("finish_reason"),
            model=result.get("model") or model,
        )
        return {"success": True, "suggestion": suggestion, "job": job}
    except XAIError as exc:
        await _finish_job(job_id, status="error", error=exc.message, finish_reason="error")
        raise
    except Exception as exc:
        await _finish_job(job_id, status="error", error="生成失败。", finish_reason="error")
        logger.exception("bible generate failed for %s", project_id)
        raise XAIError("生成圣经建议失败。", 502) from exc


async def generate_outline(project_id: str) -> dict:
    settings = _settings()
    model = settings.get("outline_model") or settings["model"]
    project, bible, style_prompt, job_id, _job = await _start_job(project_id, "outline", model)
    try:
        result = await chat(
            messages=[
                {"role": "system", "content": OUTLINE_SYSTEM},
                {"role": "user", "content": outline_user_message(project, bible, style_prompt)},
            ],
            response_format=OUTLINE_SCHEMA,
            reasoning_effort=settings.get("outline_reasoning_effort") or "medium",
            model=model,
            max_completion_tokens=settings["max_output_tokens"],
        )
        parsed = result.get("parsed") or {}
        suggestion = outline_suggestion(parsed)
        job = await _finish_job(
            job_id,
            status="done",
            usage=result.get("usage"),
            finish_reason=result.get("finish_reason"),
            model=result.get("model") or model,
        )
        return {"success": True, "suggestion": suggestion, "job": job}
    except XAIError as exc:
        await _finish_job(job_id, status="error", error=exc.message, finish_reason="error")
        raise
    except Exception as exc:
        await _finish_job(job_id, status="error", error="生成失败。", finish_reason="error")
        logger.exception("outline generate failed for %s", project_id)
        raise XAIError("生成大纲建议失败。", 502) from exc


def require_generate_ready() -> dict:
    payload = xai_status()
    if not payload.get("enabled"):
        raise NovelError("Novel Studio 已关闭。", 404)
    if not payload.get("authenticated"):
        raise NovelError(payload.get("message") or "未配置 XAI_API_KEY。", 503)
    return payload


def _sse(payload: dict[str, Any]) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def any_running_chapter_job() -> bool:
    return any(slot.get("kind") == "chapter" for slot in JOBS.values())


def active_chapter_job_id(chapter_id: str) -> str | None:
    slot = JOBS.get(chapter_id)
    if slot and slot.get("kind") == "chapter":
        return slot.get("job_id")
    return None


def summary_job_key(chapter_id: str) -> str:
    return f"summary:{chapter_id}"


async def cancel_slot(key: str) -> bool:
    slot = JOBS.get(key)
    if not slot:
        return False
    event = slot.get("cancel_event")
    if event is not None:
        event.set()
    resp = slot.get("httpx_cm")
    if resp is not None:
        try:
            await resp.aclose()
        except Exception:
            logger.debug("aclose job %s failed", key, exc_info=True)
    task = slot.get("task")
    if task is not None and not task.done():
        task.cancel()
    return True


async def preempt_summary_jobs() -> None:
    for key, slot in list(JOBS.items()):
        if slot.get("kind") == "summary":
            await cancel_slot(key)


async def stop_all_jobs() -> None:
    for key in list(JOBS):
        await cancel_slot(key)
    JOBS.clear()


async def recover_live_orphans() -> int:
    skip_chapters = [cid for cid, slot in JOBS.items() if slot.get("kind") == "chapter"]
    skip_jobs = [slot.get("job_id") for slot in JOBS.values() if slot.get("job_id")]
    return await recover_orphans(skip_chapter_ids=skip_chapters, skip_job_ids=skip_jobs)


async def cancel_chapter(project_id: str, chapter_id: str) -> dict:
    found = await cancel_slot(chapter_id)
    if not found:
        await recover_orphans(skip_chapter_ids=[cid for cid in JOBS if cid != chapter_id])
    return {"success": True, "cancelled": found}


def summary_user_message(project, chapter, body: str) -> str:
    text = (body or "").replace("\r\n", "\n")
    if count_chars(text) > 12_000:
        text = text[:12_000]
    return (
        f"书名：{project.title}\n"
        f"章标题：{chapter.title}\n\n"
        f"本章正文：\n{text}\n\n"
        "请用 120–200 字概括本章已发生的事实（谁做了什么、状态变化）。"
    )


async def _run_summary(project_id: str, chapter_id: str, job_id: str, cancel_event: asyncio.Event, slot: dict) -> None:
    settings = _settings()
    model = settings.get("model") or "grok-4.7"
    try:
        ctx = await _load_pack_context(project_id, chapter_id)
        chapter = ctx["chapter"]
        body = ctx["body"]
        if cancel_event.is_set():
            await _finish_job(job_id, status="cancelled", finish_reason="cancelled", model=model)
            return
        if count_chars(body) == 0:
            await _finish_job(job_id, status="error", error="空白章不能写摘要。", finish_reason="error", model=model)
            return

        def on_response(response):
            slot["httpx_cm"] = response

        result = await chat(
            messages=[
                {"role": "system", "content": SUMMARY_SYSTEM},
                {"role": "user", "content": summary_user_message(ctx["project"], chapter, body)},
            ],
            response_format=SUMMARY_SCHEMA,
            reasoning_effort="low",
            model=model,
            max_completion_tokens=min(1024, int(settings.get("max_output_tokens") or 1024)),
            on_response=on_response,
            cancel_event=cancel_event,
        )
        if cancel_event.is_set():
            await _finish_job(job_id, status="cancelled", usage=result.get("usage"), finish_reason="cancelled", model=model)
            return
        parsed = result.get("parsed") or {}
        summary = str(parsed.get("summary") or "").strip()
        if not summary:
            await _finish_job(job_id, status="error", error="模型没有返回摘要。", usage=result.get("usage"), finish_reason="error", model=model)
            return

        async def save(repo: NovelRepository):
            await repo.set_summary(project_id, chapter_id, summary)

        await _with_repo(save)
        await _finish_job(
            job_id,
            status="done",
            usage=result.get("usage"),
            finish_reason=result.get("finish_reason"),
            model=result.get("model") or model,
        )
    except asyncio.CancelledError:
        await _finish_job(job_id, status="cancelled", finish_reason="cancelled", model=model)
        raise
    except XAIError as exc:
        status = "cancelled" if cancel_event.is_set() else "error"
        await _finish_job(
            job_id,
            status=status,
            error=None if status == "cancelled" else exc.message,
            finish_reason="cancelled" if status == "cancelled" else "error",
            model=model,
        )
    except Exception:
        logger.exception("summary failed for %s", chapter_id)
        await _finish_job(job_id, status="error", error="摘要失败。", finish_reason="error", model=model)
    finally:
        key = summary_job_key(chapter_id)
        if JOBS.get(key) is slot:
            JOBS.pop(key, None)


async def start_summary(project_id: str, chapter_id: str) -> dict:
    settings = _settings()
    model = settings.get("model") or "grok-4.7"
    key = summary_job_key(chapter_id)
    await cancel_slot(key)
    JOBS.pop(key, None)

    async def run(repo: NovelRepository):
        chapter = await repo.require_chapter(project_id, chapter_id)
        if chapter.status == "generating":
            raise NovelError("这一章正在生成，不能写摘要。", 409)
        if chapter.char_count == 0:
            raise NovelError("空白章不能写摘要。", 409)
        if chapter.status != "accepted":
            raise NovelError("请先接受这一章。", 409)
        job = await repo.create_job(
            project_id,
            kind="summary",
            chapter_id=chapter_id,
            model=model,
            request_json={"kind": "summary", "chapterId": chapter_id, "model": model},
        )
        return job.id, job_payload(job)

    job_id, job = await _with_repo(run)
    cancel_event = asyncio.Event()
    slot: dict[str, Any] = {
        "kind": "summary",
        "job_id": job_id,
        "task": None,
        "httpx_cm": None,
        "cancel_event": cancel_event,
    }
    JOBS[key] = slot
    slot["task"] = asyncio.create_task(_run_summary(project_id, chapter_id, job_id, cancel_event, slot))
    return {"success": True, "job": job}


async def accept_chapter(project_id: str, chapter_id: str) -> dict:
    async def run(repo: NovelRepository):
        return await repo.accept_chapter(project_id, chapter_id)

    chapter = await _with_repo(run)
    payload: dict[str, Any] = {"success": True, "chapter": chapter, "job": None}
    try:
        require_generate_ready()
        started = await start_summary(project_id, chapter_id)
        payload["job"] = started.get("job")
    except (NovelError, XAIError) as exc:
        logger.info("accept succeeded; summary skipped: %s", getattr(exc, "message", exc))
    return payload


async def _load_pack_context(project_id: str, chapter_id: str) -> dict[str, Any]:
    async def run(repo: NovelRepository):
        project = await repo.require_project(project_id)
        chapter = await repo.require_chapter(project_id, chapter_id)
        bible = await repo.get_bible(project_id)
        outline = await repo.get_outline(project_id)
        chapters = await repo.list_chapters(project_id)
        body = read_body(project_id, chapter.body_path)
        prev_body = ""
        earlier = [row for row in chapters if row.order_index < chapter.order_index]
        earlier.sort(key=lambda row: row.order_index)
        for row in reversed(earlier):
            if row.char_count > 0:
                prev_body = read_body(project_id, row.body_path)
                break
        return {
            "project": project,
            "chapter": chapter,
            "bible": bible,
            "beats": outline["beats"],
            "chapters": chapters,
            "body": body,
            "previous_body": prev_body,
            "style_prompt": load_style_prompt(project.style_prompt_id),
            "characters": bible.get("characters") or [],
        }

    return await _with_repo(run)


async def generate_chapter_sse(project_id: str, chapter_id: str, req) -> StreamingResponse:
    from . import config as novel_config

    await recover_live_orphans()
    ctx = await _load_pack_context(project_id, chapter_id)
    chapter = ctx["chapter"]
    body = ctx["body"]
    mode = req.mode
    revision_notes = req.revision_notes
    target_chars = int(req.target_chars or novel_config.DEFAULT_TARGET_CHARS)
    validate_mode(mode, body, revision_notes)

    if any_running_chapter_job() or (chapter.status == "generating" and chapter_id in JOBS):
        raise NovelError("已有章节生成任务", 409)
    if chapter.status == "generating":
        await recover_live_orphans()
        ctx = await _load_pack_context(project_id, chapter_id)
        chapter = ctx["chapter"]
        body = ctx["body"]
        validate_mode(mode, body, revision_notes)

    await preempt_summary_jobs()
    settings = _settings()
    model = settings["model"]

    async def start_job(repo: NovelRepository):
        if mode == "rewrite":
            copy_previous(project_id, chapter.body_path)
        job = await repo.create_job(
            project_id,
            kind="chapter",
            chapter_id=chapter_id,
            model=model,
            request_json={
                "mode": mode,
                "targetChars": target_chars,
                "model": model,
                "chapterId": chapter_id,
            },
        )
        await repo.begin_chapter_generation(project_id, chapter_id, model)
        return job.id

    job_id = await _with_repo(start_job)
    messages = build_messages(
        project=ctx["project"],
        chapter=chapter,
        body=body,
        mode=mode,
        revision_notes=revision_notes,
        target_chars=target_chars,
        style_prompt=ctx["style_prompt"],
        bible=ctx["bible"],
        characters=ctx["characters"],
        beats=ctx["beats"],
        chapters=ctx["chapters"],
        previous_body=ctx["previous_body"],
    )
    cancel_event = asyncio.Event()
    slot: dict[str, Any] = {
        "kind": "chapter",
        "job_id": job_id,
        "task": None,
        "httpx_cm": None,
        "cancel_event": cancel_event,
    }
    JOBS[chapter_id] = slot

    async def events():
        buf = [body if mode == "continue" else ""]
        last_flush = time.monotonic()
        deltas = 0
        finish_reason = "stop"
        usage = None
        ended = "done"

        async def persist(status: str | None = "generating"):
            text = "".join(buf)
            async def run(repo: NovelRepository):
                return await repo.flush_body(
                    project_id,
                    chapter_id,
                    text,
                    job_id=job_id,
                    status=status,
                    model=model,
                )
            try:
                await _with_repo(run)
            except Exception:
                logger.exception("flush chapter %s failed", chapter_id)

        q: asyncio.Queue = asyncio.Queue()

        async def heartbeat():
            try:
                while not cancel_event.is_set():
                    await asyncio.sleep(novel_config.HEARTBEAT_SECONDS)
                    if cancel_event.is_set():
                        break
                    await q.put(("ka", None))
            except asyncio.CancelledError:
                return

        async def pump():
            try:
                def on_response(response):
                    slot["httpx_cm"] = response

                async for chunk in stream_chat(
                    messages=messages,
                    reasoning_effort=settings.get("reasoning_effort") or "low",
                    model=model,
                    temperature=CHAPTER_TEMPERATURE,
                    max_completion_tokens=settings["max_output_tokens"],
                    on_response=on_response,
                    cancel_event=cancel_event,
                ):
                    if cancel_event.is_set():
                        break
                    await q.put(("delta", chunk))
                await q.put(("end", None))
            except asyncio.CancelledError:
                await q.put(("end", None))
                raise
            except XAIError as exc:
                if cancel_event.is_set():
                    await q.put(("end", None))
                else:
                    await q.put(("error", exc))
            except Exception:
                if cancel_event.is_set():
                    await q.put(("end", None))
                else:
                    logger.exception("chapter stream failed")
                    await q.put(("error", XAIError("生成失败。", 502)))

        hb = asyncio.create_task(heartbeat())
        worker = asyncio.create_task(pump())
        try:
            yield _sse({"type": "start", "jobId": job_id, "chapterId": chapter_id, "model": model})
            while True:
                if cancel_event.is_set() and q.empty():
                    ended = "cancelled"
                    break
                try:
                    kind, payload = await asyncio.wait_for(q.get(), timeout=0.5)
                except TimeoutError:
                    if cancel_event.is_set() and worker.done():
                        ended = "cancelled"
                        break
                    continue
                if kind == "ka":
                    yield ": keep-alive\n\n"
                elif kind == "delta":
                    text = (payload or {}).get("text") or ""
                    if text:
                        buf.append(text)
                        deltas += 1
                        now = time.monotonic()
                        if deltas >= FLUSH_EVERY_DELTAS or now - last_flush >= FLUSH_INTERVAL_SECONDS:
                            await persist("generating")
                            last_flush = now
                            deltas = 0
                        yield _sse({"type": "delta", "text": text})
                    if (payload or {}).get("finish_reason"):
                        finish_reason = payload["finish_reason"]
                    if (payload or {}).get("usage"):
                        usage = payload["usage"]
                elif kind == "error":
                    ended = "error"
                    err = payload
                    text = "".join(buf)
                    status = "draft" if count_chars(text) else "failed"
                    await persist(status)
                    await _finish_job(
                        job_id,
                        status="error",
                        error=getattr(err, "message", str(err)),
                        usage=usage,
                        finish_reason="error",
                        model=model,
                    )
                    try:
                        message = getattr(err, "message", "生成失败。")
                        if count_chars(text):
                            message = f"{message} 已保存已生成部分。"
                        yield _sse({"type": "error", "message": message, "status": status})
                    except Exception:
                        pass
                    return
                elif kind == "end":
                    break
            text = "".join(buf)
            if cancel_event.is_set() or ended == "cancelled":
                status = "draft" if count_chars(text) else "empty"
                await persist(status)
                await _finish_job(job_id, status="cancelled", usage=usage, finish_reason="cancelled", model=model)
                try:
                    yield _sse(
                        {
                            "type": "done",
                            "jobId": job_id,
                            "status": status,
                            "reason": "cancelled",
                            "charCount": count_chars(text),
                            "finishReason": "cancelled",
                        }
                    )
                except Exception:
                    pass
                return
            status = "draft" if count_chars(text) else "empty"
            await persist(status)
            await _finish_job(job_id, status="done", usage=usage, finish_reason=finish_reason, model=model)
            if usage:
                yield _sse(
                    {
                        "type": "usage",
                        "promptTokens": usage.get("prompt_tokens"),
                        "completionTokens": usage.get("completion_tokens"),
                        "reasoningTokens": usage.get("reasoning_tokens"),
                    }
                )
            yield _sse(
                {
                    "type": "done",
                    "jobId": job_id,
                    "charCount": count_chars(text),
                    "status": status,
                    "finishReason": finish_reason,
                }
            )
        except asyncio.CancelledError:
            text = "".join(buf)
            status = "draft" if count_chars(text) else "empty"
            await persist(status)
            await _finish_job(job_id, status="cancelled", usage=usage, finish_reason="cancelled", model=model)
            try:
                yield _sse(
                    {
                        "type": "done",
                        "jobId": job_id,
                        "status": status,
                        "reason": "cancelled",
                        "charCount": count_chars(text),
                        "finishReason": "cancelled",
                    }
                )
            except Exception:
                pass
        finally:
            cancel_event.set()
            hb.cancel()
            worker.cancel()
            for task in (hb, worker):
                try:
                    await task
                except (asyncio.CancelledError, Exception):
                    pass
            JOBS.pop(chapter_id, None)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
