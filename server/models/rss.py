from typing import Optional

from pydantic import BaseModel, Field


class RssFeedCreate(BaseModel):
    name: str = ""
    url: str
    category: str = "未分类"
    refreshIntervalMinutes: int = Field(default=30, ge=15, le=10080)


class RssFeedUpdate(BaseModel):
    name: Optional[str] = None
    url: Optional[str] = None
    category: Optional[str] = None
    enabled: Optional[bool] = None
    refreshIntervalMinutes: Optional[int] = Field(default=None, ge=15, le=10080)


class RssDiscoverRequest(BaseModel):
    url: str


class RssItemUpdate(BaseModel):
    opened: bool = False
    isRead: Optional[bool] = None
    isFavorite: Optional[bool] = None
    readLater: Optional[bool] = None
    archived: Optional[bool] = None


class RssBatchUpdate(RssItemUpdate):
    ids: list[str] = Field(default_factory=list, max_length=1000)


class RssOpmlImport(BaseModel):
    xml: str = Field(..., min_length=1, max_length=2_000_000)


class RssCategoryCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=40)


class RssCategoryRename(BaseModel):
    oldName: str = Field(..., min_length=1, max_length=40)
    newName: str = Field(..., min_length=1, max_length=40)


class RssCategoryMerge(BaseModel):
    source: str = Field(..., min_length=1, max_length=40)
    target: str = Field(..., min_length=1, max_length=40)


class RssCategoryDelete(BaseModel):
    name: str = Field(..., min_length=1, max_length=40)
    reassignTo: str = Field(default="未分类", min_length=1, max_length=40)
