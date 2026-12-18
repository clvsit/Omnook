from typing import Any, Literal

from pydantic import BaseModel, Field


class BookmarkStateUpdate(BaseModel):
    baseVersion: str | None = None
    folders: list[dict[str, Any]] = Field(default_factory=list)
    bookmarks: list[dict[str, Any]] = Field(default_factory=list)
    tags: list[dict[str, Any]] = Field(default_factory=list)
    lastView: str = "__all__"
    quickLinksMigrated: bool = False


class BookmarkActivity(BaseModel):
    action: Literal["visit", "clear", "view"]
    id: str = ""
