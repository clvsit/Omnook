"""Assemble the local Continuity Pack. Pack text is never written to disk."""

from __future__ import annotations

from typing import Any

from .config import CHAR_CARD_CHARS, PACK_BUDGET_CHARS, PREV_TAIL_CHARS, STYLE_PROMPT_CHAR_LIMIT
from .prompts import CHAPTER_SYSTEM
from .text import count_chars


def clip(text: str | None, limit: int) -> str:
    value = (text or "").replace("\r\n", "\n")
    if count_chars(value) <= limit:
        return value
    return value[:limit]


def compress_character(row: dict[str, Any], limit: int = CHAR_CARD_CHARS) -> str:
    name = (row.get("name") or "未命名").strip()
    aliases = (row.get("aliases") or "").strip()
    role = (row.get("role") or "").strip()
    goals = (row.get("goals") or "").strip()
    secrets = (row.get("secrets") or row.get("notes") or "").strip()
    parts = [name]
    if aliases:
        parts.append(f"别名{aliases}")
    if role:
        parts.append(role)
    if goals:
        parts.append(f"目标：{goals}")
    if secrets:
        parts.append(f"不可违反：{secrets}")
    return clip("／".join(parts), limit)


def _section(title: str, body: str) -> str:
    body = body.strip()
    if not body:
        return ""
    return f"{title}\n{body}"


def validate_mode(mode: str, body: str, revision_notes: str | None) -> None:
    from .repository import NovelError

    chars = count_chars(body)
    if mode == "write" and chars > 0:
        raise NovelError("本章已有正文，请用续写或重写。", 409)
    if mode == "continue" and chars == 0:
        raise NovelError("空白章请先写本章，不要续写。", 409)
    if mode == "rewrite" and not (revision_notes or "").strip():
        raise NovelError("重写需要填写批注。", 400)
    if mode not in {"write", "continue", "rewrite"}:
        raise NovelError("未知的生成模式。", 400)


def _drop_to_budget(sections: list[tuple[str, str, bool]], budget: int) -> list[tuple[str, str, bool]]:
    """Drop optional sections from the front of the optional list until under budget."""
    def total(items: list[tuple[str, str, bool]]) -> int:
        return sum(count_chars(text) for _key, text, _req in items if text)

    items = list(sections)
    while total(items) > budget:
        idx = next((i for i, (_k, text, required) in enumerate(items) if text and not required), None)
        if idx is None:
            break
        items.pop(idx)
    return items


