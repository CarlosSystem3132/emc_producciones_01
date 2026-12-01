"""Ruta de auditoría (`/v1/admin/audit`): solo lectura, para el administrador."""

import uuid

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.deps import require_roles
from app.core.pagination import paginate
from app.models.identity import AuditLog, User

router = APIRouter(prefix="/v1/admin/audit", tags=["auditoría"])


class AuditOut(BaseModel):
    id: uuid.UUID
    actor_user_id: uuid.UUID | None = None
    actor_kind: str
    action: str
    entity: str
    entity_id: str | None = None
    diff: dict
    created_at: object

    model_config = {"from_attributes": True}


class PageOut(BaseModel):
    items: list[AuditOut]
    next_cursor: str | None = None


@router.get("", response_model=PageOut)
async def list_audit(
    entity: str | None = Query(default=None),
    entity_id: str | None = Query(default=None),
    action: str | None = Query(default=None),
    actor_user_id: uuid.UUID | None = Query(default=None),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> PageOut:
    stmt = select(AuditLog)
    if entity:
        stmt = stmt.where(AuditLog.entity == entity)
    if entity_id:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if actor_user_id:
        stmt = stmt.where(AuditLog.actor_user_id == actor_user_id)
    page = await paginate(
        session, stmt, cursor=cursor, limit=limit,
        ts_column=AuditLog.created_at, id_column=AuditLog.id,
    )
    return PageOut(
        items=[AuditOut.model_validate(e) for e in page.items],
        next_cursor=page.next_cursor,
    )
