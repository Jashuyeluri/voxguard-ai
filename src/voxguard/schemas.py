from typing import Literal
import re
from pydantic import BaseModel, ConfigDict, Field, field_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ConversationIn(StrictModel):
    conversation_id: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9._:-]+$")
    transcript: str = Field(max_length=50000)
    agent_id: str = Field(default="unknown", min_length=1, max_length=128)
    occurred_at: str | None = Field(default=None, max_length=64)

    @field_validator("transcript")
    @classmethod
    def transcript_must_be_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("transcript cannot be empty")
        return value


class ReviewIn(StrictModel):
    reviewer: str = Field(min_length=1, max_length=128)
    decision: Literal["confirmed", "dismissed", "needs_follow_up"]
    note: str = Field(default="", max_length=2000)


class LoginIn(StrictModel):
    username: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=256)


class PolicyIn(StrictModel):
    name: str = Field(min_length=1, max_length=128)
    description: str = Field(min_length=1, max_length=1000)
    pattern: str = Field(min_length=1, max_length=500)
    severity: Literal["low", "medium", "high", "critical"]
    enabled: bool = True

    @field_validator("pattern")
    @classmethod
    def validate_pattern(cls, value: str) -> str:
        try:
            re.compile(value)
        except re.error:
            raise ValueError("pattern must be a valid regular expression") from None
        # Avoid the most common catastrophic-backtracking forms in configurable rules.
        if re.search(r"\([^)]*(?:[+*]|\|)[^)]*\)(?:[+*]|\{)", value) or re.search(r"\\[1-9]", value):
            raise ValueError("nested or backtracking-prone regex constructs are not allowed")
        return value
