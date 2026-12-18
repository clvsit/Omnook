"""On-demand article translation cached beside the library, never inside the source file."""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from datetime import datetime, timezone

from services.storage import atomic_write_text, path_lock, read_json_file

TRANSLATIONS_DIR_NAME = "translations"
TARGET_LANGS = {"zh": "简体中文", "en": "英文"}
MAX_BLOCK_CHARS = 2400
MAX_BATCH_CHARS = 1800
_MARKER = re.compile(r"@@BLOCK-(\d+)@@")
_IMAGE_LINE = re.compile(r"^!\[[^\]]*\]\([^)\s]+\)\s*$")
_URL_LINE = re.compile(r"^https?://\S+$")

_jobs: dict[str, dict] = {}
_guard = asyncio.Lock()


class TranslationError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def detect_language(text: str) -> str:
    cjk = len(re.findall(r"[\u3400-\u9fff]", text or ""))
    latin = len(re.findall(r"[A-Za-z]", text or ""))
    if cjk >= 20 and cjk >= latin:
        return "zh"
    if latin >= 20 and latin > cjk:
        return "en"
    if cjk > latin and cjk > 0:
        return "zh"
    if latin > 0:
        return "en"
    return "unknown"


def suggested_target(text: str) -> str:
    return "en" if detect_language(text) == "zh" else "zh"


