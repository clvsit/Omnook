"""Stable paper topics and strict batch classification contracts."""
from datetime import date as Date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

TOPICS = {
    "agents": "智能体与工具调用",
    "reasoning": "推理与数学",
    "rag": "检索与知识增强",
    "coding": "代码与软件工程",
    "multimodal": "多模态与视觉",
    "generation": "图像、视频与音频生成",
    "training": "训练、微调与推理效率",
    "safety": "评测、安全与对齐",
    "robotics": "机器人与具身智能",
    "applications": "行业应用与 AI for Science",
    "theory": "机器学习理论与方法",
    "other": "其他／待判断",
}
Topic = Literal["agents", "reasoning", "rag", "coding", "multimodal", "generation", "training", "safety", "robotics", "applications", "theory", "other"]
PlainText = Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=180)]


class PaperResult(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str = Field(min_length=1, max_length=100)
    titleZh: PlainText
    takeaway: PlainText
    topics: list[Topic] = Field(min_length=1, max_length=3)

    @field_validator("topics")
    @classmethod
    def unique_topics(cls, topics):
        if len(set(topics)) != len(topics) or ("other" in topics and len(topics) != 1):
            raise ValueError("Duplicate or incompatible topics")
        return topics


class PaperBatchResult(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    items: list[PaperResult] = Field(min_length=1, max_length=8)


class ClassifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    feedId: str = Field(min_length=1, max_length=100)
    limit: int = Field(default=100, ge=1, le=1000, strict=True)
    unreadOnly: bool = Field(default=True, strict=True)
    date: Date | None = None
    consent: bool = Field(default=False, strict=True)
    consentToken: str = Field(default="", max_length=64)
