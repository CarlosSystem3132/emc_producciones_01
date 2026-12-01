"""Notificaciones de panel con deduplicación por clave (AF-12: una alerta por condición)."""

import uuid

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.communication import Notification
from app.models.identity import User


async def notify(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    kind: str,
    payload: dict | None = None,
    channel: str = "panel",
    dedup_key: str | None = None,
) -> Notification | None:
    """Crea una notificación. Devuelve None si `dedup_key` ya existía (idempotente)."""
    stmt = (
        pg_insert(Notification)
        .values(
            user_id=user_id, kind=kind, payload=payload or {},
            channel=channel, dedup_key=dedup_key,
        )
        .on_conflict_do_nothing(index_elements=["dedup_key"])
        .returning(Notification)
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def notify_admins(
    session: AsyncSession,
    *,
    kind: str,
    payload: dict | None = None,
    dedup_key: str | None = None,
    channel: str = "panel",
) -> int:
    """Notifica a todos los administradores activos (alertas de sistema, AF-12)."""
    result = await session.execute(
        select(User).where(User.role == "admin", User.status == "activo")
    )
    count = 0
    for admin in result.scalars().all():
        # Clave por destinatario para no colisionar entre administradores.
        per_user_key = f"{dedup_key}:{admin.id}" if dedup_key else None
        created = await notify(
            session, user_id=admin.id, kind=kind, payload=payload,
            channel=channel, dedup_key=per_user_key,
        )
        if created is not None:
            count += 1
    return count
