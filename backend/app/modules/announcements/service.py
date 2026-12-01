"""Comunicados a los ejecutivos (docs/03 §3.19, AF-16).

Publicar un comunicado notifica por panel a la audiencia; si es de prioridad
alta se agrega además un correo interno en la cola de envíos (n8n lo despacha).
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import validation_error
from app.models.communication import Announcement, AnnouncementRead
from app.models.identity import User
from app.modules.notifications.service import notify
from app.modules.outbound.service import queue_message


async def create_announcement(
    session: AsyncSession, data: dict[str, Any], *, published_by: uuid.UUID
) -> Announcement:
    """Crea el comunicado y avisa a su audiencia (AF-16)."""
    audience = data.get("audience") or "todos"
    if audience not in ("todos", "ejecutivo"):
        raise validation_error({"audience": "La audiencia no es válida."})
    if audience == "ejecutivo" and not data.get("audience_user_id"):
        raise validation_error({"audience_user_id": "Indica el ejecutivo destinatario."})

    announcement = Announcement(
        title=data["title"].strip(),
        body=data["body"].strip(),
        audience=audience,
        audience_user_id=data.get("audience_user_id"),
        priority=data.get("priority") or "normal",
        starts_at=data.get("starts_at") or datetime.now(UTC),
        ends_at=data.get("ends_at"),
        published_by=published_by,
    )
    session.add(announcement)
    await session.flush()

    for user in await _audience(session, announcement):
        await notify(
            session,
            user_id=user.id,
            kind="comunicado",
            payload={"announcement_id": str(announcement.id), "titulo": announcement.title},
            dedup_key=f"comunicado:{announcement.id}:{user.id}",
        )
        if announcement.priority == "alta":
            await queue_message(
                session,
                kind="interno",
                to_address=user.email,
                subject=f"Comunicado: {announcement.title}",
                body=announcement.body,
                idempotency_key=f"comunicado:{announcement.id}:{user.id}",
            )
    return announcement


async def _audience(session: AsyncSession, announcement: Announcement) -> list[User]:
    if announcement.audience == "ejecutivo":
        user = await session.get(User, announcement.audience_user_id)
        return [user] if user is not None else []
    result = await session.execute(
        select(User).where(User.role.in_(("ejecutivo", "admin")), User.status == "activo")
    )
    return list(result.scalars().all())


async def mark_read(
    session: AsyncSession, announcement: Announcement, user_id: uuid.UUID
) -> bool:
    """Marca el comunicado como leído (idempotente). Devuelve True si era nuevo."""
    existing = (await session.execute(
        select(AnnouncementRead).where(
            AnnouncementRead.announcement_id == announcement.id,
            AnnouncementRead.user_id == user_id,
        )
    )).scalars().first()
    if existing is not None:
        return False
    session.add(AnnouncementRead(announcement_id=announcement.id, user_id=user_id))
    await session.flush()
    return True


async def active_for(session: AsyncSession, user: User) -> list[dict[str, Any]]:
    """Comunicados vigentes para el usuario, con su marca de lectura."""
    now = datetime.now(UTC)
    result = await session.execute(
        select(Announcement, AnnouncementRead.read_at)
        .join(
            AnnouncementRead,
            (AnnouncementRead.announcement_id == Announcement.id)
            & (AnnouncementRead.user_id == user.id),
            isouter=True,
        )
        .where(
            Announcement.starts_at <= now,
            (Announcement.ends_at.is_(None)) | (Announcement.ends_at > now),
            (Announcement.audience == "todos")
            | (Announcement.audience_user_id == user.id),
        )
        .order_by(Announcement.priority.desc(), Announcement.starts_at.desc())
    )
    return [
        {
            "id": str(announcement.id),
            "titulo": announcement.title,
            "cuerpo": announcement.body,
            "prioridad": announcement.priority,
            "vigencia": {
                "desde": announcement.starts_at.isoformat(),
                "hasta": announcement.ends_at.isoformat() if announcement.ends_at else None,
            },
            "leido": read_at is not None,
        }
        for announcement, read_at in result.all()
    ]


async def reads_count(session: AsyncSession, announcement_id: uuid.UUID) -> int:
    return int((await session.execute(
        select(func.count()).select_from(AnnouncementRead).where(
            AnnouncementRead.announcement_id == announcement_id
        )
    )).scalar() or 0)
