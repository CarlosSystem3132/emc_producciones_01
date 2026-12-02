"""Routers de documentos: asistente «Nuevo documento» y su ciclo (AF-07/AF-08).

- `/v1/admin/documents`: bandeja completa, aprobación y envío (docs/04 §6.3).
- `/v1/exec/documents`: solo su cartera; «Enviar a revisión» y enlaces (§6.4).
- `/v1/public/shared/{id}`: PDF por enlace firmado de 7 días (WhatsApp, AF-08).

Regla dura: un contrato jamás se aprueba ni se envía sin acción humana.
"""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.deps import require_roles
from app.core.errors import forbidden, not_found, validation_error
from app.models.commercial import Company
from app.models.documents import Document
from app.models.identity import User
from app.modules.documents import service as documents_service

admin_router = APIRouter(prefix="/v1/admin/documents", tags=["documentos"])
exec_router = APIRouter(prefix="/v1/exec/documents", tags=["documentos"])
shared_router = APIRouter(prefix="/v1/public/shared", tags=["documentos"])


class DocumentItemIn(BaseModel):
    stand_id: uuid.UUID
    package_id: uuid.UUID | None = None
    discount_pct: Decimal = Field(default=Decimal("0"), ge=0, le=100)
    discount_reason: str = Field(default="", max_length=300)


class DocumentIn(BaseModel):
    template_id: uuid.UUID
    company_id: uuid.UUID
    contact_id: uuid.UUID | None = None
    lead_id: uuid.UUID | None = None
    items: list[DocumentItemIn] = Field(default_factory=list)
    edits: dict[str, str] = Field(default_factory=dict)
    valid_until: datetime | None = None


class DocumentPatch(BaseModel):
    edits: dict[str, str] = Field(default_factory=dict)


class RejectIn(BaseModel):
    comment: str = Field(default="", max_length=1000)


class SendIn(BaseModel):
    to_address: str | None = Field(default=None, max_length=255)
    subject: str | None = Field(default=None, max_length=255)
    body: str | None = Field(default=None, max_length=20000)
    sender_account_id: uuid.UUID | None = None


class VoidIn(BaseModel):
    reason: str = Field(default="", max_length=500)


def _row(document: Document, company_name: str = "") -> dict[str, Any]:
    return {
        "id": document.id,
        "code": document.code,
        "kind": document.kind,
        "status": document.status,
        "company_id": document.company_id,
        "company_name": company_name,
        "lead_id": document.lead_id,
        "created_by": document.created_by,
        "created_by_kind": document.created_by_kind,
        "created_at": document.created_at,
        "approved_at": document.approved_at,
        "sent_at": document.sent_at,
        "valid_until": document.valid_until,
    }


async def _list(
    session: AsyncSession, *, status: str | None, kind: str | None,
    executive_id: uuid.UUID | None, restrict_to: uuid.UUID | None,
) -> list[dict[str, Any]]:
    stmt = (
        select(Document, Company.legal_name)
        .join(Company, Company.id == Document.company_id)
        .order_by(Document.created_at.desc())
    )
    if status:
        stmt = stmt.where(Document.status == status)
    if kind:
        stmt = stmt.where(Document.kind == kind)
    if executive_id is not None:
        stmt = stmt.where(Document.created_by == executive_id)
    if restrict_to is not None:
        stmt = stmt.where(Company.owner_executive_id == restrict_to)
    rows = (await session.execute(stmt)).all()
    return [_row(document, name) for document, name in rows]


async def _get_owned(
    session: AsyncSession, document_id: uuid.UUID, user: User
) -> Document:
    document = await session.get(Document, document_id)
    if document is None:
        raise not_found("El documento no existe.")
    if user.role == "ejecutivo":
        company = await session.get(Company, document.company_id)
        if company is None or company.owner_executive_id != user.id:
            raise forbidden("El documento no está en tu cartera.")
    return document


