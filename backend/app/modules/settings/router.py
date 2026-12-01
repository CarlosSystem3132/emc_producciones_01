"""Rutas de configuración (`/v1/admin/settings`, rubros y evento).

Los ajustes son la fuente de reglas configurables (docs/04 §1.1); el router solo
lee y escribe con auditoría. Nada de datos de negocio inventados: los valores
los define el administrador.
"""

import uuid
from datetime import date
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import write_audit
from app.core.db import get_session
from app.core.deps import require_roles
from app.core.errors import conflict, not_found
from app.models.commercial import Rubro
from app.models.identity import Event, User
from app.modules.settings import service as settings_service

router = APIRouter(prefix="/v1/admin", tags=["ajustes"])


class SettingOut(BaseModel):
    key: str
    value: Any


class SettingPut(BaseModel):
    value: Any


class RubroIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    priority: int = 0
    active: bool = True


class RubroOut(BaseModel):
    id: uuid.UUID
    name: str
    priority: int
    active: bool

    model_config = {"from_attributes": True}


class EventIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    event_date: date | None = None
    venue: str = Field(default="", max_length=255)
    goals: dict[str, Any] = Field(default_factory=dict)


class EventOut(BaseModel):
    id: uuid.UUID
    name: str
    event_date: date | None
    venue: str
    goals: dict[str, Any]

    model_config = {"from_attributes": True}


# --- Ajustes --------------------------------------------------------------

@router.get("/settings/{key}", response_model=SettingOut)
async def get_setting(
    key: str,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> SettingOut:
    value = await settings_service.get_setting(session, key, {})
    return SettingOut(key=key, value=value)


@router.put("/settings/{key}", response_model=SettingOut)
async def put_setting(
    key: str,
    payload: SettingPut,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> SettingOut:
    await settings_service.set_setting(session, key, payload.value, updated_by=admin.id)
    await write_audit(
        session, action="ajuste_actualizado", entity="organization_settings",
        entity_id=key, actor_user_id=admin.id, diff={"value": payload.value},
    )
    await session.flush()
    return SettingOut(key=key, value=payload.value)


# --- Rubros ---------------------------------------------------------------

@router.get("/rubros", response_model=list[RubroOut])
async def list_rubros(
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> list[RubroOut]:
    result = await session.execute(select(Rubro).order_by(Rubro.priority, Rubro.name))
    return [RubroOut.model_validate(r) for r in result.scalars().all()]


@router.post("/rubros", response_model=RubroOut, status_code=201)
async def create_rubro(
    payload: RubroIn,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> RubroOut:
    existing = (await session.execute(
        select(Rubro).where(Rubro.name == payload.name)
    )).scalar_one_or_none()
    if existing is not None:
        raise conflict("rubro_exists", "Ya existe un rubro con ese nombre.")
    rubro = Rubro(name=payload.name.strip(), priority=payload.priority, active=payload.active)
    session.add(rubro)
    await write_audit(
        session, action="rubro_creado", entity="rubros", actor_user_id=admin.id,
        diff={"name": rubro.name},
    )
    await session.flush()
    return RubroOut.model_validate(rubro)


# --- Evento ---------------------------------------------------------------

async def _event_or_404(session: AsyncSession) -> Event:
    event = (await session.execute(select(Event).limit(1))).scalar_one_or_none()
    if event is None:
        raise not_found("El evento no está configurado.")
    return event


@router.get("/event", response_model=EventOut)
async def get_event(
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> EventOut:
    return EventOut.model_validate(await _event_or_404(session))


@router.put("/event", response_model=EventOut)
async def put_event(
    payload: EventIn,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> EventOut:
    event = await _event_or_404(session)
    event.name = payload.name
    event.event_date = payload.event_date
    event.venue = payload.venue
    event.goals = payload.goals
    await write_audit(
        session, action="evento_actualizado", entity="events", entity_id=event.id,
        actor_user_id=admin.id,
        diff={"name": event.name, "event_date": str(event.event_date)},
    )
    await session.flush()
    return EventOut.model_validate(event)
