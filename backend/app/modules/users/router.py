"""Rutas de usuarios y ejecutivos (`/v1/admin/users`, `/v1/admin/executives`).

Delgadas: validan la petición y delegan en `users.service` y `assignment.service`.
"""

import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.deps import require_roles
from app.core.errors import not_found, validation_error
from app.core.pagination import paginate
from app.models.commercial import Lead, Reservation
from app.models.identity import ExecutiveProfile, User
from app.modules.assignment.service import OPEN_STAGES
from app.modules.users import service as users_service
from app.modules.users.schemas import (
    ExecutiveOut,
    PageOut,
    PerformanceOut,
    ProfileIn,
    ProfileOut,
    StatusChangeRequest,
    UserCreate,
    UserCreated,
    UserOut,
    UserUpdate,
)

router = APIRouter(prefix="/v1/admin", tags=["usuarios"])


async def _get_user_or_404(session: AsyncSession, user_id: uuid.UUID) -> User:
    user = await session.get(User, user_id)
    if user is None:
        raise not_found("El usuario no existe.")
    return user


def _profile_dict(profile: ProfileIn | None) -> dict:
    if profile is None:
        return {}
    return {k: v for k, v in profile.model_dump().items() if v is not None}


# --- Usuarios -------------------------------------------------------------

@router.get("/users", response_model=PageOut)
async def list_users(
    role: str | None = Query(default=None),
    status: str | None = Query(default=None),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> PageOut:
    stmt = select(User)
    if role:
        stmt = stmt.where(User.role == role)
    if status:
        stmt = stmt.where(User.status == status)
    page = await paginate(
        session, stmt, cursor=cursor, limit=limit,
        ts_column=User.created_at, id_column=User.id,
    )
    return PageOut(
        items=[UserOut.model_validate(u) for u in page.items],
        next_cursor=page.next_cursor,
    )


@router.post("/users", response_model=UserCreated, status_code=201)
async def create_user(
    payload: UserCreate,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> UserCreated:
    user, temp_password = await users_service.create_user(
        session,
        email=payload.email,
        full_name=payload.full_name,
        role=payload.role,
        password=payload.password,
        by_user=admin.id,
        profile=_profile_dict(payload.profile),
    )
    return UserCreated(user=UserOut.model_validate(user), temp_password=temp_password)


@router.patch("/users/{user_id}", response_model=UserOut)
async def update_user(
    user_id: uuid.UUID,
    payload: UserUpdate,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> UserOut:
    user = await _get_user_or_404(session, user_id)
    if payload.full_name:
        user.full_name = payload.full_name.strip()
    if payload.role and payload.role != user.role:
        if user.id == admin.id:
            raise validation_error({"role": "No puedes cambiar tu propio rol."})
        if payload.role not in ("admin", "ejecutivo", "presidencia"):
            raise validation_error({"role": "Rol no válido."})
        if payload.role == "ejecutivo":
            # Un ejecutivo sin perfil no recibiría asignaciones (docs/04 §3.1).
            profile = await session.get(ExecutiveProfile, user.id)
            if profile is None and not (payload.profile and
                                        (payload.profile.whatsapp_e164 or "").strip()):
                raise validation_error({
                    "profile": "Para ser ejecutivo se requiere el perfil con WhatsApp."
                })
        user.role = payload.role
    if payload.profile is not None:
        await users_service.update_profile(
            session, user, _profile_dict(payload.profile), by_user=admin.id
        )
    await session.flush()
    return UserOut.model_validate(user)


@router.post("/users/{user_id}/block", response_model=UserOut)
async def block_user(
    user_id: uuid.UUID,
    payload: StatusChangeRequest,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> UserOut:
    return await _set_status(session, user_id, "bloqueado", payload.reason, admin)


@router.post("/users/{user_id}/unblock", response_model=UserOut)
async def unblock_user(
    user_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> UserOut:
    return await _set_status(session, user_id, "activo", "", admin)


@router.post("/users/{user_id}/deactivate", response_model=UserOut)
async def deactivate_user(
    user_id: uuid.UUID,
    payload: StatusChangeRequest,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> UserOut:
    return await _set_status(session, user_id, "inactivo", payload.reason, admin)


async def _set_status(
    session: AsyncSession, user_id: uuid.UUID, status: str, reason: str, admin: User
) -> UserOut:
    user = await _get_user_or_404(session, user_id)
    if user.id == admin.id and status != "activo":
        raise validation_error({"status": "No puedes bloquearte ni desactivarte a ti mismo."})
    await users_service.set_status(session, user, status, by_user=admin.id, reason=reason)
    return UserOut.model_validate(user)


@router.post("/users/{user_id}/reset-password")
async def reset_password(
    user_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> dict:
    user = await _get_user_or_404(session, user_id)
    temp_password = await users_service.reset_password(session, user, by_user=admin.id)
    return {"temp_password": temp_password}


# --- Ejecutivos -----------------------------------------------------------

async def _executive_metrics(
    session: AsyncSession, user_id: uuid.UUID
) -> tuple[int, int, Decimal]:
    open_leads = (await session.execute(
        select(func.count()).select_from(Lead).where(
            Lead.executive_id == user_id, Lead.stage.in_(OPEN_STAGES)
        )
    )).scalar() or 0
    sold_count, sold_amount = (await session.execute(
        select(func.count(), func.coalesce(func.sum(Reservation.total_amount), 0)).where(
            Reservation.executive_id == user_id, Reservation.status == "vendido"
        )
    )).one()
    return int(open_leads), int(sold_count), Decimal(str(sold_amount))


@router.get("/executives", response_model=list[ExecutiveOut])
async def list_executives(
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> list[ExecutiveOut]:
    """Ejecutivos con su carga y métricas básicas (docs/03 §3.8)."""
    result = await session.execute(
        select(User).where(User.role == "ejecutivo").order_by(User.full_name)
    )
    out: list[ExecutiveOut] = []
    for user in result.scalars().all():
        profile = await session.get(ExecutiveProfile, user.id)
        open_leads, sold_count, sold_amount = await _executive_metrics(session, user.id)
        out.append(ExecutiveOut(
            user=UserOut.model_validate(user),
            profile=ProfileOut.model_validate(profile) if profile else None,
            open_leads=open_leads,
            sold_reservations=sold_count,
            sold_amount=sold_amount,
        ))
    return out


@router.patch("/executives/{user_id}/profile", response_model=ProfileOut)
async def update_executive_profile(
    user_id: uuid.UUID,
    payload: ProfileIn,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> ProfileOut:
    user = await _get_user_or_404(session, user_id)
    profile = await users_service.update_profile(
        session, user, _profile_dict(payload), by_user=admin.id
    )
    return ProfileOut.model_validate(profile)


@router.get("/executives/{user_id}/performance", response_model=PerformanceOut)
async def executive_performance(
    user_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> PerformanceOut:
    user = await _get_user_or_404(session, user_id)
    funnel: dict[str, int] = {}
    result = await session.execute(
        select(Lead.stage, func.count()).where(Lead.executive_id == user_id).group_by(Lead.stage)
    )
    for stage, count in result.all():
        funnel[str(stage)] = int(count)
    profile = await session.get(ExecutiveProfile, user_id)
    _open, sold_count, sold_amount = await _executive_metrics(session, user_id)
    return PerformanceOut(
        user_id=user.id,
        funnel=funnel,
        sold_reservations=sold_count,
        sold_amount=sold_amount,
        sales_goal=profile.sales_goal if profile else None,
    )
