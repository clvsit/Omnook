from typing import Optional

from pydantic import BaseModel, Field


class ReadingPoint(BaseModel):
    anchor: Optional[float] = Field(default=None, ge=0, allow_inf_nan=False)
    furthestAnchor: Optional[float] = Field(default=None, ge=0, allow_inf_nan=False)
    position: float = Field(ge=0, le=100)
    furthest: float = Field(ge=0, le=100)


class ReadingChange(BaseModel):
    favorites: dict[str, bool] = Field(default_factory=dict)
    progress: dict[str, ReadingPoint] = Field(default_factory=dict)
    recent: list[str] = Field(default_factory=list)
    finished: list[str] = Field(default_factory=list)
    legacy: bool = False


class ArticleCreate(BaseModel):
    title: str
    content: str = ""


class ArticleUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None


class ArticleRename(BaseModel):
    newTitle: str


class LibraryContentUpdate(BaseModel):
    content: str


class LibraryEntryUpdate(BaseModel):
    categoryId: Optional[str] = None
    title: Optional[str] = Field(default=None, min_length=1, max_length=120)
    author: Optional[str] = Field(default=None, max_length=80)


class CategoryCreate(BaseModel):
    name: str


class CategoryRename(BaseModel):
    name: str


class TranslationStart(BaseModel):
    targetLang: Optional[str] = None
    consent: bool = False
    force: bool = False


class TranslationDraftUpdate(BaseModel):
    content: str = Field(max_length=2_000_000)
    targetLang: str = "zh"
    sourceHash: str
    revision: int = Field(default=0, ge=0)
