"""Esquemas de preguntas frecuentes y conversaciones (docs/03 §3.18)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class FaqIn(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    answer: str = Field(min_length=1, max_length=2000)
    keywords: list[str] = Field(default_factory=list, max_length=20)
    language: str = Field(default="es", max_length=10)
    active: bool = True


class FaqPatch(BaseModel):
    question: str | None = Field(default=None, min_length=3, max_length=300)
    answer: str | None = Field(default=None, min_length=1, max_length=2000)
    keywords: list[str] | None = Field(default=None, max_length=20)
    language: str | None = Field(default=None, max_length=10)
    active: bool | None = None


class FaqOut(BaseModel):
    id: uuid.UUID
    question: str
    answer: str
    keywords: list[str]
    language: str
    active: bool

    model_config = {"from_attributes": True}


class FaqTestIn(BaseModel):
    message: str = Field(min_length=1, max_length=500)


class ChatMessageOut(BaseModel):
    role: str
    content: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationOut(BaseModel):
    id: uuid.UUID
    session_id: str
    lead_id: uuid.UUID | None
    intent: str
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ConversationDetailOut(ConversationOut):
    messages: list[ChatMessageOut] = Field(default_factory=list)
