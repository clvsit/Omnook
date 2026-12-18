from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

HighlightColor = Literal["yellow", "green", "blue", "pink"]


class HighlightCreate(BaseModel):
    book_id: str
    chapter_id: str
    paragraph_id: str
    start_offset: int = Field(ge=0)
    end_offset: int = Field(gt=0)
    selected_text: str = Field(min_length=1, max_length=20_000)
    color: HighlightColor = "yellow"

    @model_validator(mode="after")
    def validate_offsets(self) -> "HighlightCreate":
        if self.end_offset <= self.start_offset:
            raise ValueError("end_offset must be greater than start_offset")
        return self


class HighlightUpdate(BaseModel):
    color: HighlightColor


class HighlightResponse(BaseModel):
    id: str
    book_id: str
    chapter_id: str
    paragraph_id: str
    start_offset: int
    end_offset: int
    selected_text: str
    color: HighlightColor
    created_at: datetime
    updated_at: datetime


class NoteCreate(BaseModel):
    book_id: str
    chapter_id: str | None = None
    paragraph_id: str | None = None
    highlight_id: str | None = None
    title: str | None = Field(default=None, max_length=300)
    content: str = Field(min_length=1, max_length=100_000)

    @field_validator("title", mode="before")
    @classmethod
    def normalize_title(cls, value: str | None) -> str | None:
        return value.strip() if value and value.strip() else None

    @field_validator("content")
    @classmethod
    def normalize_content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("content must not be blank")
        return value


class NoteUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=300)
    content: str | None = Field(default=None, min_length=1, max_length=100_000)

    @field_validator("title", mode="before")
    @classmethod
    def normalize_title(cls, value: str | None) -> str | None:
        return value.strip() if value and value.strip() else None

    @field_validator("content")
    @classmethod
    def normalize_content(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("content must not be blank")
        return value

    @model_validator(mode="after")
    def require_change(self) -> "NoteUpdate":
        if "title" not in self.model_fields_set and "content" not in self.model_fields_set:
            raise ValueError("at least one field must be provided")
        if "content" in self.model_fields_set and self.content is None:
            raise ValueError("content must not be null")
        return self


class NoteResponse(BaseModel):
    id: str
    book_id: str
    chapter_id: str | None
    chapter_title: str | None
    paragraph_id: str | None
    paragraph_excerpt: str | None
    highlight_id: str | None
    selected_text: str | None
    highlight_color: HighlightColor | None
    title: str | None
    content: str
    source: str
    created_at: datetime
    updated_at: datetime
    location_pending: bool = False


class DetachedHighlightResponse(BaseModel):
    id: str
    chapter_title: str | None
    selected_text: str
    color: HighlightColor


class NoteListResponse(BaseModel):
    items: list[NoteResponse]
    total: int
    detached_highlights: list[DetachedHighlightResponse] = Field(default_factory=list)


class ChapterNoteUpsert(BaseModel):
    content: str = Field(default="", max_length=200_000)


class ChapterNoteResponse(BaseModel):
    id: str | None = None
    book_id: str
    chapter_id: str
    chapter_title: str | None = None
    content: str = ""
    updated_at: datetime | None = None
