"""Rutas públicas (`/v1/public/*`, docs/04 §6.1).

Protección: Turnstile, honeypot y límite de tasa por IP y correo (docs/04 §8).
Errores de negocio en `application/problem+json` con `code` estable; nunca se
muestran errores técnicos al usuario público (docs/03 §0.2).
"""

import uuid

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.errors import not_found
from app.models.commercial import Lead
from app.models.documents import Document
from app.modules.documents.service import render_constancia_pdf, verify_document_token
from app.modules.public import service as public_service
from app.modules.public.schemas import (
    ChatIn,
    ChatOut,
    RequestIn,
    RequestOut,
    ShortLeadIn,
    ShortLeadOut,
)

router = APIRouter(prefix="/v1/public", tags=["público"])


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


# --- Plano, paquetes y evento -------------------------------------------------

@router.get("/stands")
async def list_stands(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> Response:
    """Estado básico de cada stand, con ETag (docs/02 §1.3)."""
    payload = await public_service.public_stands(session)
    etag = public_service.stands_etag(payload)
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers={"ETag": etag})
    return Response(
        content=_json(payload), media_type="application/json",
        headers={"ETag": etag, "Cache-Control": "public, max-age=5"},
    )


@router.get("/packages")
async def list_packages(session: AsyncSession = Depends(get_session)) -> list[dict]:
    return await public_service.public_packages(session)


@router.get("/event")
async def get_event(session: AsyncSession = Depends(get_session)) -> dict:
    return await public_service.public_event(session)


@router.get("/rubros")
async def list_public_rubros(session: AsyncSession = Depends(get_session)) -> list[dict]:
    """Rubros activos para el selector del formulario (docs/03 §1.2).

    Solo lectura y solo activos: el alta/baja de rubros queda en
    `/v1/admin/settings/rubros`.
    """
    return await public_service.public_rubros(session)


# --- AF-01: solicitud con bloqueo ---------------------------------------------

@router.post("/requests", response_model=RequestOut, status_code=201)
async def create_request(
    payload: RequestIn,
    request: Request,
    session: AsyncSession = Depends(get_session),
    idempotency_key: str = Header(default="", alias="Idempotency-Key"),
) -> RequestOut:
    """Formulario público: crea empresa/contacto/lead, bloquea y responde 201."""
    key = idempotency_key.strip() or str(uuid.uuid4())
    response, webhooks = await public_service.create_web_request(
        session, payload.model_dump(), idempotency_key=key, ip=_client_ip(request)
    )
    # Confirma ANTES de avisar a n8n (docs/02 §2): los webhooks nunca son la
    # fuente de verdad y una pérdida la cubre el siguiente barrido programado.
    await session.commit()
    if webhooks.get("webhooks"):
        from app.core.webhooks import fire_webhook

        fire_webhook("hold-created", webhooks["hold-created"])
        fire_webhook("outbound-ready", webhooks["outbound-ready"])
    return RequestOut.model_validate(response)


@router.get("/requests/{code}/constancia")
async def download_constancia(
    code: str,
    token: str = Query(...),
    session: AsyncSession = Depends(get_session),
) -> Response:
    """PDF de la constancia por URL firmada con vencimiento (docs/04 §6.1)."""
    document_id = verify_document_token(token)
    lead = (await session.execute(select(Lead).where(Lead.code == code))).scalar_one_or_none()
    if lead is None:
        raise not_found("La solicitud no existe.")
    document = (await session.execute(
        select(Document).where(
            Document.id == document_id,
            Document.lead_id == lead.id,
            Document.kind == "constancia",
        )
    )).scalar_one_or_none()
    if document is None:
        raise not_found("El enlace no es válido o ha vencido.")
    pdf = await render_constancia_pdf(session, document)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{document.code}.pdf"'},
    )


# --- AF-03: botón de WhatsApp --------------------------------------------------

@router.post("/whatsapp-leads", response_model=ShortLeadOut, status_code=201)
async def whatsapp_lead(
    payload: ShortLeadIn,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> ShortLeadOut:
    """Formulario corto: registra el lead y devuelve el enlace `wa.me`."""
    response = await public_service.create_short_lead(
        session, payload.model_dump(), origin="whatsapp", ip=_client_ip(request)
    )
    return ShortLeadOut.model_validate(response)


# --- AF-09: chat con preguntas frecuentes ---------------------------------------

@router.post("/chat", response_model=ChatOut)
async def chat(
    payload: ChatIn,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> ChatOut:
    """Mensaje del chat: capa 1 (FAQ) con degradación definida (AF-09)."""
    from app.modules.chat import service as chat_service

    result = await chat_service.respond(
        session, payload.model_dump(), ip=_client_ip(request)
    )
    return ChatOut.model_validate(result)


@router.post("/chat/lead", response_model=ShortLeadOut, status_code=201)
async def chat_lead(
    payload: ShortLeadIn,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> ShortLeadOut:
    """Datos confirmados desde el chat: crea el lead y vincula la conversación."""
    from app.modules.chat import service as chat_service

    data = payload.model_dump()
    conversation = await chat_service.link_conversation(session, data.pop("session_id", ""))
    response = await public_service.create_short_lead(
        session, data, origin="chat", ip=_client_ip(request), conversation=conversation
    )
    return ShortLeadOut.model_validate(response)


def _json(payload: object) -> str:
    import json

    return json.dumps(payload, ensure_ascii=False, default=str)
