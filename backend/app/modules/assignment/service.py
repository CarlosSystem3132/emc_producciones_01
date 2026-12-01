"""Asignación equitativa de oportunidades (docs/04 §3, AF-04).

Candidatos: rol ejecutivo, activo, `accepts_assignments` y WhatsApp válido.
Carga = leads abiertos (fuera de `vendido` y `descartado`). Empate: quien
recibió su último lead hace más tiempo. `pg_advisory_xact_lock` serializa las
asignaciones concurrentes. Todo queda en `assignment_history`.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import validation_error
from app.models.commercial import AssignmentHistory, Company, Lead
from app.models.identity import ExecutiveProfile, User
from app.modules.notifications.service import notify_admins

# Clave del candado de asignación (cualquier constante estable sirve).
ASSIGNMENT_LOCK_KEY = 424270

OPEN_STAGES = ("nuevo", "contactado", "interesado", "propuesta_enviada", "negociacion", "reservado")


async def pick_executive(session: AsyncSession) -> User | None:
    """Elige al ejecutivo con menor carga (desempate por último lead más antiguo)."""
    # Candado a nivel de transacción: dos asignaciones simultáneas no eligen al mismo.
    await session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": ASSIGNMENT_LOCK_KEY})

    result = await session.execute(
        select(User, ExecutiveProfile)
        .join(ExecutiveProfile, ExecutiveProfile.user_id == User.id)
        .where(
            User.role == "ejecutivo",
            User.status == "activo",
            ExecutiveProfile.accepts_assignments.is_(True),
            ExecutiveProfile.whatsapp_e164.isnot(None),
            ExecutiveProfile.whatsapp_e164 != "",
        )
    )
    candidates = list(result.all())
    if not candidates:
        return None

    loads: dict[uuid.UUID, int] = {}
    last_lead: dict[uuid.UUID, object] = {}
    for user, _profile in candidates:
        open_count = (await session.execute(
            select(func.count()).select_from(Lead).where(
                Lead.executive_id == user.id, Lead.stage.in_(OPEN_STAGES)
            )
        )).scalar() or 0
        loads[user.id] = open_count
        newest = (await session.execute(
            select(func.max(Lead.created_at)).where(Lead.executive_id == user.id)
        )).scalar()
        last_lead[user.id] = newest

    def sort_key(item: tuple[User, ExecutiveProfile]) -> tuple[int, datetime]:
        user, _ = item
        # Menor carga primero; en empate, último lead más antiguo (None = nunca recibió).
        newest = last_lead[user.id]
        if isinstance(newest, datetime):
            return (loads[user.id], newest)
        # `datetime.min` con zona: las marcas de la base son timezone-aware.
        return (loads[user.id], datetime.min.replace(tzinfo=UTC))

    candidates.sort(key=sort_key)
    return candidates[0][0]


async def assign_lead(
    session: AsyncSession,
    lead: Lead,
    *,
    reason: str = "auto",
    by_user: uuid.UUID | None = None,
) -> User | None:
    """Asigna un lead por equidad y registra el historial. None = sin candidatos."""
    previous = lead.executive_id
    executive = await pick_executive(session)
    if executive is None:
        lead.executive_id = None
        await notify_admins(
            session,
            kind="lead_sin_asignar",
            payload={"lead": lead.code},
            dedup_key=f"lead_sin_asignar:{lead.id}",
        )
        return None

    lead.executive_id = executive.id
    # Regla 8: la empresa sin propietario queda a nombre del ejecutivo asignado.
    company = await session.get(Company, lead.company_id)
    if company is not None and company.owner_executive_id is None:
        company.owner_executive_id = executive.id
    session.add(AssignmentHistory(
        lead_id=lead.id,
        from_executive=previous,
        to_executive=executive.id,
        reason=reason,
        by_user=by_user,
    ))
    await session.flush()
    return executive


async def reassign(
    session: AsyncSession,
    lead: Lead,
    to_executive: uuid.UUID,
    *,
    by_user: uuid.UUID | None,
    reason: str = "manual",
) -> None:
    """Reasigna un lead a un ejecutivo concreto (el administrador decide)."""
    target = await session.get(User, to_executive)
    if target is None or target.role != "ejecutivo" or target.status != "activo":
        raise validation_error({"executive": "El ejecutivo destino no está activo."})
    previous = lead.executive_id
    lead.executive_id = to_executive
    session.add(AssignmentHistory(
        lead_id=lead.id, from_executive=previous, to_executive=to_executive,
        reason=reason, by_user=by_user,
    ))
    await session.flush()


async def redistribute(
    session: AsyncSession, *, by_user: uuid.UUID | None, lead_ids: list[uuid.UUID] | None = None
) -> int:
    """Reparte equitativamente las oportunidades marcadas para reasignación.

    Alcance: leads abiertos de ejecutivos bloqueados o inactivos, o la selección
    explícita del administrador (docs/04 §3.7, §3.9).
    """
    if lead_ids:
        result = await session.execute(select(Lead).where(Lead.id.in_(lead_ids)))
    else:
        result = await session.execute(
            select(Lead)
            .join(User, User.id == Lead.executive_id)
            .where(Lead.stage.in_(OPEN_STAGES), User.status != "activo")
        )
    leads = list(result.scalars().all())
    count = 0
    for lead in leads:
        assigned = await assign_lead(session, lead, reason="reasignacion_masiva", by_user=by_user)
        if assigned is not None:
            count += 1
    return count
