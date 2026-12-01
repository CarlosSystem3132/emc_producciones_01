"""Cola de envíos (`outbound_messages`) y lista de exclusión (AF-15).

La API SOLO arma mensajes y los deja `en_cola`; el envío lo hace n8n
(AGENTS.md regla 4). Toda inserción consulta `do_not_contact` y
`suppression_list`; la clave de idempotencia impide duplicados.
"""

import uuid
from datetime import datetime
from typing import cast

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.commercial import Company, SuppressionList
from app.models.communication import OutboundMessage

# Tipos de mensaje detenidos por `do_not_contact` (docs/04 §1.7, AF-15).
PROTECTED_KINDS = ("invitacion", "nutricion")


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
    company_id: uuid.UUID,
    to_address: str,
    idempotency_key: str,
    subject: str = "",
    body: str = "",
    channel: str = "correo",
    contact_id: uuid.UUID | None = None,
    lead_id: uuid.UUID | None = None,
    sender_account_id: uuid.UUID | None = None,
    reply_to: str | None = None,
    scheduled_at: datetime | None = None,
) -> OutboundMessage | None:
    """Encola un mensaje. Devuelve None si se omite (exclusión) o ya existía.

    Regla dura (docs/04 §1.7): las empresas con `do_not_contact` no reciben
    `invitacion` ni `nutricion`. La base lo vuelve a impedir con un disparador.
    """
    company = await session.get(Company, company_id)
    if company is None:
        return None
    if company.do_not_contact and kind in PROTECTED_KINDS:
        return None
    if await is_suppressed(session, email=to_address, phone=to_address):
        return None

    values = {
        "channel": channel, "company_id": company_id, "contact_id": contact_id,
        "lead_id": lead_id, "kind": kind, "to_address": to_address,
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
