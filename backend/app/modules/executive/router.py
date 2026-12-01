"""Inicio del panel del ejecutivo (docs/03 §4.1, docs/04 §6.4).

Tarjetas, «Hoy» y alertas calculadas con SQL sobre la cartera propia.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.deps import require_roles
from app.models.commercial import Activity, Lead, Reservation
from app.models.communication import Notification
from app.models.identity import User
from app.modules.announcements.service import active_for
from app.modules.assignment.service import OPEN_STAGES

router = APIRouter(prefix="/v1/exec", tags=["inicio"])


@router.get("/home")
async def home(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> dict:
    """Resumen del ejecutivo: tarjetas, tareas de hoy y alertas."""
    open_filter = (Lead.executive_id == user.id) & Lead.stage.in_(OPEN_STAGES)

    async def count(*conditions: Any) -> int:
        stmt = select(func.count()).select_from(Lead).where(*conditions)
        return int((await session.execute(stmt)).scalar() or 0)

    activas = await count(open_filter)
    nuevas = await count(open_filter, Lead.stage == "nuevo", Lead.first_contact_at.is_(None))
    propuestas = await count(open_filter, Lead.stage == "propuesta_enviada")
    reservados = await count(Lead.executive_id == user.id, Lead.stage == "reservado")
    vendidos = await count(Lead.executive_id == user.id, Lead.stage == "vendido")
    monto = (await session.execute(
        select(func.coalesce(func.sum(Reservation.total_amount), 0)).where(
            Reservation.executive_id == user.id, Reservation.status == "vendido"
        )
    )).scalar() or 0

    today = datetime.now(UTC)
    end_of_day = today.replace(hour=23, minute=59, second=59)
    hoy = (await session.execute(
        select(Activity)
        .where(
            Activity.user_id == user.id,
            Activity.next_action_at.isnot(None),
            Activity.next_action_at <= end_of_day,
        )
        .order_by(Activity.next_action_at)
        .limit(10)
    )).scalars().all()
    vencidas = (await session.execute(
        select(func.count()).select_from(Activity).where(
            Activity.user_id == user.id,
            Activity.next_action_at.isnot(None),
            Activity.next_action_at < today,
        )
    )).scalar() or 0

    sin_actividad = (await session.execute(
        select(func.count()).select_from(Lead).where(
            open_filter,
            Lead.last_activity_at < today - timedelta(days=7),
        )
    )).scalar() or 0
    por_expirar = (await session.execute(
        select(func.count()).select_from(Notification).where(
            Notification.user_id == user.id,
            Notification.kind == "bloqueo_por_expirar",
            Notification.read_at.is_(None),
        )
    )).scalar() or 0
    sin_leer = (await session.execute(
        select(func.count()).select_from(Notification).where(
            Notification.user_id == user.id, Notification.read_at.is_(None)
        )
    )).scalar() or 0

    return {
        "tarjetas": {
            "oportunidades_activas": activas,
            "nuevas_sin_contactar": nuevas,
            "propuestas_enviadas": propuestas,
            "reservadas": reservados,
            "vendidas": vendidos,
            "monto_vendido": float(monto),
        },
        "hoy": {
            "proximas": [
                {
                    "lead_id": str(a.lead_id),
                    "resumen": a.summary,
                    "para": a.next_action_at.isoformat() if a.next_action_at else None,
                }
                for a in hoy
            ],
            "vencidas": int(vencidas),
        },
        "alertas": {
            "oportunidades_sin_actividad": int(sin_actividad),
            "bloqueos_por_expirar": int(por_expirar),
            "notificaciones_sin_leer": int(sin_leer),
        },
        "comunicados": await active_for(session, user),
    }
