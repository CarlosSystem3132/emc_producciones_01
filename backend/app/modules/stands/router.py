"""Rutas de inventario: stands, zonas y eventos de stand.

`/v1/admin/stands` (edición y transiciones) y `/v1/exec/stands` (lectura; los
datos de clientes solo aparecen en los stands propios del ejecutivo).
"""

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import write_audit
from app.core.db import get_session
from app.core.deps import require_roles
from app.core.errors import conflict, not_found
from app.core.pagination import paginate
from app.models.commercial import Company, Lead, Reservation
from app.models.identity import User
from app.models.inventory import Stand, StandEvent, Zone
from app.modules.stands import service as stands_service
from app.modules.stands.schemas import (
    BulkPriceRequest,
    PageOut,
    StandClientOut,
    StandEventOut,
    StandIn,
    StandOut,
    StandPatch,
    TransitionRequest,
    ZoneIn,
    ZoneOut,
)

admin_router = APIRouter(prefix="/v1/admin", tags=["inventario"])
exec_router = APIRouter(prefix="/v1/exec", tags=["inventario"])


async def _stand_or_404(session: AsyncSession, stand_id: uuid.UUID) -> Stand:
    stand = await session.get(Stand, stand_id)
    if stand is None:
        raise not_found("El stand no existe.")
    return stand


# --- Zonas (administrador) -------------------------------------------------

@admin_router.get("/zones", response_model=list[ZoneOut])
async def list_zones(
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> list[ZoneOut]:
    result = await session.execute(select(Zone).order_by(Zone.name))
    return [ZoneOut.model_validate(z) for z in result.scalars().all()]


@admin_router.post("/zones", response_model=ZoneOut, status_code=201)
async def create_zone(
    payload: ZoneIn,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> ZoneOut:
    name = payload.name.strip().lower()
    if name not in ("este", "oeste", "norte", "sur"):
        raise conflict("zone_not_allowed", "Las zonas son: este, oeste, norte y sur.")
    existing = (await session.execute(select(Zone).where(Zone.name == name))).scalar_one_or_none()
    if existing is not None:
        raise conflict("zone_exists", "La zona ya existe.")
    zone = Zone(name=name)
    session.add(zone)
    await write_audit(
        session, action="zona_creada", entity="zones", actor_user_id=admin.id,
        diff={"name": name},
    )
    await session.flush()
    return ZoneOut.model_validate(zone)


# --- Stands (administrador) ------------------------------------------------

@admin_router.get("/stands", response_model=PageOut)
async def list_stands(
    zone_id: uuid.UUID | None = Query(default=None),
    type: str | None = Query(default=None),
    status: str | None = Query(default=None),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> PageOut:
    stmt = select(Stand)
    if zone_id:
        stmt = stmt.where(Stand.zone_id == zone_id)
    if type:
        stmt = stmt.where(Stand.type == type)
    if status:
        stmt = stmt.where(Stand.status == status)
    page = await paginate(
        session, stmt, cursor=cursor, limit=limit,
        ts_column=Stand.created_at, id_column=Stand.id,
    )
    return PageOut(items=[StandOut.model_validate(s) for s in page.items], next_cursor=page.next_cursor)


@admin_router.post("/stands", response_model=StandOut, status_code=201)
async def create_stand(
    payload: StandIn,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> StandOut:
    if payload.type not in ("interior", "exterior"):
        raise conflict("stand_type_invalid", "El tipo debe ser interior o exterior.")
    stand = await stands_service.create_stand(
        session, data=payload.model_dump(), actor=stands_service.Actor.from_user(admin)
    )
    return StandOut.model_validate(stand)


@admin_router.patch("/stands/{stand_id}", response_model=StandOut)
async def update_stand(
    stand_id: uuid.UUID,
    payload: StandPatch,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> StandOut:
    stand = await _stand_or_404(session, stand_id)
    stand = await stands_service.update_stand(
        session, stand,
        data={k: v for k, v in payload.model_dump().items() if v is not None},
        actor=stands_service.Actor.from_user(admin),
    )
    return StandOut.model_validate(stand)


@admin_router.post("/stands/{stand_id}/transition", response_model=StandOut)
async def transition(
    stand_id: uuid.UUID,
    payload: TransitionRequest,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> StandOut:
    """Cambio de estado según la tabla de estados (docs/04 §2)."""
    stand = await _stand_or_404(session, stand_id)
    await stands_service.transition_stand(
        session, stand, payload.to_status,
        stands_service.Actor.from_user(admin),
        reason=payload.reason, lead_id=payload.lead_id,
    )
    return StandOut.model_validate(stand)


@admin_router.get("/stands/{stand_id}/events", response_model=list[StandEventOut])
async def stand_events(
    stand_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> list[StandEventOut]:
    await _stand_or_404(session, stand_id)
    result = await session.execute(
        select(StandEvent).where(StandEvent.stand_id == stand_id).order_by(StandEvent.created_at)
    )
    return [StandEventOut.model_validate(e) for e in result.scalars().all()]


@admin_router.post("/stands/bulk-price", response_model=list[StandOut])
async def bulk_price(
    payload: BulkPriceRequest,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> list[StandOut]:
    stands = await stands_service.bulk_price(
        session, payload.stand_ids,
        price_per_m2=payload.price_per_m2,
        actor=stands_service.Actor.from_user(admin),
        dry_run=payload.dry_run,
    )
    return [StandOut.model_validate(s) for s in stands]


@admin_router.post("/stands/{stand_id}/disable", response_model=StandOut)
async def disable_stand(
    stand_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> StandOut:
    stand = await _stand_or_404(session, stand_id)
    stand = await stands_service.set_enabled(
        session, stand, enabled=False, actor=stands_service.Actor.from_user(admin)
    )
    return StandOut.model_validate(stand)


@admin_router.post("/stands/{stand_id}/enable", response_model=StandOut)
async def enable_stand(
    stand_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> StandOut:
    stand = await _stand_or_404(session, stand_id)
    stand = await stands_service.set_enabled(
        session, stand, enabled=True, actor=stands_service.Actor.from_user(admin)
    )
    return StandOut.model_validate(stand)


# --- Stands (ejecutivo: lectura; clientes solo en stands propios) ----------

@exec_router.get("/stands", response_model=list[StandClientOut])
async def exec_list_stands(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> list[StandClientOut]:
    result = await session.execute(select(Stand).order_by(Stand.code))
    zones = {
        zone.id: zone.name
        for zone in (await session.execute(select(Zone))).scalars().all()
    }
    out: list[StandClientOut] = []
    for stand in result.scalars().all():
        item = StandClientOut.model_validate(stand)
        item.zone_name = zones.get(stand.zone_id, "")
        lead_id = stand.held_by_lead_id
        if lead_id is None:
            lead_id = (await session.execute(
                select(Reservation.lead_id)
                .where(
                    Reservation.stand_id == stand.id,
                    Reservation.status.in_(("reservado", "vendido")),
                )
                .limit(1)
            )).scalar_one_or_none()
        if lead_id is not None:
            lead = await session.get(Lead, lead_id)
            # Datos de clientes solo en los stands propios (docs/03 §4.6).
            if lead is not None and lead.executive_id == user.id:
                item.lead_code = lead.code
                company = await session.get(Company, lead.company_id)
                item.company_name = company.legal_name if company else None
        out.append(item)
    return out