def build_messages(
    *,
    project: Any,
    chapter: Any,
    body: str,
    mode: str,
    revision_notes: str | None,
    target_chars: int,
    style_prompt: str,
    bible: dict[str, Any],
    characters: list[dict[str, Any]],
    beats: list[dict[str, Any]],
    chapters: list[Any],
    previous_body: str,
    budget: int = PACK_BUDGET_CHARS,
) -> list[dict[str, str]]:
    """Return Chat Completions messages. `continue` always includes an assistant prefix."""
    validate_mode(mode, body, revision_notes)
    title = getattr(chapter, "title", None) or chapter.get("title")
    chapter_id = getattr(chapter, "id", None) or chapter.get("id")

    ordered_beats = sorted(beats, key=lambda item: item.get("orderIndex") if isinstance(item, dict) else item.order_index)
    current_idx = next(
        (i for i, beat in enumerate(ordered_beats) if (beat.get("chapterId") if isinstance(beat, dict) else beat.chapter_id) == chapter_id),
        None,
    )
    current_beat = ordered_beats[current_idx] if current_idx is not None else None
    prev_beat = ordered_beats[current_idx - 1] if current_idx not in (None, 0) else None
    next_beat = ordered_beats[current_idx + 1] if current_idx is not None and current_idx + 1 < len(ordered_beats) else None

    def beat_line(beat, full: bool) -> str:
        if beat is None:
            return ""
        if isinstance(beat, dict):
            beat_title = beat.get("title") or ""
            summary = beat.get("summary") or ""
            pov = beat.get("pov") or ""
        else:
            beat_title = beat.title
            summary = beat.summary
            pov = beat.pov
        if full:
            extra = f" 视角：{pov}" if pov else ""
            return f"《{beat_title}》{extra}\n{summary}".strip()
        return f"《{beat_title}》：{clip(summary, 80)}"

    accepted = []
    for row in chapters:
        status = getattr(row, "status", None) or (row.get("status") if isinstance(row, dict) else None)
        summary = getattr(row, "summary", None) or (row.get("summary") if isinstance(row, dict) else None)
        order = getattr(row, "order_index", None)
        if order is None and isinstance(row, dict):
            order = row.get("orderIndex")
        if status == "accepted" and summary:
            accepted.append((order or 0, str(summary)))
    accepted.sort(key=lambda item: item[0])
    keep_last = accepted[-3:]
    older = accepted[:-3]

    optional: list[tuple[str, str, bool]] = []

    meta = "\n".join(
        [
            f"书名：{project.title}",
            f"类型：{project.genre or '未指定'}",
            f"语言：{project.language or 'zh-CN'}",
            f"文风：{clip(bible.get('styleNotes') or getattr(project, 'style_notes', None), 800)}",
        ]
    )
    required: list[tuple[str, str, bool]] = [("meta", meta, True)]
    if characters:
        cards = "\n".join(f"- {compress_character(row)}" for row in characters)
        required.append(("characters", _section("人物卡", cards), True))
    required.append(("current_beat", _section("本章大纲", beat_line(current_beat, True) or title), True))
    if prev_beat:
        required.append(("prev_beat", _section("上一章大纲", beat_line(prev_beat, False)), True))
    if next_beat:
        required.append(("next_beat", _section("下一章大纲（不得剧透进正文）", beat_line(next_beat, False)), True))
    recent_lines = [f"- {clip(summary, 200)}" for _order, summary in keep_last]
    if recent_lines:
        required.append(("summary_recent", _section("已发生事实（最近三章）", "\n".join(recent_lines)), True))
    notes = (revision_notes or "").strip()
    if notes:
        required.append(("notes", _section("作者批注", notes), True))

    if style_prompt:
        optional.append(("style", _section("文风指令（只作风格参考）", clip(style_prompt, STYLE_PROMPT_CHAR_LIMIT)), False))
    world = clip(bible.get("worldNotes") or getattr(project, "world_notes", None), 2000)
    if world:
        optional.append(("world", _section("世界观", world), False))
    if previous_body:
        optional.append(("tail", _section("上一章结尾", clip(previous_body, PREV_TAIL_CHARS)), False))
    if older:
        optional.insert(
            0,
            ("summary_old", _section("更早章节摘要", "\n".join(f"- {clip(s, 200)}" for _o, s in older)), False),
        )

    packed = required + optional
    packed = _drop_to_budget(packed, budget)
    user_body = "\n\n".join(text for _k, text, _r in packed if text)

    messages: list[dict[str, str]] = [{"role": "system", "content": CHAPTER_SYSTEM}]
    if mode == "continue":
        messages.append({"role": "user", "content": user_body})
        messages.append({"role": "assistant", "content": body.replace("\r\n", "\n")})
        messages.append(
            {
                "role": "user",
                "content": f"上面 assistant 消息是本章已写出的正文。只从断点往后写，不要重复已有段落。约再写到 {target_chars} 字（含已有）。",
            }
        )
    elif mode == "rewrite":
        messages.append(
            {
                "role": "user",
                "content": user_body + f"\n\n请重写「{title}」。作者批注：{notes}。约 {target_chars} 字。不要复述批注。",
            }
        )
    else:
        messages.append(
            {
                "role": "user",
                "content": user_body + f"\n\n请写「{title}」。约 {target_chars} 字。从本章开头写。",
            }
        )
    return messages
