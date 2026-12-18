from typing import Literal

from pydantic import BaseModel, Field


class ComicPosition(BaseModel):
    pageId: str = Field(min_length=1, max_length=80)
    offset: float = Field(default=0, ge=0, le=1)
    layout: Literal["scroll", "single"] = "scroll"
    clean: bool = False
    showText: bool = False


class ComicReadingChange(BaseModel):
    favorites: dict[str, bool] = Field(default_factory=dict)
    positions: dict[str, ComicPosition] = Field(default_factory=dict)
    legacy: bool = False


class ComicText(BaseModel):
    id: str = Field(min_length=1, max_length=80)
    text: str = Field(max_length=5000)
    kind: Literal["dialogue", "narration", "effect", "other"] = "dialogue"
    recognizedText: str | None = Field(default=None, max_length=5000)
    confidence: float | None = Field(default=None, ge=0, le=1)
    polygons: list[list[tuple[float, float]]] = Field(default_factory=list, max_length=100)
    sourceImageId: str | None = None
    sourceVersion: str | None = None


class ComicPage(BaseModel):
    id: str = Field(min_length=1, max_length=80)
    originalId: str = Field(min_length=1, max_length=80)
    cleanId: str | None = Field(default=None, max_length=80)
    blocks: list[ComicText] = Field(default_factory=list, max_length=500)


class ComicWrite(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    pages: list[ComicPage] = Field(min_length=1, max_length=1000)
    revision: int | None = Field(default=None, ge=1)


class ComicOCR(BaseModel):
    imageId: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")
    language: Literal["ch", "chinese_cht", "japan", "en"] = "ch"
    order: Literal["ltr", "rtl"] = "ltr"
