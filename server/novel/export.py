"""Build Markdown / zip exports for a novel project. No job logs."""

from __future__ import annotations

import io
import json
import re
import zipfile
from typing import Any

from .repository import NovelRepository, project_brief, read_body
from .text import count_chars

_UNSAFE = re.compile(r'[\\/:*?"<>|]+')


def safe_stem(title: str, index: int) -> str:
    cleaned = _UNSAFE.sub("", (title or "").strip()) or "untitled"
    cleaned = cleaned.replace("\n", " ").strip()
    if count_chars(cleaned) > 40:
        cleaned = cleaned[:40].rstrip()
    return f"{index:02d}-{cleaned}"


def _bible_md(bible: dict[str, Any]) -> str:
    lines = ["# 圣经", ""]
    if bible.get("styleNotes"):
        lines.extend(["## 文风", bible["styleNotes"].strip(), ""])
    if bible.get("worldNotes"):
        lines.extend(["## 世界观", bible["worldNotes"].strip(), ""])
    characters = bible.get("characters") or []
    if characters:
        lines.append("## 人物")
        for row in characters:
            name = row.get("name") or "未命名"
            role = row.get("role") or ""
            heading = f"### {name}" + (f"（{role}）" if role else "")
            lines.append(heading)
            for label, key in (
                ("别名", "aliases"),
                ("外貌", "appearance"),
                ("性格", "personality"),
                ("目标", "goals"),
                ("不可违反", "secrets"),
                ("备注", "notes"),
            ):
                value = (row.get(key) or "").strip()
                if value:
                    lines.append(f"- {label}：{value}")
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _outline_md(beats: list[dict[str, Any]]) -> str:
    lines = ["# 大纲", ""]
    for index, beat in enumerate(beats, start=1):
        title = beat.get("title") or "未命名"
        pov = beat.get("pov") or ""
        extra = f" · 视角：{pov}" if pov else ""
        lines.append(f"## {index}. {title}{extra}")
        summary = (beat.get("summary") or "").strip()
        if summary:
            lines.append(summary)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _chapter_md(order: int, title: str, body: str) -> str:
    heading = f"# 第{order}章 {title}".strip()
    text = (body or "").replace("\r\n", "\n").strip()
    if text:
        return f"{heading}\n\n{text}\n"
    return f"{heading}\n"


def _book_md(project, bible: dict[str, Any], beats: list[dict[str, Any]], chapters: list[tuple[int, str, str]]) -> str:
    parts = [f"# {project.title}", ""]
    if project.premise:
        parts.extend([project.premise.strip(), ""])
    if bible.get("styleNotes") or bible.get("worldNotes"):
        parts.append(_bible_md(bible).replace("# 圣经", "## 设定", 1).rstrip())
        parts.append("")
    if beats:
        parts.append(_outline_md(beats).replace("# 大纲", "## 大纲", 1).rstrip())
        parts.append("")
    for order, title, body in chapters:
        parts.append(_chapter_md(order, title, body).rstrip())
        parts.append("")
    return "\n".join(parts).rstrip() + "\n"


def _project_json(project, bible: dict[str, Any], first_chapter_id: str | None) -> dict[str, Any]:
    brief = project_brief(project, first_chapter_id=first_chapter_id)
    brief["styleNotes"] = bible.get("styleNotes") or ""
    brief["worldNotes"] = bible.get("worldNotes") or ""
    brief["characters"] = [
        {key: row.get(key) for key in ("id", "name", "role", "aliases", "appearance", "personality", "goals", "secrets", "notes")}
        for row in (bible.get("characters") or [])
    ]
    return brief


async def collect_export(repo: NovelRepository, project_id: str) -> dict[str, Any]:
    project = await repo.require_project(project_id)
    bible = await repo.get_bible(project_id)
    outline = await repo.get_outline(project_id)
    rows = await repo.list_chapters(project_id)
    first_id = await repo.first_chapter_id(project_id)
    chapters = []
    for row in rows:
        body = read_body(project_id, row.body_path)
        chapters.append((row.order_index + 1, row.title, body, row))
    return {
        "project": project,
        "bible": bible,
        "beats": outline.get("beats") or [],
        "chapters": chapters,
        "first_chapter_id": first_id,
    }


def render_book(data: dict[str, Any]) -> str:
    chapters = [(order, title, body) for order, title, body, _row in data["chapters"]]
    return _book_md(data["project"], data["bible"], data["beats"], chapters)


def render_zip(data: dict[str, Any]) -> bytes:
    project = data["project"]
    bible = data["bible"]
    beats = data["beats"]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "project.json",
            json.dumps(_project_json(project, bible, data["first_chapter_id"]), ensure_ascii=False, indent=2) + "\n",
        )
        archive.writestr("bible.md", _bible_md(bible))
        archive.writestr("outline.md", _outline_md(beats))
        archive.writestr("book.md", render_book(data))
        for order, title, body, _row in data["chapters"]:
            archive.writestr(f"chapters/{safe_stem(title, order)}.md", _chapter_md(order, title, body))
    return buf.getvalue()