async def _build_draft(
    session: AsyncSession, user: User, data: DocumentIn
) -> tuple[dict[str, Any], Any, Any]:
    """Resuelve plantilla + objetivos + items del asistente (sin persistir)."""
    from app.models.documents import Template

    template = await session.get(Template, data.template_id)
    if template is None:
        raise not_found("La plantilla no existe.")
    company, contact, lead, executive = await documents_service.load_wizard_targets(
        session, user=user, company_id=data.company_id,
        contact_id=data.contact_id, lead_id=data.lead_id,
    )
    items = None
    calc = None
    if data.items:
        items, calc = await documents_service.resolve_items(
            session, user=user, items_data=[i.model_dump() for i in data.items]
        )
    return {
        "template": template, "company": company, "contact": contact,
        "lead": lead, "executive": executive,
    }, items, calc


async def _create(
    session: AsyncSession, user: User, data: DocumentIn
) -> Document:
    draft, items, calc = await _build_draft(session, user, data)
    return await documents_service.create_document(
        session, user=user, company=draft["company"], contact=draft["contact"],
        template=draft["template"], lead=draft["lead"], executive=draft["executive"],
        items=items, calc=calc, edits=dict(data.edits), valid_until=data.valid_until,
    )


async def _send(
    session: AsyncSession, user: User, document: Document, data: SendIn
) -> dict[str, Any]:
    from app.core.errors import conflict

    if document.kind == "contrato" and user.role != "admin":
        raise conflict("contract_send_forbidden", "Los contratos solo los envía el administrador.")
    snapshot = dict(document.data_snapshot or {})
    to_address = (data.to_address or snapshot.get("contacto", {}).get("correo") or "").strip()
    if not to_address:
        raise validation_error({"to_address": "Falta el correo del destinatario."})
    message = await documents_service.send_document_email(
        session, document, to_address=to_address,
        subject=data.subject or "", body=data.body,
        sender_account_id=data.sender_account_id, by_user=user,
    )
    if message is None:
        raise conflict("recipient_excluded", "El destinatario está en la lista de exclusión o la empresa no acepta correos.")
    await session.commit()
    from app.core.webhooks import fire_webhook

    fire_webhook("outbound-ready", {"count": 1})
    return {"message_id": message.id, "status": message.status, "to": to_address}


async def _download(session: AsyncSession, document: Document) -> Response:
    if document.kind == "constancia":
        pdf = await documents_service.render_constancia_pdf(session, document)
    else:
        pdf = await documents_service.render_wizard_pdf(session, document)
    return Response(
        content=pdf, media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{document.code}.pdf"'},
    )


# --- Administrador -----------------------------------------------------------


