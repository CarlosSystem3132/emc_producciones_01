"""Endpoints internos para n8n (`/v1/internal/*`, docs/04 §6.6).

Regla dura: n8n orquesta, la API decide. Estos routers son DELGADOS: solo
autentican con `X-Internal-Key` y delegan en los servicios existentes; nunca
duplican lógica de negocio (AGENTS.md regla 4).

Cada llamada registra una fila en `automation_runs` (latido con el que la API
detecta que n8n se detuvo, docs/02 §1.2).
"""

import hmac
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_session
from app.core.errors import internal_key_invalid, not_found
from app.models.automation import AutomationRun
from app.models.communication import OutboundMessage
from app.models.documents import Document
from app.models.identity import SenderAccount
from app.modules.documents.service import render_constancia_pdf
from app.modules.outbound import service as outbound_service
from app.modules.stands import service as stands_service

router = APIRouter(prefix="/v1/internal", tags=["interno"])


async def require_internal_key(x_internal_key: str | None = Header(default=None)) -> None:
    """Exige la clave interna con comparación en tiempo constante (401 si falta o falla)."""
    expected = get_settings().internal_api_key
    if x_internal_key is None or not hmac.compare_digest(x_internal_key, expected):
        raise internal_key_invalid()


async def log_run(
    session: AsyncSession,
    workflow: str,
    *,
    status: str = "ok",
    processed: int = 0,
    detail: dict[str, Any] | None = None,
) -> None:
    """Registra la ejecución de una automatización (latido de n8n)."""
    session.add(AutomationRun(
        workflow=workflow, status=status, processed=processed, detail=detail or {},
    ))
    await session.flush()


# --- Cuerpos de las llamadas (docs/04 §6.6) ----------------------------------

class HoldsAlertIn(BaseModel):
    lead_id: uuid.UUID
    stand_ids: list[uuid.UUID] = Field(min_length=1)


class OutboundClaimIn(BaseModel):
    limit: int = Field(default=10, ge=1, le=50)


class OutboundResultIn(BaseModel):
    claim_token: uuid.UUID
    status: str = Field(pattern="^(enviado|fallido)$")
    error: str = ""


class AlertSystemIn(BaseModel):
    workflow: str = Field(max_length=80)
    message: str = Field(max_length=500)


# --- AF-02: bloqueos --------------------------------------------------------

@router.post("/holds/alert", dependencies=[Depends(require_internal_key)])
async def holds_alert(
    payload: HoldsAlertIn,
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Alerta «Stand por expirar» (minuto 20 del bloqueo). `holds_timer`."""
    created = await stands_service.alert_expiring_holds(
        session, payload.lead_id, payload.stand_ids
    )
    await log_run(session, "holds_timer", processed=created)
    return {"created": created}


@router.post("/holds/expire", dependencies=[Depends(require_internal_key)])
async def holds_expire(
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Persiste la liberación de los bloqueos vencidos. `holds_timer` y `holds_sweep`."""
    released = await stands_service.release_expired_holds(session)
    await log_run(session, "holds_sweep", processed=released)
    return {"released": released}


# --- AF-06/AF-08: despacho de la cola de envíos -----------------------------

@router.post("/outbound/claim", dependencies=[Depends(require_internal_key)])
async def outbound_claim(
    payload: OutboundClaimIn,
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    """Reclama mensajes `en_cola` con `claim_token`. `dispatch_outbound`."""
    claimed = await outbound_service.claim_messages(session, limit=payload.limit)
    await log_run(session, "dispatch_outbound", processed=len(claimed))
    return claimed


@router.get("/documents/{document_id}/pdf", dependencies=[Depends(require_internal_key)])
async def document_pdf(
    document_id: uuid.UUID,
    claim_token: uuid.UUID = Query(...),
    session: AsyncSession = Depends(get_session),
) -> Response:
    """PDF del documento para adjuntarlo al envío. `dispatch_outbound`."""
    message = (await session.execute(
        select(OutboundMessage).where(
            OutboundMessage.document_id == document_id,
            OutboundMessage.claim_token == claim_token,
            OutboundMessage.status.in_(("enviando", "enviado")),
        )
    )).scalars().first()
    if message is None:
        raise not_found("El documento no está reclamado por ese token.")
    document = await session.get(Document, document_id)
    if document is None:
        raise not_found("El documento no existe.")
    pdf = await render_constancia_pdf(session, document)
    await log_run(session, "dispatch_outbound", processed=1, detail={"document": str(document_id)})
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{document.code}.pdf"'},
    )


@router.post("/outbound/{message_id}/result", dependencies=[Depends(require_internal_key)])
async def outbound_result(
    message_id: uuid.UUID,
    payload: OutboundResultIn,
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Resultado del envío informado por n8n. `dispatch_outbound`."""
    message = await session.get(OutboundMessage, message_id)
    if message is None:
        raise not_found("El mensaje no existe.")
    result = await outbound_service.report_result(
        session, message,
        claim_token=str(payload.claim_token), status=payload.status, error=payload.error,
    )
    await log_run(
        session, "dispatch_outbound", processed=1,
        detail={"message": str(message_id), "status": result["status"]},
    )
    return result


# --- AF-12: alertas de sistema ----------------------------------------------

@router.post("/alerts/system", dependencies=[Depends(require_internal_key)])
async def alerts_system(
    payload: AlertSystemIn,
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Alerta de sistema para los administradores. `error_notify`."""
    from app.modules.notifications.service import notify_admins

    created = await notify_admins(
        session,
        kind="alerta_sistema",
        payload={"workflow": payload.workflow, "message": payload.message},
        dedup_key=f"alerta_sistema:{payload.workflow}:{payload.message}",
    )
    await log_run(session, payload.workflow, status="error", detail={"message": payload.message})
    return {"created": created}


# --- AF-06: seguimiento N2 ---------------------------------------------------

@router.post("/campaigns/followups", dependencies=[Depends(require_internal_key)])
async def campaigns_followups(
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Recordatorio único por empresa tras `followup_days` (`followups_n2`)."""
    from app.modules.campaigns.service import run_followups

    scheduled = await run_followups(session)
    await log_run(session, "followups_n2", processed=scheduled)
    return {"scheduled": scheduled}


# --- Salud ------------------------------------------------------------------

@router.get("/health", dependencies=[Depends(require_internal_key)])
async def internal_health(session: AsyncSession = Depends(get_session)) -> dict:
    """Latido para `health_check` (docs/04 §6.6)."""
    await log_run(session, "health_check")
    db_ok = True
    try:
        await session.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001 - la salud reporta, no lanza
        db_ok = False

    heartbeat = (await session.execute(
        select(func.max(AutomationRun.created_at))
        .where(AutomationRun.workflow != "health_check")
    )).scalar()
    backlog = (await session.execute(
        select(func.count()).select_from(OutboundMessage).where(
            OutboundMessage.status.in_(("en_cola", "enviando"))
        )
    )).scalar() or 0
    senders_error = (await session.execute(
        select(func.count()).select_from(SenderAccount).where(SenderAccount.status == "error")
    )).scalar() or 0
    return {
        "db": db_ok,
        "n8n_heartbeat": heartbeat.isoformat() if heartbeat else None,
        "backlog": int(backlog),
        "senders": {"en_error": int(senders_error)},
        # Los proveedores de IA (Fase 4) y los respaldos (Fase 5) se agregan con sus fases.
        "llm": None,
        "backup": None,
    }
