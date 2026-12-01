"""Endpoints internos de la Fase 2 (docs/04 §6.6): bloqueos, despacho de la
cola de envíos, PDF con claim_token, alertas de sistema y salud de automatización.

Criterios: la liberación persiste y N1 sale una sola vez; dos ejecuciones
simultáneas de despacho no reclaman el mismo mensaje; toda ruta interna exige
`X-Internal-Key`.
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update

from app.core.config import get_settings
from app.core.db import session_scope
from app.models.communication import Notification, OutboundMessage
from app.models.identity import User
from app.models.inventory import Stand
from tests.helpers import create_company, create_executive, create_lead, free_stand


def _headers() -> dict:
    return {"X-Internal-Key": get_settings().internal_api_key}


async def _free():
    return await free_stand()


async def _expire(stand_id: uuid.UUID) -> None:
    async with session_scope() as session:
        await session.execute(
            update(Stand)
            .where(Stand.id == stand_id)
            .values(hold_expires_at=datetime.now(UTC) - timedelta(minutes=1))
        )


async def _hold(stand_id: uuid.UUID, lead_id: uuid.UUID) -> None:
    from app.modules.stands.service import hold_stands

    async with session_scope() as session:
        await hold_stands(session, [stand_id], lead_id)


async def _lead_with_executive() -> tuple[uuid.UUID, uuid.UUID]:
    """(lead_id, executive_id) con ejecutivo asignado (AF-02 avisa al ejecutivo)."""
    email = await create_executive(whatsapp=f"+5917{uuid.uuid4().hex[:7]}")
    async with session_scope() as session:
        user = (await session.execute(select(User).where(User.email == email))).scalars().one()
        executive_id = user.id
    company_id = await create_company(
        contact={"full_name": "Cliente Alertas", "email": f"alerta-{uuid.uuid4().hex[:6]}@ejemplo.com"}
    )
    lead_id = await create_lead(company_id, executive_id=executive_id)
    return lead_id, executive_id


# --- AF-02: alerta y expiración de bloqueos ------------------------------------

async def test_holds_alert_deduplicada(client):
    stand_id, _code, _price = await _free()
    lead_id, _executive_id = await _lead_with_executive()
    await _hold(stand_id, lead_id)

    payload = {"lead_id": str(lead_id), "stand_ids": [str(stand_id)]}
    resp = await client.post("/v1/internal/holds/alert", json=payload, headers=_headers())
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"created": 1}

    # Deduplicada: la segunda ejecución no crea otra alerta (AF-12).
    resp = await client.post("/v1/internal/holds/alert", json=payload, headers=_headers())
    assert resp.json() == {"created": 0}


async def test_holds_expire_libera_y_encola_n1_una_vez(client):
    stand_id, _code, _price = await _free()
    lead_id, _executive_id = await _lead_with_executive()
    await _hold(stand_id, lead_id)
    await _expire(stand_id)

    resp = await client.post("/v1/internal/holds/expire", headers=_headers())
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"released": 1}

    resp = await client.post("/v1/internal/holds/expire", headers=_headers())
    assert resp.json() == {"released": 0}

    async with session_scope() as session:
        stand = await session.get(Stand, stand_id)
        assert stand is not None and stand.status == "disponible"
        mensajes = (await session.execute(
            select(OutboundMessage).where(
                OutboundMessage.kind == "nutricion", OutboundMessage.lead_id == lead_id
            )
        )).scalars().all()
        assert len(mensajes) == 1  # idempotencia N1:{lead}:{stand}
        notifs = (await session.execute(
            select(Notification).where(Notification.kind == "bloqueo_expirado")
        )).scalars().all()
        assert len(notifs) == 1


# --- AF-06/AF-08: despacho de la cola -------------------------------------------

async def _queue(kind: str = "interno", to: str = "destino@ejemplo.com",
                 key: str | None = None, **kwargs) -> uuid.UUID:
    from app.modules.outbound.service import queue_message

    company_id = await create_company()
    async with session_scope() as session:
        message = await queue_message(
            session, kind=kind, company_id=company_id, to_address=to,
            subject="Asunto", body="Cuerpo", idempotency_key=key or f"t-{uuid.uuid4().hex}",
            **kwargs,
        )
        assert message is not None
        return message.id


async def test_outbound_claim_y_resultado_exitoso(client):
    message_id = await _queue()

    resp = await client.post("/v1/internal/outbound/claim", json={"limit": 10}, headers=_headers())
    assert resp.status_code == 200, resp.text
    claimed = [m for m in resp.json() if m["id"] == str(message_id)]
    assert len(claimed) == 1
    item = claimed[0]
    assert item["claim_token"]
    assert item["sender"]["n8n_credential"] == "smtp-emc"

    # Dos ejecuciones no reclaman el mismo mensaje (claim_token único).
    resp2 = await client.post("/v1/internal/outbound/claim", json={"limit": 10}, headers=_headers())
    assert all(m["id"] != str(message_id) for m in resp2.json())

    resp = await client.post(
        f"/v1/internal/outbound/{message_id}/result",
        json={"claim_token": item["claim_token"], "status": "enviado", "error": ""},
        headers=_headers(),
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "enviado"

    async with session_scope() as session:
        message = await session.get(OutboundMessage, message_id)
        assert message is not None
        assert message.status == "enviado"
        assert message.sent_at is not None

    # El mismo claim_token ya no es válido.
    resp = await client.post(
        f"/v1/internal/outbound/{message_id}/result",
        json={"claim_token": item["claim_token"], "status": "enviado", "error": ""},
        headers=_headers(),
    )
    assert resp.status_code == 409


async def test_outbound_reintentos_y_fallo_definitivo(client):
    message_id = await _queue()
    resp = await client.post("/v1/internal/outbound/claim", json={"limit": 50}, headers=_headers())
    item = next(m for m in resp.json() if m["id"] == str(message_id))

    # Fallo 1: se reprograma con retroceso (AF-06 paso 4).
    resp = await client.post(
        f"/v1/internal/outbound/{message_id}/result",
        json={"claim_token": item["claim_token"], "status": "fallido", "error": "SMTP 421"},
        headers=_headers(),
    )
    body = resp.json()
    assert body["status"] == "en_cola"
    assert body["next_attempt_at"] is not None

    async with session_scope() as session:
        await session.execute(
            update(OutboundMessage)
            .where(OutboundMessage.id == message_id)
            .values(attempts=3, scheduled_at=datetime.now(UTC) - timedelta(minutes=1))
        )
    resp = await client.post("/v1/internal/outbound/claim", json={"limit": 50}, headers=_headers())
    item = next(m for m in resp.json() if m["id"] == str(message_id))
    resp = await client.post(
        f"/v1/internal/outbound/{message_id}/result",
        json={"claim_token": item["claim_token"], "status": "fallido", "error": "SMTP 550"},
        headers=_headers(),
    )
    assert resp.json()["status"] == "fallido"

    async with session_scope() as session:
        message = await session.get(OutboundMessage, message_id)
        assert message is not None and message.status == "fallido"


async def test_outbound_exclusion_se_rechequea_al_reclamar(client):
    """AF-15: lo excluido se vuelve a comprobar justo antes de entregar a n8n."""
    from app.modules.outbound.service import mark_suppressed

    message_id = await _queue(to="excluido@ejemplo.com")
    async with session_scope() as session:
        await mark_suppressed(session, kind="email", value="excluido@ejemplo.com",
                              reason="solicitud del cliente")

    resp = await client.post("/v1/internal/outbound/claim", json={"limit": 50}, headers=_headers())
    assert all(m["id"] != str(message_id) for m in resp.json())
    async with session_scope() as session:
        message = await session.get(OutboundMessage, message_id)
        assert message is not None and message.status == "omitido"


async def test_documents_pdf_exige_claim_token(client):
    """El PDF solo se entrega para un mensaje reclamado (dispatch_outbound)."""
    from tests.test_public import _form, _free_stand_id, _rubro_id

    await create_executive()
    rubro_id = await _rubro_id()
    stand_id = await _free_stand_id()
    resp = await client.post(
        "/v1/public/requests",
        json=_form(rubro_id, stand_id, f"doc-{uuid.uuid4().hex[:6]}@ejemplo.com"),
        headers={"Idempotency-Key": f"req-{uuid.uuid4().hex}"},
    )
    assert resp.status_code == 201, resp.text

    resp = await client.post("/v1/internal/outbound/claim", json={"limit": 50}, headers=_headers())
    items = [m for m in resp.json() if m.get("document_id")]
    assert len(items) == 1
    item = items[0]

    pdf = await client.get(
        f"/v1/internal/documents/{item['document_id']}/pdf",
        params={"claim_token": item["claim_token"]},
        headers=_headers(),
    )
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")

    malo = await client.get(
        f"/v1/internal/documents/{item['document_id']}/pdf",
        params={"claim_token": str(uuid.uuid4())},
        headers=_headers(),
    )
    assert malo.status_code == 404


# --- AF-12: alertas de sistema --------------------------------------------------

async def test_alerts_system_deduplicada(client):
    payload = {"workflow": "dispatch_outbound", "message": "SMTP caído (prueba)"}
    resp = await client.post("/v1/internal/alerts/system", json=payload, headers=_headers())
    assert resp.status_code == 200, resp.text
    assert resp.json()["created"] >= 1  # una por administrador activo

    resp = await client.post("/v1/internal/alerts/system", json=payload, headers=_headers())
    assert resp.json() == {"created": 0}


# --- Salud de automatización -----------------------------------------------------

async def test_health_automation_responde_ok(client):
    # Cualquier llamada interna deja latido (automation_runs).
    await client.post("/v1/internal/holds/expire", headers=_headers())
    resp = await client.get("/health/automation")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
