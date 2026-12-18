"""Pydantic request bodies for Novel Studio. API fields are camelCase."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


def to_camel(value: str) -> str:
    first, *rest = value.split("_")
    return first + "".join(word.capitalize() for word in rest)


class APIModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="ignore",
    )


class ProjectCreate(APIModel):
    title: str = Field(min_length=1, max_length=200)
    genre: str | None = Field(default=None, max_length=80)
    premise: str | None = None
    language: str = Field(default="zh-CN", max_length=16)
    target_chapters: int = Field(default=12, ge=1, le=200)
    style_prompt_id: str | None = Field(default=None, max_length=64)


class ProjectUpdate(APIModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    genre: str | None = Field(default=None, max_length=80)
    premise: str | None = None
    language: str | None = Field(default=None, max_length=16)
    target_chapters: int | None = Field(default=None, ge=1, le=200)
    status: str | None = Field(default=None, pattern="^(drafting|paused|completed)$")
    style_prompt_id: str | None = None


class BibleUpdate(APIModel):
    style_notes: str | None = None
    world_notes: str | None = None
    style_prompt_id: str | None = Field(default=None, max_length=64)


class CharacterCreate(APIModel):
    name: str = Field(min_length=1, max_length=120)
    role: str | None = Field(default=None, max_length=80)
    aliases: str | None = Field(default=None, max_length=300)
    appearance: str | None = None
    personality: str | None = None
    goals: str | None = None
    secrets: str | None = None
    notes: str | None = None
    sort_index: int | None = Field(default=None, ge=0, le=10_000)


class CharacterUpdate(APIModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    role: str | None = Field(default=None, max_length=80)
    aliases: str | None = Field(default=None, max_length=300)
    appearance: str | None = None
    personality: str | None = None
    goals: str | None = None
    secrets: str | None = None
    notes: str | None = None
    sort_index: int | None = Field(default=None, ge=0, le=10_000)


class OutlineBeatIn(APIModel):
    id: str | None = None
    chapter_id: str | None = None
    title: str = Field(min_length=1, max_length=200)
    summary: str = ""
    pov: str | None = Field(default=None, max_length=120)


class OutlinePut(APIModel):
    beats: list[OutlineBeatIn] = Field(default_factory=list)
    archive_chapter_ids: list[str] = Field(default_factory=list)


class ChapterUpdate(APIModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    body: str | None = None
    notes: str | None = None


class GenerateRequest(APIModel):
    mode: str = Field(pattern="^(write|continue|rewrite)$")
    revision_notes: str | None = None
    target_chars: int = Field(default=3500, ge=200, le=20_000)
