"""Cola de envíos (`outbound_messages`) y lista de exclusión (AF-15).

La API SOLO arma mensajes y los deja `en_cola`; el envío lo hace n8n
(AGENTS.md regla 4). Toda inserción consulta `do_not_contact` y
`suppression_list`; la clave de idempotencia impide duplicados.
"""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, cast

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import conflict
from app.models.commercial import Company, SuppressionList
from app.models.communication import OutboundMessage
from app.models.identity import SenderAccount

# Tipos de mensaje detenidos por `do_not_contact` (docs/04 §1.7, AF-15).
PROTECTED_KINDS = ("invitacion", "nutricion")

# Reintentos del despacho (AF-06 paso 4): retroceso 5, 15 y 45 minutos.
RETRY_BACKOFF_MINUTES = (5, 15, 45)
MAX_ATTEMPTS = 3
# Un mensaje `enviando` sin resultado tras 10 minutos vuelve a la cola (AF-06 paso 6).
CLAIM_TTL_MINUTES = 10


def _domain_of(email: str) -> str:
    return email.split("@", 1)[1].lower() if "@" in email else ""


async def is_suppressed(
    session: AsyncSession, *, email: str | None = None, phone: str | None = None
) -> bool:
    """True si el correo, su dominio o el teléfono están en la lista de exclusión."""
    checks = []
    if email:
        email = email.strip().lower()
        checks.append(SuppressionList.value == email)
        domain = _domain_of(email)
        if domain:
            checks.append(
                (SuppressionList.kind == "dominio") & (SuppressionList.value == domain)
            )
    if phone:
        checks.append(SuppressionList.value == phone.strip())
    if not checks:
        return False
    condition = checks[0]
    for extra in checks[1:]:
        condition = condition | extra
    result = await session.execute(
        select(SuppressionList.id).where(condition).limit(1)
    )
    return result.scalar_one_or_none() is not None