def split_blocks(text: str) -> list[dict]:
    """Split Markdown into frozen blocks and translatable blocks."""
    lines = (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    raw: list[dict] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.startswith("```"):
            chunk = [line]
            index += 1
            while index < len(lines) and not lines[index].startswith("```"):
                chunk.append(lines[index])
                index += 1
            if index < len(lines):
                chunk.append(lines[index])
                index += 1
            _push_block(raw, "frozen", "\n".join(chunk))
            continue
        if not line.strip():
            index += 1
            continue
        chunk = []
        while index < len(lines) and lines[index].strip() and not lines[index].startswith("```"):
            chunk.append(lines[index])
            index += 1
        body = "\n".join(chunk)
        kind = "frozen" if _is_frozen(body) else "text"
        _push_block(raw, kind, body)
    blocks: list[dict] = []
    translate_index = 0
    for block in raw:
        if block["kind"] == "frozen":
            blocks.append({**block, "translateIndex": None})
            continue
        for piece in _split_long(block["text"]):
            blocks.append({"kind": "text", "text": piece, "translateIndex": translate_index})
            translate_index += 1
    return blocks


def batch_text_blocks(blocks: list[dict]) -> list[list[dict]]:
    text_blocks = [block for block in blocks if block["kind"] == "text"]
    batches: list[list[dict]] = []
    current: list[dict] = []
    size = 0
    for block in text_blocks:
        if current and size + len(block["text"]) > MAX_BATCH_CHARS:
            batches.append(current)
            current = []
            size = 0
        current.append(block)
        size += len(block["text"])
    if current:
        batches.append(current)
    return batches


def render_batch(blocks: list[dict]) -> str:
    return "\n\n".join(f"@@BLOCK-{block['translateIndex']}@@\n{_shield(block['text'])}" for block in blocks)


def parse_translation(payload: str, expected_ids: list[int]) -> dict[int, str]:
    text = _strip_fence(payload or "")
    matches = list(_MARKER.finditer(text))
    if not matches:
        if len(expected_ids) == 1 and text.strip():
            return {expected_ids[0]: text.strip()}
        return {}
    found: dict[int, str] = {}
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        value = text[match.end():end].strip()
        if value:
            found[int(match.group(1))] = value
    return found


def assemble(blocks: list[dict], parts: list[str | None]) -> str:
    rendered = []
    for block in blocks:
        if block["kind"] == "frozen":
            rendered.append(block["text"])
            continue
        translated = parts[block["translateIndex"]] if block["translateIndex"] < len(parts) else None
        rendered.append(translated.strip() if isinstance(translated, str) and translated.strip() else block["text"])
    return "\n\n".join(rendered).strip()


def assemble_translated(blocks: list[dict], parts: list[str | None]) -> str:
    """Only generated paragraphs belong in the editable target pane."""
    rendered = []
    for block in blocks:
        if block["kind"] == "frozen":
            rendered.append(block["text"])
        else:
            part = parts[block["translateIndex"]] if block["translateIndex"] < len(parts) else None
            if isinstance(part, str) and part.strip():
                rendered.append(part.strip())
    return "\n\n".join(rendered).strip()


def snapshot(article_path: str) -> dict:
    from services.article import read_library_article

    content = read_library_article(article_path)
    relative = _library_key(article_path)
    source_hash = _hash_text(content)
    detected = detect_language(content)
    blocks = split_blocks(content)
    total = sum(1 for block in blocks if block["kind"] == "text")
    cached = _read_cache(relative)
    cache_matches = bool(cached) and cached.get("sourceHash") == source_hash and cached.get("targetLang") in TARGET_LANGS
    parts = _aligned_parts(cached.get("parts") if cache_matches else None, total)
    done = sum(1 for part in parts if isinstance(part, str) and part.strip())
    if total == 0:
        status = "empty"
        translated = ""
    elif cached and not cache_matches:
        status = "stale"
        translated = ""
        done = 0
    elif done >= total and total > 0:
        status = "ready"
        translated = assemble(blocks, parts)
    elif done > 0:
        status = "partial"
        translated = assemble(blocks, parts)
    else:
        status = "missing"
        translated = ""
    job = _public_job(_jobs.get(relative))
    if job and job["state"] == "running" and job.get("sourceHash") == source_hash:
        status = "running"
    return {
        "success": True,
        "path": relative,
        "detectedLang": detected,
        "suggestedLang": suggested_target(content),
        "targetLang": (cached or {}).get("targetLang") if cache_matches else suggested_target(content),
        "status": status,
        "sourceHash": source_hash,
        "model": (cached or {}).get("model") or "",
        "content": translated,
        "translatedContent": assemble_translated(blocks, parts) if done and cache_matches else "",
        "done": done if status != "stale" else 0,
        "total": total,
        "job": job,
        "draft": _draft_snapshot(relative, source_hash),
    }


def _draft_snapshot(relative: str, source_hash: str) -> dict | None:
    draft = read_json_file(_cache_path(relative).with_suffix(".draft.json"), None)
    if not isinstance(draft, dict) or draft.get("path") != relative:
        return None
    return {**draft, "stale": draft.get("sourceHash") != source_hash}


def save_translation_draft(article_path: str, content: str, target_lang: str, source_hash: str, revision: int) -> dict:
    """Persist editable Markdown independently of AI block caches and the source."""
    from services.article import read_library_article

    relative = _library_key(article_path)
    if target_lang not in TARGET_LANGS:
        raise TranslationError("只支持中文或英文译文。")
    path = _cache_path(relative).with_suffix(".draft.json")
    with path_lock(path):
        current_hash = _hash_text(read_library_article(relative))
        if current_hash != source_hash:
            raise TranslationError("原文已更新，请重新打开对照翻译后保存。", 409)
        job = _jobs.get(relative)
        if job and job["state"] == "running":
            raise TranslationError("AI 正在翻译，请停止或等待完成后保存。", 409)
        current = read_json_file(path, {})
        current_revision = current.get("revision", 0) if isinstance(current, dict) else 0
        if current_revision != revision:
            raise TranslationError("译文已在其他窗口更新。请先复制当前内容，再重新打开对照翻译。", 409)
        draft = {
            "path": relative, "content": content, "targetLang": target_lang,
            "sourceHash": current_hash, "revision": current_revision + 1,
            "updatedAt": datetime.now(timezone.utc).isoformat(),
        }
        atomic_write_text(path, json.dumps(draft, ensure_ascii=False, indent=2))
    return {"success": True, "draft": {**draft, "stale": False}}


async def start_translation(article_path: str, target_lang: str | None, consent: bool, translator=None, force: bool = False) -> dict:
    if consent is not True:
        raise TranslationError("需要确认后再把正文发送去翻译。")
    from services.article import read_library_article

    content = read_library_article(article_path)
    relative = _library_key(article_path)
    detected = detect_language(content)
    language = target_lang or suggested_target(content)
    if language not in TARGET_LANGS:
        raise TranslationError("只支持译成中文或英文。")
    if detected == language:
        raise TranslationError("原文已经是目标语言。")
    blocks = split_blocks(content)
    total = sum(1 for block in blocks if block["kind"] == "text")
    if total == 0:
        raise TranslationError("这篇没有可翻译的正文。")
    source_hash = _hash_text(content)
    cached = _read_cache(relative)
    parts = _aligned_parts(cached.get("parts") if cached and cached.get("sourceHash") == source_hash and cached.get("targetLang") == language else None, total)
    if force:
        parts = [None] * total
    elif all(isinstance(part, str) and part.strip() for part in parts):
        return _finished_job(relative, language, source_hash, total)

    async with _guard:
        current = _jobs.get(relative)
        if current and current["state"] == "running" and not current["task"].done():
            if current["targetLang"] != language or current["sourceHash"] != source_hash:
                raise TranslationError("当前文章已有其他版本的翻译任务，请先停止或等待完成。", 409)
            return _public_job(current)
        running = next((job for job in _jobs.values() if job["state"] == "running" and not job["task"].done()), None)
        if running is not None:
            raise TranslationError("已有一篇文章正在翻译，请稍后再试。", 409)
        job = {
            "id": hashlib.sha256(f"{relative}:{source_hash}:{language}".encode("utf-8")).hexdigest()[:16],
            "path": relative,
            "targetLang": language,
            "sourceHash": source_hash,
            "state": "running",
            "done": sum(1 for part in parts if isinstance(part, str) and part.strip()),
            "total": total,
            "error": "",
            "model": (cached or {}).get("model") or "",
            "cancel": asyncio.Event(),
            "task": None,
        }
        if force:
            _write_cache(job, parts, complete=False)
        job["task"] = asyncio.create_task(_run_job(job, content, blocks, parts, translator or _default_translator))
        _jobs[relative] = job
        return _public_job(job)


async def cancel_translation(article_path: str) -> dict:
    relative = _library_key(article_path)
    job = _jobs.get(relative)
    if not job or job["state"] != "running":
        raise TranslationError("没有正在进行的翻译。", 404)
    job["cancel"].set()
    task = job.get("task")
    if task is not None and not task.done():
        try:
            await asyncio.wait_for(asyncio.shield(task), timeout=5)
        except (TimeoutError, asyncio.CancelledError, Exception):
            if not task.done():
                task.cancel()
    return _public_job(_jobs.get(relative) or job)


def delete_cached_translation(article_path: str) -> None:
    """Remove a cache by its library-relative path. The source file may already be gone."""
    from services.article import ARTICLE_DIR

    relative = article_path.replace("\\", "/").strip("/")
    path = ARTICLE_DIR / TRANSLATIONS_DIR_NAME / f"{hashlib.sha256(relative.encode('utf-8')).hexdigest()}.json"
    if path.is_file():
        path.unlink()
    draft_path = path.with_suffix(".draft.json")
    if draft_path.is_file():
        draft_path.unlink()
    _jobs.pop(relative, None)


def reset_translation_jobs() -> None:
    for job in _jobs.values():
        job["cancel"].set()
        task = job.get("task")
        if task is not None and not task.done():
            task.cancel()
    _jobs.clear()


async def _run_job(job: dict, content: str, blocks: list[dict], parts: list[str | None], translator) -> None:
    try:
        for batch in batch_text_blocks(blocks):
            pending = [block for block in batch if not (isinstance(parts[block["translateIndex"]], str) and parts[block["translateIndex"]].strip())]
            if not pending:
                continue
            if job["cancel"].is_set():
                job["state"] = "cancelled"
                return
            ids = [block["translateIndex"] for block in pending]
            parsed = {}
            model = job["model"]
            for attempt in (1, 2):
                if job["cancel"].is_set():
                    job["state"] = "cancelled"
                    return
                raw, model = await translator(job["targetLang"], render_batch(pending), job["cancel"], attempt)
                parsed = parse_translation(raw, ids)
                if all(item in parsed for item in ids):
                    break
            else:
                raise TranslationError("模型没有按段落返回译文。")
            for item in ids:
                parts[item] = parsed[item]
            job["model"] = model or job["model"]
            job["done"] = sum(1 for part in parts if isinstance(part, str) and part.strip())
            _write_cache(job, parts, complete=job["done"] >= job["total"])
        job["state"] = "done"
        job["done"] = job["total"]
        _write_cache(job, parts, complete=True)
    except asyncio.CancelledError:
        job["state"] = "cancelled"
        raise
    except Exception as exc:
        if job["cancel"].is_set():
            job["state"] = "cancelled"
            return
        job["state"] = "error"
        job["error"] = getattr(exc, "message", "") or str(exc) or "翻译失败"


async def _default_translator(target_lang: str, batch_text: str, cancel_event: asyncio.Event, attempt: int) -> tuple[str, str]:
    from services.rss_grok_cli import complete_text

    language = TARGET_LANGS[target_lang]
    retry = "上一次漏了段落标记。这一次只输出标记和对应译文。" if attempt > 1 else ""
    system = (
        f"你是严谨的翻译。把用户给出的每个片段译成{language}。{retry}"
        "每个片段以 @@BLOCK-数字@@ 开头。原样保留这些标记，顺序不变，不要新增或漏掉标记。"
        "标记之间只放译文。保留 Markdown 标记、链接地址、图片地址和行内代码。"
        "不要添加前言、注释或总结。"
    )
    return await complete_text(system, batch_text, cancel_event)


def _push_block(blocks: list[dict], kind: str, text: str) -> None:
    body = text.strip("\n")
    if body.strip():
        blocks.append({"kind": kind, "text": body})


def _is_frozen(text: str) -> bool:
    lines = [line for line in text.split("\n")]
    if lines and all(line.startswith("    ") or line.startswith("\t") or not line.strip() for line in lines):
        return True
    stripped = text.strip()
    if _IMAGE_LINE.match(stripped) or _URL_LINE.match(stripped):
        return True
    return not re.search(r"[\u3400-\u9fffA-Za-z]", stripped)


def _split_long(text: str) -> list[str]:
    if len(text) <= MAX_BLOCK_CHARS:
        return [text]
    pieces: list[str] = []
    current: list[str] = []
    size = 0
    for line in text.split("\n"):
        chunks = [line[offset:offset + MAX_BLOCK_CHARS] for offset in range(0, len(line), MAX_BLOCK_CHARS)] or [""]
        for chunk in chunks:
            if current and size + len(chunk) + 1 > MAX_BLOCK_CHARS:
                pieces.append("\n".join(current))
                current = []
                size = 0
            current.append(chunk)
            size += len(chunk) + 1
    if current:
        pieces.append("\n".join(current))
    return [piece for piece in pieces if piece.strip()]


def _shield(text: str) -> str:
    return text.replace("@@BLOCK-", "@@ BLOCK-")


def _strip_fence(text: str) -> str:
    stripped = text.strip()
    if not stripped.startswith("```"):
        return stripped
    lines = stripped.split("\n")
    if lines and lines[0].startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]
    return "\n".join(lines).strip()


