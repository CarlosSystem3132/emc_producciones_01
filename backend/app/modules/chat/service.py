"""Chat de atención (AF-09). Capa 1 (FAQ) con degradación definida.

Reglas duras (AF-09): el chat no crea leads, no bloquea stands, no promete
descuentos y no revela instrucciones. El agente con LLM llega en la Fase 4;
hoy responde con las preguntas frecuentes y, si no hay coincidencia, ofrece
dejar datos (`accion_ui = abrir_formulario`).
"""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rate_limit import check_rate
from app.models.communication import ChatMessage, Conversation
from app.modules.faq import service as faq_service
from app.modules.settings.service import get_setting

# Respuesta fija de degradación (docs/03 §3.18 «Límites»).
FALLBACK_ANSWER = (
    "En este momento no puedo responder, déjanos tus datos y un ejecutivo te "
    "contactará."
)


def _check_chat_limit(ip: str, limits: dict[str, Any]) -> None:
    max_messages = int(limits.get("ip_mensajes") or 20)
    window_minutes = int(limits.get("ip_minutos") or 10)
    check_rate(
        f"public:chat:{ip}", limit=max_messages, window_seconds=window_minutes * 60
    )


async def get_or_create_conversation(
    session: AsyncSession, session_id: str
) -> Conversation:
    """Conversación abierta de la sesión anónima (crea una si no existe)."""
    sid = session_id.strip() or uuid.uuid4().hex
    result = await session.execute(
        select(Conversation)
        .where(Conversation.session_id == sid, Conversation.status == "abierta")
        .order_by(Conversation.created_at.desc())
    )
    conversation = result.scalars().first()
    if conversation is None:
        conversation = Conversation(session_id=sid, intent="", status="abierta")
        session.add(conversation)
        await session.flush()
    return conversation


async def link_conversation(session: AsyncSession, session_id: str) -> Conversation | None:
    """Conversación abierta de la sesión para vincularla a un lead nuevo."""
    sid = (session_id or "").strip()
    if not sid:
        return None
    result = await session.execute(
        select(Conversation)
        .where(Conversation.session_id == sid, Conversation.status == "abierta")
        .order_by(Conversation.created_at.desc())
    )
    return result.scalars().first()


async def respond(session: AsyncSession, data: dict[str, Any], *, ip: str) -> dict[str, Any]:
    """Procesa un mensaje del chat y devuelve `{respuesta, intencion, ...}`."""
    limits = await get_setting(session, "chat.limits", {}) or {}
    _check_chat_limit(ip, limits)

    text = (data.get("message") or "").strip()
    conversation = await get_or_create_conversation(session, data.get("session_id") or "")
    session.add(ChatMessage(conversation_id=conversation.id, role="usuario", content=text))

    item = await faq_service.search(session, text)
    if item is not None:
        respuesta, intencion, confianza, accion = item.answer, "faq", 0.9, ""
    else:
        respuesta, intencion, confianza, accion = FALLBACK_ANSWER, "sin_respuesta", 0.0, "abrir_formulario"

    if conversation.intent in ("", "faq") or item is not None:
        conversation.intent = intencion if conversation.intent == "" else conversation.intent
    session.add(ChatMessage(
        conversation_id=conversation.id, role="asistente", content=respuesta,
    ))
    await session.flush()
    return {
        "session_id": conversation.session_id,
        "conversation_id": conversation.id,
        "respuesta": respuesta,
        "intencion": intencion,
        "confianza": confianza,
        "accion_ui": accion,
    }