async def queue_message(
    session: AsyncSession,
    *,
    kind: str,
    to_address: str,
    idempotency_key: str,
    company_id: uuid.UUID | None = None,
    subject: str = "",
    body: str = "",
    channel: str = "correo",
    contact_id: uuid.UUID | None = None,
    lead_id: uuid.UUID | None = None,
    document_id: uuid.UUID | None = None,
    sender_account_id: uuid.UUID | None = None,
    reply_to: str | None = None,
    scheduled_at: datetime | None = None,
) -> OutboundMessage | None:
    """Encola un mensaje. Devuelve None si se omite (exclusión) o ya existía.

    Regla dura (docs/04 §1.7): las empresas con `do_not_contact` no reciben
    `invitacion` ni `nutricion`. La base lo vuelve a impedir con un disparador.
    Los mensajes internos (`company_id=None`) solo consultan la exclusión.
    """
    if company_id is not None:
        company = await session.get(Company, company_id)
        if company is None:
            return None
        if company.do_not_contact and kind in PROTECTED_KINDS:
            return None
    if await is_suppressed(session, email=to_address, phone=to_address):
        return None

    values: dict[str, Any] = {
        "channel": channel, "company_id": company_id, "contact_id": contact_id,
        "lead_id": lead_id, "document_id": document_id, "kind": kind,
        "to_address": to_address,
        "subject": subject, "body": body, "reply_to": reply_to,
        "sender_account_id": sender_account_id, "idempotency_key": idempotency_key,
    }
    if scheduled_at is not None:
        values["scheduled_at"] = scheduled_at
    stmt = (
        pg_insert(OutboundMessage)
        .values(**values)
        .on_conflict_do_nothing(index_elements=["idempotency_key"])
        .returning(OutboundMessage)
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def cancel_pending(
    session: AsyncSession,
    *,
    company_id: uuid.UUID | None = None,
    kinds: tuple[str, ...] = PROTECTED_KINDS,
) -> int:
    """Cancela los envíos en cola de una empresa (al marcar No contactar, AF-15)."""
    stmt = (
        update(OutboundMessage)
        .where(
            OutboundMessage.status == "en_cola",
            OutboundMessage.kind.in_(kinds),
        )
        .values(status="cancelado")
    )
    if company_id is not None:
        stmt = stmt.where(OutboundMessage.company_id == company_id)
    result = await session.execute(stmt)
    return cast(CursorResult, result).rowcount or 0


async def mark_suppressed(
    session: AsyncSession,
    *,
    kind: str,
    value: str,
    reason: str = "",
    source: str = "manual",
    created_by: uuid.UUID | None = None,
) -> bool:
    """Agrega a la lista de exclusión si no existía. Devuelve True si se agregó."""
    value = value.strip().lower() if kind != "telefono" else value.strip()
    existing = await session.execute(
        select(SuppressionList.id).where(
            SuppressionList.kind == kind, SuppressionList.value == value
        )
    )
    if existing.scalar_one_or_none() is not None:
        return False
    session.add(SuppressionList(
        kind=kind, value=value, reason=reason, source=source, created_by=created_by,
    ))
    await session.flush()
    return True


async def remove_suppressed(session: AsyncSession, entry_id: uuid.UUID) -> bool:
    """Quita una entrada de la lista (solo administrador; queda auditado)."""
    result = await session.execute(
        delete(SuppressionList).where(SuppressionList.id == entry_id)
    )
    return bool(cast(CursorResult, result).rowcount)


# --- Despacho por n8n (`dispatch_outbound`, AF-06/AF-08) ----------------------

async def requeue_stale(session: AsyncSession) -> int:
    """Devuelve a `en_cola` los mensajes `enviando` sin resultado (AF-06 paso 6)."""
    cutoff = datetime.now(UTC) - timedelta(minutes=CLAIM_TTL_MINUTES)
    result = await session.execute(
        update(OutboundMessage)
        .where(OutboundMessage.status == "enviando", OutboundMessage.claimed_at <= cutoff)
        .values(status="en_cola", claim_token=None, claimed_at=None)
    )
    return cast(CursorResult, result).rowcount or 0


async def _sent_today(session: AsyncSession, sender_id: uuid.UUID) -> int:
    """Mensajes enviados en las últimas 24 h con la cuenta (tope diario)."""
    since = datetime.now(UTC) - timedelta(hours=24)
    return int((await session.execute(
        select(func.count()).select_from(OutboundMessage).where(
            OutboundMessage.sender_account_id == sender_id,
            OutboundMessage.status == "enviado",
            OutboundMessage.sent_at >= since,
        )
    )).scalar() or 0)


async def _pick_sender(session: AsyncSession) -> SenderAccount | None:
    """Cuenta de envío activa con cupo diario disponible (AF-06)."""
    result = await session.execute(
        select(SenderAccount).where(SenderAccount.status == "activa").order_by(SenderAccount.created_at)
    )
    for account in result.scalars().all():
        if account.daily_cap and await _sent_today(session, account.id) >= account.daily_cap:
            continue
        return account
    return None


async def claim_messages(session: AsyncSession, *, limit: int = 10) -> list[dict]:
    """Reclama mensajes `en_cola` para n8n (AF-06, `FOR UPDATE SKIP LOCKED`).

    Antes de entregar cada mensaje se vuelve a comprobar la exclusión y el
    `do_not_contact` (AF-15): los que no pasan quedan `omitido`/`cancelado`.
    Sin cuenta de envío con cupo no se reclama nada (el mensaje espera).
    """
    await requeue_stale(session)
    now = datetime.now(UTC)
    sender = await _pick_sender(session)
    if sender is None:
        return []

    result = await session.execute(
        select(OutboundMessage)
        .where(OutboundMessage.status == "en_cola", OutboundMessage.scheduled_at <= now)
        .order_by(OutboundMessage.scheduled_at)
        .with_for_update(skip_locked=True)
        .limit(max(1, min(limit, 50)))
    )
    claimed: list[dict] = []
    for message in result.scalars().all():
        company = (
            await session.get(Company, message.company_id)
            if message.company_id is not None else None
        )
        if company is not None and company.do_not_contact and message.kind in PROTECTED_KINDS:
            message.status = "cancelado"
            continue
        if await is_suppressed(session, email=message.to_address, phone=message.to_address):
            message.status = "omitido"
            continue
        message.status = "enviando"
        message.claim_token = uuid.uuid4()
        message.claimed_at = now
        message.attempts += 1
        message.sender_account_id = sender.id
        claimed.append({
            "id": str(message.id),
            "claim_token": str(message.claim_token),
            "to": message.to_address,
            "subject": message.subject,
            "body": message.body,
            "reply_to": message.reply_to,
            "sender": {"email": sender.email, "n8n_credential": sender.n8n_credential},
            "document_id": str(message.document_id) if message.document_id else None,
        })
    await session.flush()
    return claimed


async def report_result(
    session: AsyncSession,
    message: OutboundMessage,
    *,
    claim_token: str,
    status: str,
    error: str = "",
) -> dict:
    """Registra el resultado del envío informado por n8n (AF-06 paso 4).

    Éxito: `enviado` y efectos (documento → Enviado; invitación → lead
    Contactado). Fallo: reprograma con retroceso hasta 3 intentos y luego
    `fallido`. Devuelve `{status, next_attempt_at}`.
    """
    if message.status != "enviando" or str(message.claim_token) != claim_token:
        raise conflict("claim_invalid", "El mensaje no está reclamado por ese token.")
    now = datetime.now(UTC)
    if status == "enviado":
        message.status = "enviado"
        message.sent_at = now
        message.error = ""
        message.claim_token = None
        await _apply_send_effects(session, message)
        return {"status": "enviado", "next_attempt_at": None}

    message.error = error or "Envío fallido."
    if message.attempts >= MAX_ATTEMPTS:
        message.status = "fallido"
        message.claim_token = None
        return {"status": "fallido", "next_attempt_at": None}
    backoff = RETRY_BACKOFF_MINUTES[min(message.attempts, len(RETRY_BACKOFF_MINUTES)) - 1]
    message.status = "en_cola"
    message.claim_token = None
    message.claimed_at = None
    message.scheduled_at = now + timedelta(minutes=backoff)
    return {"status": "en_cola", "next_attempt_at": message.scheduled_at.isoformat()}


async def _apply_send_effects(session: AsyncSession, message: OutboundMessage) -> None:
    """Efectos de un envío exitoso: documento Enviado y lead Contactado (invitación)."""
    if message.document_id is not None:
        from app.models.documents import Document

        document = await session.get(Document, message.document_id)
        if document is not None and document.status not in ("anulado", "enviado"):
            document.status = "enviado"
            document.sent_at = datetime.now(UTC)
    if message.kind == "invitacion" and message.lead_id is not None:
        from app.models.commercial import Lead

        lead = await session.get(Lead, message.lead_id)
        if lead is not None and lead.stage == "nuevo":
            lead.stage = "contactado"
            lead.last_activity_at = datetime.now(UTC)