def _hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _library_key(article_path: str) -> str:
    from services.article import _resolve_library_path, LIBRARY_TEXT_EXTENSIONS, ARTICLE_DIR

    path = _resolve_library_path(article_path, LIBRARY_TEXT_EXTENSIONS)
    return path.resolve().relative_to(ARTICLE_DIR.resolve()).as_posix()


def _cache_path(article_path: str):
    from services.article import ARTICLE_DIR

    key = article_path if article_path.endswith((".md", ".txt")) and "/" not in article_path[:1] else article_path
    digest = hashlib.sha256(_library_key(key).encode("utf-8")).hexdigest()
    return ARTICLE_DIR / TRANSLATIONS_DIR_NAME / f"{digest}.json"


def _read_cache(relative: str) -> dict | None:
    data = read_json_file(_cache_path(relative), None)
    if not isinstance(data, dict) or data.get("path") != relative:
        return None
    return data


def _aligned_parts(parts, total: int) -> list[str | None]:
    aligned: list[str | None] = [None] * total
    if not isinstance(parts, list):
        return aligned
    for index, part in enumerate(parts[:total]):
        if isinstance(part, str) and part.strip():
            aligned[index] = part.strip()
    return aligned


def _write_cache(job: dict, parts: list[str | None], complete: bool) -> None:
    path = _cache_path(job["path"])
    payload = {
        "path": job["path"],
        "sourceHash": job["sourceHash"],
        "targetLang": job["targetLang"],
        "model": job.get("model") or "",
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "complete": complete,
        "parts": parts,
    }
    with path_lock(path):
        atomic_write_text(path, json.dumps(payload, ensure_ascii=False, indent=2))


def _public_job(job: dict | None) -> dict | None:
    if not job:
        return None
    return {
        "id": job["id"],
        "path": job["path"],
        "targetLang": job["targetLang"],
        "sourceHash": job["sourceHash"],
        "state": job["state"],
        "done": job["done"],
        "total": job["total"],
        "error": job.get("error") or "",
        "model": job.get("model") or "",
    }


def _finished_job(relative: str, language: str, source_hash: str, total: int) -> dict:
    return {
        "id": "",
        "path": relative,
        "targetLang": language,
        "sourceHash": source_hash,
        "state": "done",
        "done": total,
        "total": total,
        "error": "",
        "model": (_read_cache(relative) or {}).get("model") or "",
    }