@admin_router.get("")
async def admin_list(
    status: str | None = None,
    kind: str | None = None,
    executive_id: uuid.UUID | None = None,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> list[dict[str, Any]]:
    return await _list(
        session, status=status, kind=kind, executive_id=executive_id, restrict_to=None
    )


@admin_router.post("", status_code=201)
async def admin_create(
    data: DocumentIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    document = await _create(session, user, data)
    await session.commit()
    return _row(document)


@admin_router.post("/preview")
async def admin_preview(
    data: DocumentIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> Response:
    """Vista previa del PDF con datos reales sin guardar (§3.14.1 paso 5)."""
    draft, items, calc = await _build_draft(session, user, data)
    template = draft["template"]
    from app.modules.documents.blocks import apply_edits, validate_body

    if template.current_version_id is None:
        raise validation_error({"template": "La plantilla no tiene versión publicada."})
    version = await documents_service.get_template_version_or_404(
        session, template.current_version_id
    )
    body = apply_edits(list(version.body or []), dict(data.edits))
    validate_body(body, kind=template.kind)
    issued_at = datetime.now().astimezone()
    snapshot = await documents_service.build_wizard_snapshot(
        session, kind=template.kind, company=draft["company"], contact=draft["contact"],
        executive=draft["executive"], items=items, calc=calc,
        issued_at=issued_at, code="PREV-00000", valid_until=data.valid_until,
    )
    probe = Document(
        kind=template.kind, company_id=draft["company"].id,
        template_version_id=version.id, status="borrador", code="PREV-00000",
    )
    pdf = await documents_service.render_wizard_pdf(
        session, probe, body=body, snapshot=snapshot
    )
    return Response(content=pdf, media_type="application/pdf")


@admin_router.patch("/{document_id}")
async def admin_edit(
    document_id: uuid.UUID,
    data: DocumentPatch,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    document = await _get_owned(session, document_id, user)
    document = await documents_service.edit_document(
        session, document, dict(data.edits), by_user=user.id
    )
    await session.commit()
    return _row(document)


@admin_router.post("/{document_id}/approve")
async def admin_approve(
    document_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    document = await _get_owned(session, document_id, user)
    document = await documents_service.decide_document(
        session, document, approve=True, by_user=user.id
    )
    await session.commit()
    return _row(document)


@admin_router.post("/{document_id}/reject")
async def admin_reject(
    document_id: uuid.UUID,
    data: RejectIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    document = await _get_owned(session, document_id, user)
    document = await documents_service.decide_document(
        session, document, approve=False, by_user=user.id, comment=data.comment
    )
    await session.commit()
    return _row(document)


@admin_router.post("/{document_id}/send")
async def admin_send(
    document_id: uuid.UUID,
    data: SendIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    document = await _get_owned(session, document_id, user)
    return await _send(session, user, document, data)


@admin_router.post("/{document_id}/void")
async def admin_void(
    document_id: uuid.UUID,
    data: VoidIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    document = await _get_owned(session, document_id, user)
    document = await documents_service.void_document(
        session, document, by_user=user.id, reason=data.reason
    )
    await session.commit()
    return _row(document)


@admin_router.get("/{document_id}/download")
async def admin_download(
    document_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> Response:
    document = await _get_owned(session, document_id, user)
    return await _download(session, document)


# --- Ejecutivo ---------------------------------------------------------------


@exec_router.get("")
async def exec_list(
    status: str | None = None,
    kind: str | None = None,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> list[dict[str, Any]]:
    return await _list(
        session, status=status, kind=kind, executive_id=None, restrict_to=user.id
    )


@exec_router.post("", status_code=201)
async def exec_create(
    data: DocumentIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> dict[str, Any]:
    document = await _create(session, user, data)
    await session.commit()
    return _row(document)


@exec_router.post("/preview")
async def exec_preview(
    data: DocumentIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> Response:
    return await admin_preview(data, session, user)


@exec_router.patch("/{document_id}")
async def exec_edit(
    document_id: uuid.UUID,
    data: DocumentPatch,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> dict[str, Any]:
    document = await _get_owned(session, document_id, user)
    document = await documents_service.edit_document(
        session, document, dict(data.edits), by_user=user.id
    )
    await session.commit()
    return _row(document)


@exec_router.post("/{document_id}/submit")
async def exec_submit(
    document_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> dict[str, Any]:
    document = await _get_owned(session, document_id, user)
    document = await documents_service.submit_document(
        session, document, by_user=user.id
    )
    await session.commit()
    return _row(document)


@exec_router.post("/{document_id}/send")
async def exec_send(
    document_id: uuid.UUID,
    data: SendIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> dict[str, Any]:
    document = await _get_owned(session, document_id, user)
    return await _send(session, user, document, data)


@exec_router.get("/{document_id}/download")
async def exec_download(
    document_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> Response:
    document = await _get_owned(session, document_id, user)
    return await _download(session, document)


@exec_router.get("/{document_id}/share-link")
async def exec_share_link(
    document_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> dict[str, str]:
    """Enlace firmado de 7 días + texto sugerido para WhatsApp (AF-08)."""
    document = await _get_owned(session, document_id, user)
    if document.status != "aprobado":
        raise validation_error({"status": "Solo se comparten documentos Aprobados."})
    token = documents_service.sign_share_token(document.id)
    settings = documents_service.get_settings()
    base = (settings.public_site_url or settings.api_url or "").rstrip("/")
    url = f"{base}/v1/public/shared/{document.id}?token={token}"
    snapshot = dict(document.data_snapshot or {})
    contact_name = snapshot.get("contacto", {}).get("nombre", "")
    text = f"Hola {contact_name}, le comparto el documento {document.code}: {url}"
    return {"url": url, "text": text, "expires_in_days": "7"}


# --- Compartido (público, enlace firmado) ------------------------------------


@shared_router.get("/{document_id}")
async def shared_download(
    document_id: uuid.UUID,
    token: str = Query(...),
    session: AsyncSession = Depends(get_session),
) -> Response:
    verified = documents_service.verify_document_token(token)
    if verified != document_id:
        raise not_found("El enlace no es válido.")
    document = await session.get(Document, document_id)
    if document is None:
        raise not_found("El documento no existe.")
    return await _download(session, document)
