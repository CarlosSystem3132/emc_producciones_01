"""Endpoints internos para n8n (`/v1/internal/*`, docs/04 §6.6).

Regla dura: n8n orquesta, la API decide. Estos routers son DELGADOS: solo
autentican con `X-Internal-Key` y delegan en los servicios existentes; nunca
duplican lógica de negocio (AGENTS.md regla 4).
"""

import hmac

from fastapi import APIRouter, Depends, Header

from app.core.config import get_settings
from app.core.errors import internal_key_invalid

router = APIRouter(prefix="/v1/internal", tags=["interno"])


async def require_internal_key(x_internal_key: str | None = Header(default=None)) -> None:
    """Exige la clave interna con comparación en tiempo constante (401 si falta o falla)."""
    expected = get_settings().internal_api_key
    if x_internal_key is None or not hmac.compare_digest(x_internal_key, expected):
        raise internal_key_invalid()


@router.get("/health", dependencies=[Depends(require_internal_key)])
async def internal_health() -> dict:
    """Latido para n8n. El registro en `automation_runs` llega con la Fase 2.

    (La tabla `automation_runs` se crea con la migración de ajuste de la Fase 1;
    ver backend/README.md → «Decisiones de la Fase 0».)
    """
    return {"status": "ok"}
