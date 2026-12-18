from typing import Literal, Optional

from pydantic import BaseModel


class ImageActivity(BaseModel):
    action: Literal["favorite", "unfavorite", "view", "clear", "folder", "importFolder"]
    id: str = ""


class FolderCreate(BaseModel):
    name: str
    parentId: Optional[str] = None


class FolderUpdate(BaseModel):
    name: Optional[str] = None
    parentId: Optional[str] = None


class ImageUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    folderId: Optional[str] = None


class ImageBatchMove(BaseModel):
    ids: list[str]
    folderId: str


class ImageBatchDelete(BaseModel):
    ids: list[str]
