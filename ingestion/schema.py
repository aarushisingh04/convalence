from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ConversationTurn(BaseModel):
    role: Literal["user", "assistant"] = Field(..., description="Restricting roles early keeps downstream flattening logic simple.")
    content: str = Field(..., min_length=1, description="Empty turns are rejected because they add noise to sentiment and embedding jobs.")
    ts: datetime

    @field_validator("content")
    @classmethod
    def strip_content(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("content must not be blank")
        return stripped


class ConversationIn(BaseModel):
    session_id: str = Field(..., min_length=1)
    agent_id: str = Field(..., min_length=1)
    turns: list[ConversationTurn] = Field(..., min_length=1)

    @field_validator("session_id", "agent_id")
    @classmethod
    def non_empty_identity(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("value must not be blank")
        return stripped


class ConversationQueued(BaseModel):
    conversation_id: str
    status: Literal["queued"]
