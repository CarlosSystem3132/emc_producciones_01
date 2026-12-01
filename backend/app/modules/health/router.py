"""Rutas de salud públicas (docs/04 §6.6).

- `GET /health`: sin tocar la base (permite que Neon se suspenda).
- `GET /ready`: comprueba la base de datos.
"""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.errors import AppError

router = APIRouter(tags=["salud"])


@router.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@router.get("/ready")
async def ready(session: AsyncSession = Depends(get_session)) -> dict:
    try:
        await session.execute(text("SELECT 1"))
    except Exception:
        raise AppError(503, "not_ready", "Servicio no disponible",
                       "La base de datos no responde.") from None
    return {"status": "ok"}


@router.get("/health/automation")
async def health_automation(session: AsyncSession = Depends(get_session)) -> dict:
    """Salud del latido de n8n para cron-job.org (fuera de la ventana operativa).

    `ok` si hubo una llamada interna reciente (menos de 30 minutos); `error`
    en caso contrario. Responde 503 cuando el latido falta (docs/04 §6.6).
    """
    from datetime import UTC, datetime, timedelta

    from sqlalchemy import func, select

    from app.models.automation import AutomationRun

    cutoff = datetime.now(UTC) - timedelta(minutes=30)
    last = (await session.execute(
        select(func.max(AutomationRun.created_at)).where(AutomationRun.created_at >= cutoff)
    )).scalar()
    if last is None:
        raise AppError(503, "automation_stale", "Automatización detenida",
                       "n8n no ha reportado actividad reciente.")
    return {"status": "ok"}
