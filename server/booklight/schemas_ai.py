from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class AIStatusResponse(BaseModel):
    provider: str
    available: bool
    authenticated: bool | None = None
    model: str | None = None
    message: str


class AskBookRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    session_id: str | None = None
    chapter_id: str | None = None
    paragraph_id: str | None = None
    selected_text: str | None = Field(default=None, max_length=8000)
    spoiler_mode: bool = False

    @field_validator("question")
    @classmethod
    def normalize_question(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("question must not be blank")
        return value


class AICitationResponse(BaseModel):
    paragraph_id: str
    chapter_id: str
    chapter_title: str
    quote: str


class AIMessageResponse(BaseModel):
    id: str
    role: Literal["user", "assistant"]
    content: str
    model: str | None
    created_at: datetime
    citations: list[AICitationResponse] = Field(default_factory=list)
    cached: bool = False


class AIConversationResponse(BaseModel):
    session_id: str | None
    book_id: str
    chapter_id: str | None = None
    messages: list[AIMessageResponse]


class AskBookResponse(BaseModel):
    session_id: str
    user_message: AIMessageResponse
    assistant_message: AIMessageResponse
    cached: bool

