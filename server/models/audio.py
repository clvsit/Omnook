from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator


class AudioPosition(BaseModel):
    time: float = Field(ge=0, allow_inf_nan=False)
    duration: float = Field(gt=0, allow_inf_nan=False)

    @model_validator(mode="after")
    def validate_time(self):
        if self.time > self.duration:
            raise ValueError("播放位置超过音频时长")
        return self


class ListeningUpdate(BaseModel):
    fileName: str = Field(min_length=1)
    favorite: Optional[bool] = None
    resume: Optional[AudioPosition] = None

    @model_validator(mode="after")
    def validate_change(self):
        if self.favorite is None and self.resume is None:
            raise ValueError("缺少收藏或播放进度")
        return self


class ListeningImport(BaseModel):
    favorites: list[str] = Field(default_factory=list)
    progress: dict[str, AudioPosition] = Field(default_factory=dict)


class AudioPlayInfoUpdate(BaseModel):
    fileName: str
    playCount: Optional[int] = None
    listenDuration: Optional[int] = None
    lastPlayed: Optional[str] = None


class AudioMetadataUpdate(BaseModel):
    fileName: str
    title: str
    author: str
    category: str
    tags: list[str]


class AudioCategoryChange(BaseModel):
    action: Literal["create", "rename", "delete"]
    name: str
    newName: str = ""
