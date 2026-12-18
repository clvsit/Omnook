"""Strict RSS AI contracts; provider output is always rendered as plain text."""
import re
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

SummaryText = Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=180)]


class SummaryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    force: bool = False
    consent: bool = False
    consentToken: str = Field(default="", max_length=64)


class SummaryResult(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    overview: SummaryText
    keyPoints: list[SummaryText] = Field(min_length=1, max_length=5)
    limitations: list[SummaryText] = Field(max_length=3)

    @field_validator("overview", "keyPoints", "limitations")
    @classmethod
    def no_markup(cls, value):
        for text in value if isinstance(value, list) else [value]:
            if re.search(r"<\s*[!/?a-zA-Z]", text):
                raise ValueError("Markup is not allowed")
        return value
