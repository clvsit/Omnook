from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator


class ResumePoint(BaseModel):
    time: float = Field(ge=0, allow_inf_nan=False)
    progress: float = Field(ge=0, le=100, allow_inf_nan=False)


class ViewingUpdate(BaseModel):
    fileName: str = Field(min_length=1)
    favorite: Optional[bool] = None
    resume: Optional[ResumePoint] = None

    @model_validator(mode="after")
    def require_update(self):
        if self.favorite is None and self.resume is None:
            raise ValueError("缺少收藏或播放进度")
        return self


class ViewingImport(BaseModel):
    favorites: list[str] = Field(default_factory=list)
    progress: dict[str, ResumePoint] = Field(default_factory=dict)


class PlayInfoUpdate(BaseModel):
    fileName: str
    playCount: Optional[int] = None
    watchDuration: Optional[int] = None
    lastPlayed: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    displayWidth: Optional[int] = None
    displayHeight: Optional[int] = None
    duration: Optional[float] = None
    aspectRatio: Optional[float] = None
    orientation: Optional[str] = None
    orientationLabel: Optional[str] = None


class Category(BaseModel):
    id: str
    name: str


class CategoryChange(BaseModel):
    revision: str
    action: Literal["create", "rename", "delete", "assign", "import"]
    id: str = ""
    name: str = ""
    files: list[str] = []
    categories: list[Category] = []
    assignments: list[tuple[str, str]] = []


class VideoDetailsUpdate(BaseModel):
    categoryId: Optional[str] = None
    categoryRevision: Optional[str] = None
    fileName: str
    title: Optional[str] = None
    author: Optional[str] = None
    dance: Optional[str] = None
    cast: Optional[str] = None


class NetworkVideoCreate(BaseModel):
    url: str
    title: Optional[str] = None
    author: Optional[str] = None
