"""Routers de comunicados: administración (`/v1/admin`) y lectura (`/v1/exec`)."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.deps import require_roles
from app.core.errors import not_found
from app.models.communication import Announcement
from app.models.identity import User
from app.modules.announcements import service as announcements_service

admin_router = APIRouter(prefix="/v1/admin/announcements", tags=["comunicados"])
exec_router = APIRouter(prefix="/v1/exec/announcements", tags=["comunicados"])


class AnnouncementIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    body: str = Field(min_length=1, max_length=5000)
    audience: str = Field(default="todos", pattern="^(todos|ejecutivo)$")
    audience_user_id: uuid.UUID | None = None
    priority: str = Field(default="normal", pattern="^(normal|alta)$")
    starts_at: datetime | None = None
    ends_at: datetime | None = None


class AnnouncementPatch(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    body: str | None = Field(default=None, min_length=1, max_length=5000)
    priority: str | None = Field(default=None, pattern="^(normal|alta)$")
    starts_at: datetime | None = None
    ends_at: datetime | None = None


class AnnouncementOut(BaseModel):
    id: uuid.UUID
    title: str
    body: str
    audience: str
    audience_user_id: uuid.UUID | None
    priority: str
    starts_at: datetime
    ends_at: datetime | None
    published_by: uuid.UUID | None

    model_config = {"from_attributes": True}


class AnnouncementAdminOut(AnnouncementOut):
    reads: int = 0


async def _get_or_404(session: AsyncSession, announcement_id: uuid.UUID) -> Announcement:
    announcement = await session.get(Announcement, announcement_id)
    if announcement is None:
        raise not_found("El comunicado no existe.")
    return announcement


# --- Administrador ------------------------------------------------------------

@admin_router.get("", response_model=list[AnnouncementAdminOut])
async def list_announcements(
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> list[AnnouncementAdminOut]:
    result = await session.execute(
        select(Announcement).order_by(Announcement.starts_at.desc())
    )
    out = []
    for announcement in result.scalars().all():
        item = AnnouncementAdminOut.model_validate(announcement)
        item.reads = await announcements_service.reads_count(session, announcement.id)
        out.append(item)
    return out


@admin_router.post("", response_model=AnnouncementOut, status_code=201)
async def create_announcement(
    payload: AnnouncementIn,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> AnnouncementOut:
    announcement = await announcements_service.create_announcement(
        session, payload.model_dump(), published_by=admin.id
    )
    return AnnouncementOut.model_validate(announcement)


@admin_router.patch("/{announcement_id}", response_model=AnnouncementOut)
async def update_announcement(
    announcement_id: uuid.UUID,
    payload: AnnouncementPatch,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> AnnouncementOut:
    announcement = await _get_or_404(session, announcement_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(announcement, key, value)
    await session.flush()
    return AnnouncementOut.model_validate(announcement)


@admin_router.post("/{announcement_id}/archive", response_model=AnnouncementOut)
async def archive_announcement(
    announcement_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> AnnouncementOut:
    """«Archivar»: termina la vigencia ahora (deja de mostrarse)."""
    from datetime import UTC
    from datetime import datetime as dt

    announcement = await _get_or_404(session, announcement_id)
    announcement.ends_at = dt.now(UTC)
    await session.flush()
    return AnnouncementOut.model_validate(announcement)


@admin_router.get("/{announcement_id}/reads")
async def announcement_reads(
    announcement_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> dict:
    from sqlalchemy import func

    from app.models.communication import AnnouncementRead

    await _get_or_404(session, announcement_id)
    result = await session.execute(
        select(User.full_name, AnnouncementRead.read_at)
        .join(AnnouncementRead, AnnouncementRead.user_id == User.id)
        .where(AnnouncementRead.announcement_id == announcement_id)
        .order_by(AnnouncementRead.read_at)
    )
    return {
        "total": await announcements_service.reads_count(session, announcement_id),
        "lectures": [
            {"nombre": name, "leido_en": read_at.isoformat()} for name, read_at in result.all()
        ],
        "audiencia": int((await session.execute(
            select(func.count()).select_from(User).where(User.status == "activo")
        )).scalar() or 0),
    }


# --- Ejecutivo (lectura) -------------------------------------------------------

@exec_router.get("")
async def list_for_me(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> list[dict]:
    """Comunicados vigentes y anteriores con la marca de lectura (docs/03 §4.9)."""
    return await announcements_service.active_for(session, user)


@exec_router.post("/{announcement_id}/read")
async def mark_read(
    announcement_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> dict:
    announcement = await _get_or_404(session, announcement_id)
    return {"leido": await announcements_service.mark_read(session, announcement, user.id)}
