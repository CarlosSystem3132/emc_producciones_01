"""Administración de preguntas frecuentes y conversaciones (docs/03 §3.18)."""

import uuid

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.deps import require_roles
from app.core.pagination import paginate
from app.models.communication import ChatMessage, Conversation, FaqItem
from app.models.identity import User
from app.modules.faq import service as faq_service
from app.modules.faq.schemas import (
    ChatMessageOut,
    ConversationDetailOut,
    ConversationOut,
    FaqIn,
    FaqOut,
    FaqPatch,
    FaqTestIn,
)

router = APIRouter(prefix="/v1/admin", tags=["faq y chat"])


@router.get("/faq", response_model=list[FaqOut])
async def list_faq(
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> list[FaqOut]:
    result = await session.execute(select(FaqItem).order_by(FaqItem.question))
    return [FaqOut.model_validate(item) for item in result.scalars().all()]


@router.post("/faq", response_model=FaqOut, status_code=201)
async def create_faq(
    payload: FaqIn,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> FaqOut:
    item = await faq_service.create_item(session, payload.model_dump())
    return FaqOut.model_validate(item)


@router.patch("/faq/{item_id}", response_model=FaqOut)
async def update_faq(
    item_id: uuid.UUID,
    payload: FaqPatch,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> FaqOut:
    item = await faq_service.get_or_404(session, item_id)
    item = await faq_service.update_item(
        session, item, {k: v for k, v in payload.model_dump().items() if v is not None}
    )
    return FaqOut.model_validate(item)


@router.delete("/faq/{item_id}", response_model=FaqOut)
async def deactivate_faq(
    item_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> FaqOut:
    item = await faq_service.get_or_404(session, item_id)
    item = await faq_service.update_item(session, item, {"active": False})
    return FaqOut.model_validate(item)


class FaqTestOut(BaseModel):
    matched: FaqOut | None = None


@router.post("/faq/test", response_model=FaqTestOut)
async def test_faq(
    payload: FaqTestIn,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> FaqTestOut:
    """«Probar»: qué respondería el chat con ese mensaje (sin LLM)."""
    item = await faq_service.search(session, payload.message)
    return FaqTestOut(matched=FaqOut.model_validate(item) if item else None)


class ConversationsPage(BaseModel):
    items: list[ConversationOut]
    next_cursor: str | None = None


@router.get("/conversations", response_model=ConversationsPage)
async def list_conversations(
    cursor: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> ConversationsPage:
    stmt = select(Conversation)
    page = await paginate(
        session, stmt, cursor=cursor, limit=limit,
        ts_column=Conversation.created_at, id_column=Conversation.id,
    )
    return ConversationsPage(
        items=[ConversationOut.model_validate(c) for c in page.items],
        next_cursor=page.next_cursor,
    )


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailOut)
async def conversation_detail(
    conversation_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> ConversationDetailOut:
    conversation = await session.get(Conversation, conversation_id)
    if conversation is None:
        from app.core.errors import not_found

        raise not_found("La conversación no existe.")
    result = await session.execute(
        select(ChatMessage)
        .where(ChatMessage.conversation_id == conversation_id)
        .order_by(ChatMessage.created_at)
    )
    messages = [ChatMessageOut.model_validate(m) for m in result.scalars().all()]
    out = ConversationDetailOut.model_validate(conversation)
    out.messages = messages
    return out
