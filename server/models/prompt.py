from typing import Literal, Optional

from pydantic import BaseModel, Field


class PromptActivity(BaseModel):
    action: Literal["favorite", "unfavorite", "use", "clear"]
    promptId: str = Field(default="", max_length=150)
    variantId: Optional[str] = Field(default=None, max_length=180)
    eventId: Optional[str] = Field(default=None, max_length=100)


class CategoryCreate(BaseModel):
    name: str


class CategoryUpdate(BaseModel):
    name: str


class PromptOrphanCleanup(BaseModel):
    scanId: str = Field(min_length=1, max_length=128)


class TimelineItem(BaseModel):
    id: str = ""
    time: str = ""
    title: str = ""
    content: str = ""


class StoryGraphNode(BaseModel):
    id: str = ""
    promptId: str


class StoryGraphEdge(BaseModel):
    id: str = ""
    source: str
    target: str
    label: str = ""


class StoryGraph(BaseModel):
    nodes: list[StoryGraphNode] = Field(default_factory=list)
    edges: list[StoryGraphEdge] = Field(default_factory=list)


class PromptCreate(BaseModel):
    categoryId: str
    storylineId: Optional[str] = None
    title: str
    description: str = ""
    content: str = ""
    type: Literal["standard", "storyline"] = "standard"
    timeline: list[TimelineItem] = Field(default_factory=list)
    graph: StoryGraph = Field(default_factory=StoryGraph)


class PromptUpdate(BaseModel):
    categoryId: Optional[str] = None
    storylineId: Optional[str] = None
    title: Optional[str] = None
    description: Optional[str] = None
    content: Optional[str] = None
    variantId: Optional[str] = None
    variantName: Optional[str] = None
    type: Optional[Literal["standard", "storyline"]] = None
    timeline: Optional[list[TimelineItem]] = None
    graph: Optional[StoryGraph] = None


class PromptBatchMove(BaseModel):
    promptIds: list[str] = Field(min_length=1)
    categoryId: str


class PromptReorder(BaseModel):
    """故事线内 prompt 排序，orderedIds 为期望的 ID 顺序。"""
    categoryId: str
    storylineId: Optional[str] = None
    orderedIds: list[str]


class GalleryImageMove(BaseModel):
    targetPromptId: str
    targetVariantId: Optional[str] = None


class GalleryImagesMove(GalleryImageMove):
    filenames: list[str]


class VariantCreate(BaseModel):
    sourceVariantId: Optional[str] = None
    name: Optional[str] = None


class VariantReorder(BaseModel):
    orderedIds: list[str]


class GalleryVariantUpdate(BaseModel):
    variantId: Optional[str] = None
