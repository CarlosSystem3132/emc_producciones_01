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
