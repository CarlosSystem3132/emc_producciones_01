"""Oportunidades (leads): creación, actividades, etapas y descarte.

El código del lead es `EMC-00001` (secuencia `lead_code_seq`, migración 0002).
"""

import uuid
from datetime import datetime, timezone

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
    return f"EMC-{int(value):05d}"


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
        last_activity_at=datetime.now(timezone.utc),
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
    now = datetime.now(timezone.utc)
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
    lead.last_activity_at = datetime.now(timezone.utc)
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
