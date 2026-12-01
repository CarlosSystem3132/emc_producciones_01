"""Notificaciones de panel del ejecutivo (docs/04 §6.4, AF-16)."""

import uuid
from datetime import datetime
from typing import cast

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.deps import require_roles
from app.core.errors import not_found
from app.core.pagination import paginate
from app.models.communication import Notification
from app.models.identity import User

router = APIRouter(prefix="/v1/exec/notifications", tags=["notificaciones"])


class NotificationOut(BaseModel):
    id: uuid.UUID
    kind: str
    payload: dict
    channel: str
    read_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class NotificationsPage(BaseModel):
    items: list[NotificationOut]
    next_cursor: str | None = None


@router.get("", response_model=NotificationsPage)
async def list_notifications(
    cursor: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> NotificationsPage:
    stmt = select(Notification).where(Notification.user_id == user.id)
    page = await paginate(
        session, stmt, cursor=cursor, limit=limit,
        ts_column=Notification.created_at, id_column=Notification.id,
    )
    return NotificationsPage(
        items=[NotificationOut.model_validate(n) for n in page.items],
        next_cursor=page.next_cursor,
    )


@router.post("/read-all")
async def mark_all_read(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> dict:
    from datetime import UTC, datetime

    from sqlalchemy.engine import CursorResult

    result = await session.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        .values(read_at=datetime.now(UTC))
    )
    return {"marcadas": cast(CursorResult, result).rowcount or 0}


@router.post("/{notification_id}/read")
async def mark_read(
    notification_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> dict:
    from datetime import UTC, datetime

    notification = await session.get(Notification, notification_id)
    if notification is None or notification.user_id != user.id:
        raise not_found("La notificación no existe.")
    if notification.read_at is None:
        notification.read_at = datetime.now(UTC)
        await session.flush()
    return {"leido": True}
