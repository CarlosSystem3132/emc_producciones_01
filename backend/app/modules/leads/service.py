"""Oportunidades (leads): creación, actividades, etapas y descarte.

El código del lead es `EMC-00001` (secuencia `lead_code_seq`, migración 0002).
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import write_audit
from app.core.errors import conflict, validation_error
from app.models.commercial import Activity, Lead
from app.models.inventory import Stand
from app.modules.stands.service import Actor, record_transition

STAGES = (
    "nuevo", "contactado", "interesado", "propuesta_enviada",
    "negociacion", "reservado", "vendido", "descartado",
)


async def next_lead_code(session: AsyncSession) -> str:
    """Siguiente código correlativo (EMC-00001)."""
    value = (await session.execute(text("SELECT nextval('lead_code_seq')"))).scalar()
    return f"EMC-{int(value or 0):05d}"


async def create_lead(
    session: AsyncSession,
    *,
    company_id: uuid.UUID,
    origin: str,
    contact_id: uuid.UUID | None = None,
    executive_id: uuid.UUID | None = None,
    stage: str = "nuevo",
    message: str = "",
    interest_level: str | None = None,
) -> Lead:
    """Crea una oportunidad con código y última actividad al momento actual."""
    lead = Lead(
        code=await next_lead_code(session),
        company_id=company_id,
        contact_id=contact_id,
        executive_id=executive_id,
        stage=stage,
        origin=origin,
        message=message,
        interest_level=interest_level,
        last_activity_at=datetime.now(UTC),
    )
    session.add(lead)
    await session.flush()
    await write_audit(
        session, action="lead_creado", entity="leads", entity_id=lead.id,
        actor_kind="sistema", diff={"origin": origin, "stage": stage},
    )
    return lead


async def add_activity(
    session: AsyncSession,
    lead: Lead,
    *,
    type: str,
    summary: str,
    user_id: uuid.UUID | None = None,
    next_action_at: datetime | None = None,
    system: bool = False,
) -> Activity:
    """Registra una actividad y refresca `last_activity_at` del lead."""
    now = datetime.now(UTC)
    activity = Activity(
        lead_id=lead.id,
        user_id=None if system else user_id,
        type="sistema" if system else type,
        summary=summary,
        occurred_at=now,
        next_action_at=next_action_at,
    )
    session.add(activity)
    lead.last_activity_at = now
    if next_action_at is not None:
        lead.next_action_at = next_action_at
    await session.flush()
    return activity


async def set_stage(
    session: AsyncSession,
    lead: Lead,
    stage: str,
    *,
    actor_user_id: uuid.UUID | None = None,
    reason: str = "",
) -> None:
    """Cambia la etapa del lead («Descartado» exige motivo; docs/05 §5)."""
    if stage not in STAGES:
        raise validation_error({"stage": "Etapa no válida."})
    if lead.stage == "vendido" and stage != "vendido":
        raise conflict("lead_sold", "Una oportunidad vendida solo cambia al cancelar la venta.")
    if stage == "descartado" and not reason.strip():
        raise validation_error({"reason": "Debes indicar el motivo del descarte."})
    previous = lead.stage
    lead.stage = stage
    lead.last_activity_at = datetime.now(UTC)
    if stage == "descartado":
        lead.discard_reason = reason
    await write_audit(
        session, action="lead_etapa", entity="leads", entity_id=lead.id,
        actor_user_id=actor_user_id,
        diff={"from": previous, "to": stage, "reason": reason},
    )
    await session.flush()


async def discard_lead(
    session: AsyncSession,
    lead: Lead,
    *,
    actor: Actor,
    reason: str,
) -> int:
    """Descarta la oportunidad y libera sus stands reservados o bloqueados.

    Devuelve la cantidad de stands liberados (AF-13 «Liberar»).
    """
    if not reason.strip():
        raise validation_error({"reason": "Debes indicar el motivo."})
    released = 0
    result = await session.execute(
        select(Stand).where(
            Stand.held_by_lead_id == lead.id, Stand.status == "bloqueado_temporal"
        ).with_for_update()
    )
    for stand in result.scalars().all():
        await record_transition(
            session, stand, stand.status, "disponible", actor,
            reason=f"descarte: {reason}", lead_id=lead.id,
        )
        released += 1
    # Los reservados los libera el servicio de reservas (cancela su reserva).
    from app.modules.reservations.service import release_lead_reservations

    released += await release_lead_reservations(
        session, lead, actor=actor, reason=f"descarte: {reason}"
    )
    await set_stage(
        session, lead, "descartado",
        actor_user_id=actor.user_id, reason=reason,
    )
    return released


# --- Línea de tiempo de la ficha (docs/03 §4.4) --------------------------------

async def lead_timeline(
    session: AsyncSession, lead: Lead
) -> list[dict[str, Any]]:
    """Actividades, etapas, documentos, envíos y avisos del sistema de un lead.

    Une las cuatro fuentes que la ficha muestra en «Línea de tiempo»
    (docs/03 §4.4). Devuelve entradas planas ordenadas de la más reciente a la
    más antigua; el orden se resuelve aquí para que la interfaz no tenga que
    mezclar tablas. Cada entrada tiene las claves de `TimelineEntryOut`.
    """
    from app.models.commercial import Activity as ActivityModel
    from app.models.communication import OutboundMessage
    from app.models.documents import Document
    from app.models.inventory import StandEvent

    entries: list[dict[str, Any]] = []

    activities = (await session.execute(
        select(ActivityModel).where(ActivityModel.lead_id == lead.id)
        .order_by(ActivityModel.occurred_at.desc())
    )).scalars().all()
    for a in activities:
        entries.append({
            "id": str(a.id),
            "kind": "etapa" if a.type == "etapa" else "actividad",
            "at": a.occurred_at,
            "title": a.summary.splitlines()[0][:120] if a.summary else a.type,
            "detail": a.summary,
            "actor": "",
        })

    documents = (await session.execute(
        select(Document).where(Document.lead_id == lead.id)
        .order_by(Document.created_at.desc())
    )).scalars().all()
    for d in documents:
        entries.append({
            "id": str(d.id),
            "kind": "documento",
            "at": d.created_at,
            "title": f"Documento {d.code} ({d.kind})",
            "detail": f"Estado: {d.status}",
            "actor": d.created_by_kind,
        })

    messages = (await session.execute(
        select(OutboundMessage).where(OutboundMessage.lead_id == lead.id)
        .order_by(OutboundMessage.scheduled_at.desc())
    )).scalars().all()
    for m in messages:
        entries.append({
            "id": str(m.id),
            "kind": "envio",
            "at": m.sent_at or m.scheduled_at,
            "title": m.subject or f"Envío {m.kind} ({m.channel})",
            "detail": f"Para: {m.to_address} · Estado: {m.status}",
            "actor": "sistema",
        })

    events = (await session.execute(
        select(StandEvent).where(StandEvent.lead_id == lead.id)
        .order_by(StandEvent.created_at.desc())
    )).scalars().all()
    for e in events:
        entries.append({
            "id": str(e.id),
            "kind": "sistema",
            "at": e.created_at,
            "title": f"Stand {e.from_status or '—'} → {e.to_status}",
            "detail": e.reason,
            "actor": e.actor_kind,
        })

    entries.sort(key=lambda row: row["at"] or datetime.min.replace(tzinfo=UTC), reverse=True)
    return entries
