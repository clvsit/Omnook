"""System prompts and structured-output schemas for Novel Studio."""

from __future__ import annotations

from typing import Any

CHAPTER_SYSTEM = """你是中文小说写手，只根据用户提供的设定、大纲和连续性资料写作。
规则：
1. 只写用户指定的这一章，不要输出其它章，不要写「第N章完」之外的元评论。
2. 专有名词（人名、地名、物名）必须与资料一致，不得改名或生造资料未出现的主要人物。
3. 不得剧透后续章节的大纲内容。
4. 输出纯正文（可含对白与分段），不要前言（例如「好的，这一章…」），不要 Markdown 标题除非正文需要。
5. 语言：简体中文。"""

BIBLE_SYSTEM = "根据一句话设定，产出适合长篇连载的文风说明、世界观短注和人物卡。只使用简体中文。不要写章节正文。"

OUTLINE_SYSTEM = "根据设定与人物，产出线性章纲。每章一个标题和 80–150 字的节拍。不要写正文。章数尽量接近 targetChapters。"

SUMMARY_SYSTEM = "用 120–200 字概括本章已发生的事实（谁做了什么、状态变化），供后章连续性使用。不要评价文笔，不要剧透未发生的事。不要输出人物卡或建议改设定。"

BIBLE_SCHEMA: dict[str, Any] = {
    "type": "json_schema",
    "json_schema": {
        "name": "novel_bible",
        "strict": True,
        "schema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["style_notes", "world_notes", "characters"],
            "properties": {
                "style_notes": {"type": "string"},
                "world_notes": {"type": "string"},
                "characters": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["name", "role", "aliases", "appearance", "personality", "goals", "secrets"],
                        "properties": {
                            "name": {"type": "string"},
                            "role": {"type": "string"},
                            "aliases": {"type": "string"},
                            "appearance": {"type": "string"},
                            "personality": {"type": "string"},
                            "goals": {"type": "string"},
                            "secrets": {"type": "string"},
                        },
                    },
                },
            },
        },
    },
}

OUTLINE_SCHEMA: dict[str, Any] = {
    "type": "json_schema",
    "json_schema": {
        "name": "novel_outline",
        "strict": True,
        "schema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["beats"],
            "properties": {
                "beats": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["title", "summary", "pov"],
                        "properties": {
                            "title": {"type": "string"},
                            "summary": {"type": "string"},
                            "pov": {"type": "string"},
                        },
                    },
                },
            },
        },
    },
}

SUMMARY_SCHEMA: dict[str, Any] = {
    "type": "json_schema",
    "json_schema": {
        "name": "chapter_summary",
        "strict": True,
        "schema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["summary"],
            "properties": {
                "summary": {"type": "string"},
            },
        },
    },
}
