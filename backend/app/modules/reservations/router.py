"""Rutas de reservas y ventas.

`/v1/admin/reservations` (toda la operación, incluida la venta directa) y
`/v1/exec/stands/{id}/reserve` + `/v1/exec/reservations/*` (solo cartera propia).
La propiedad se valida en `reservations.service` (capa única).
"""

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.deps import require_roles
from app.core.errors import not_found
from app.core.pagination import paginate
from app.models.commercial import Reservation
from app.models.identity import User
from app.modules.reservations import service as reservations_service
from app.modules.reservations.schemas import (
    CancelSaleRequest,
    DirectSaleOut,
    DirectSaleRequest,
    PageOut,
    ReleaseRequest,
    ReservationOut,
    ReserveRequest,
    SellRequest,
)

admin_router = APIRouter(prefix="/v1/admin/reservations", tags=["reservas"])
exec_router = APIRouter(prefix="/v1/exec", tags=["reservas"])


async def _reservation_or_404(session: AsyncSession, reservation_id: uuid.UUID) -> Reservation:
    reservation = await session.get(Reservation, reservation_id)
    if reservation is None:
        raise not_found("La reserva no existe.")
    return reservation


async def _detail_rows(
    session: AsyncSession, reservations: list[Reservation]
) -> list[dict]:
    """Filas con stand, empresa y lead (una consulta por relación)."""
    from app.models.commercial import Company, Lead
    from app.models.inventory import Stand

    items: list[dict] = []
    for reservation in reservations:
        stand = await session.get(Stand, reservation.stand_id)
        lead = await session.get(Lead, reservation.lead_id)
        company = await session.get(Company, lead.company_id) if lead else None
        items.append({
            **ReservationOut.model_validate(reservation).model_dump(mode="json"),
            "stand_code": stand.code if stand else "",
            "lead_code": lead.code if lead else "",
            "company_name": company.legal_name if company else "",
        })
    return items


# --- Administrador ---------------------------------------------------------

@admin_router.get("", response_model=PageOut)
async def list_reservations(
    status: str | None = Query(default=None),
    executive_id: uuid.UUID | None = Query(default=None),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> PageOut:
    stmt = select(Reservation)
    if status:
        stmt = stmt.where(Reservation.status == status)
    if executive_id:
        stmt = stmt.where(Reservation.executive_id == executive_id)
    page = await paginate(
        session, stmt, cursor=cursor, limit=limit,
        ts_column=Reservation.created_at, id_column=Reservation.id,
    )
    return PageOut(
        items=[ReservationOut.model_validate(r) for r in page.items],
        next_cursor=page.next_cursor,
    )


@admin_router.post("/direct-sale", response_model=DirectSaleOut, status_code=201)
async def direct_sale(
    payload: DirectSaleRequest,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> DirectSaleOut:
    """Venta directa: todo o nada, auditada (docs/04 §2 «Disponible → Vendido»)."""
    result = await reservations_service.direct_sale(
        session, user=admin, payload=payload.model_dump(mode="json")
    )
    return DirectSaleOut(**result)


@admin_router.post("/{reservation_id}/sell", response_model=ReservationOut)
async def admin_sell(
    reservation_id: uuid.UUID,
    payload: SellRequest,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> ReservationOut:
    reservation = await reservations_service.sell(
        session, reservation_id=reservation_id, user=admin,
        total_amount=payload.total_amount, manual_reason=payload.manual_reason,
        advance_amount=payload.advance_amount, proof_key=payload.proof_key,
        contract_key=payload.contract_key, notes=payload.notes,
    )
    return ReservationOut.model_validate(reservation)


@admin_router.post("/{reservation_id}/release", response_model=ReservationOut)
async def admin_release(
    reservation_id: uuid.UUID,
    payload: ReleaseRequest,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> ReservationOut:
    await reservations_service.release(
        session, reservation_id=reservation_id, user=admin,
        reason=payload.reason, lead_target_stage=payload.lead_target_stage,
    )
    return ReservationOut.model_validate(
        await _reservation_or_404(session, reservation_id)
    )


@admin_router.post("/{reservation_id}/cancel", response_model=ReservationOut)
async def admin_cancel_sale(
    reservation_id: uuid.UUID,
    payload: CancelSaleRequest,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> ReservationOut:
    """Cancelación de venta auditada (solo administrador, con motivo)."""
    await reservations_service.cancel_sale(
        session, reservation_id=reservation_id, user=admin,
        reason=payload.reason, lead_target_stage=payload.lead_target_stage,
    )
    return ReservationOut.model_validate(
        await _reservation_or_404(session, reservation_id)
    )


# --- Ejecutivo -------------------------------------------------------------

@exec_router.get("/reservations", response_model=PageOut)
async def exec_list_reservations(
    status: str | None = Query(default=None),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> PageOut:
    """Reservas y ventas de la cartera propia (docs/03 §4.6)."""
    stmt = select(Reservation).where(Reservation.executive_id == user.id)
    if status:
        stmt = stmt.where(Reservation.status == status)
    page = await paginate(
        session, stmt, cursor=cursor, limit=limit,
        ts_column=Reservation.created_at, id_column=Reservation.id,
    )
    items = await _detail_rows(session, page.items)
    return PageOut(items=items, next_cursor=page.next_cursor)


@exec_router.post("/stands/{stand_id}/reserve", response_model=ReservationOut, status_code=201)
async def exec_reserve(
    stand_id: uuid.UUID,
    payload: ReserveRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> ReservationOut:
    reservation = await reservations_service.reserve_stand(
        session, stand_id=stand_id, lead_id=payload.lead_id, user=user
    )
    return ReservationOut.model_validate(reservation)


@exec_router.post("/reservations/{reservation_id}/sell", response_model=ReservationOut)
async def exec_sell(
    reservation_id: uuid.UUID,
    payload: SellRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> ReservationOut:
    reservation = await reservations_service.sell(
        session, reservation_id=reservation_id, user=user,
        total_amount=payload.total_amount, manual_reason=payload.manual_reason,
        advance_amount=payload.advance_amount, proof_key=payload.proof_key,
        contract_key=payload.contract_key, notes=payload.notes,
    )
    return ReservationOut.model_validate(reservation)


@exec_router.post("/reservations/{reservation_id}/release", response_model=ReservationOut)
async def exec_release(
    reservation_id: uuid.UUID,
    payload: ReleaseRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> ReservationOut:
    await reservations_service.release(
        session, reservation_id=reservation_id, user=user,
        reason=payload.reason, lead_target_stage=payload.lead_target_stage,
    )
    return ReservationOut.model_validate(
        await _reservation_or_404(session, reservation_id)
    )
