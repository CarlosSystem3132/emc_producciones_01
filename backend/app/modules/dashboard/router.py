"""Rutas de dashboards: `/v1/admin/dashboard` (§3.1), `/v1/exec/reports` (§4.10)
y `/v1/presidencia/*` (§5).

Presidencia es SOLO LECTURA: ningún endpoint crea, edita, elimina ni cambia
estados (docs/03 §5).
"""

from datetime import UTC, date, datetime, time
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.deps import require_roles
from app.models.identity import User
from app.modules.announcements.service import active_for
from app.modules.dashboard import service as dashboard_service

admin_router = APIRouter(prefix="/v1/admin", tags=["dashboard"])
exec_router = APIRouter(prefix="/v1/exec", tags=["reportes"])
presidencia_router = APIRouter(prefix="/v1/presidencia", tags=["presidencia"])


@admin_router.get("/dashboard")
async def admin_dashboard(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    """Tarjetas, gráficos y alertas del panel del administrador (docs/03 §3.1)."""
    return await dashboard_service.admin_dashboard(session, user=user)


@exec_router.get("/reports")
async def exec_reports(
    desde: date | None = Query(default=None),
    hasta: date | None = Query(default=None),
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> dict[str, Any]:
    """«Mis reportes» (docs/03 §4.10): solo la cartera propia del ejecutivo."""
    start = datetime.combine(desde, time.min, tzinfo=UTC) if desde else None
    end = datetime.combine(hasta, time.max, tzinfo=UTC) if hasta else None
    return await dashboard_service.exec_reports(session, user=user, desde=start, hasta=end)


@presidencia_router.get("/dashboard")
async def presidencia_dashboard(
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("presidencia")),
) -> dict[str, Any]:
    """Ocupación, meta, ventas, embudo y ranking de ejecutivos (docs/03 §5)."""
    return await dashboard_service.presidencia_dashboard(session)


@presidencia_router.get("/executives")
async def presidencia_executives(
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("presidencia")),
) -> list[dict[str, Any]]:
    """Oportunidades, actividad, ventas y progreso por ejecutivo (docs/03 §5)."""
    return await dashboard_service.load_by_executive(session)


@presidencia_router.get("/announcements")
async def presidencia_announcements(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("presidencia")),
) -> list[dict[str, Any]]:
    """Comunicados vigentes (solo lectura)."""
    return await active_for(session, user)
