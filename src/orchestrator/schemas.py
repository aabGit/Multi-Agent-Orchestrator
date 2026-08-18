"""Pydantic request bodies. FastAPI returns HTTP 422 when these fail."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class LoginBody(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=6, max_length=128)

    @field_validator("username")
    @classmethod
    def strip_user(cls, value: str) -> str:
        return value.strip()


class MeBody(BaseModel):
    username: str
    role: Literal["admin", "user"]
    env: str = "local"


class ChatRequest(BaseModel):
    question: str = Field(min_length=3, max_length=4000)
    chat_id: str = Field(default="", max_length=32, pattern=r"^[A-Za-z0-9_-]*$")

    @field_validator("question")
    @classmethod
    def strip_question(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("question cannot be blank")
        return text


class SummarizeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=20000)
    chat_id: str = Field(default="", max_length=32, pattern=r"^[A-Za-z0-9_-]*$")


class ChatMessageIn(BaseModel):
    role: Literal["user", "assistant", "system"]
    text: str = Field(min_length=1, max_length=8000)


class HistoryBody(BaseModel):
    chat_id: str = Field(default="", max_length=32)
    title: str = Field(default="", max_length=120)
    messages: list[ChatMessageIn] = Field(default_factory=list, max_length=80)


class ClientLogBody(BaseModel):
    level: Literal["info", "warn", "error"] = "info"
    message: str = Field(min_length=1, max_length=500)
    meta: dict = Field(default_factory=dict)


class RunRequest(BaseModel):
    task: str = Field(min_length=3, max_length=4000)


class FeedbackBody(BaseModel):
    chat_id: str = Field(default="", max_length=32)
    vote: Literal["up", "down"]
    text: str = Field(default="", max_length=400)
