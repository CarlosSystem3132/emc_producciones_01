"""Pruebas de la Fase 3: campañas, exclusión y seguimiento N2 (AF-06 y AF-15).

Criterios de `docs/06`: ninguna empresa recibe dos invitaciones de la misma
campaña; ninguna empresa excluida recibe correo; el seguimiento N2 programa un
único recordatorio por empresa.
"""

import uuid
from datetime import datetime, timedelta

from tests.helpers import login


async def _admin_token(client) -> str:
    resp = await login(client, "admin@emc.example", "Admin#Emc2027")
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _internal_key() -> str:
    from app.core.config import get_settings

    return get_settings().internal_api_key


async def _invitacion_version(client, token: str) -> str:
    resp = await client.get(
        "/v1/admin/templates", params={"kind": "invitacion"},
        headers={"Authorization": f"Bearer {token}"},
    )
    templates = [t for t in resp.json() if t["status"] == "activa"]
    assert templates
    return templates[0]["current_version_id"]


async def _company_with_email(client, token: str, name: str, email: str) -> dict:
    from tests.helpers import create_company

    company_id = await create_company(
        legal_name=name,
        contact={"full_name": "Contacto Prueba", "position": "Gerente",
                 "email": email, "whatsapp": f"+5917{uuid.uuid4().int % 10**9:09d}"},
    )
    return {"id": str(company_id), "legal_name": name}


async def _clear_outbound() -> None:
    """Limpia los mensajes de ESTAS pruebas al final: la cola se comparte por
    sesión y los mensajes en cola interferirían con las pruebas de despacho."""
    from sqlalchemy import or_, update

    from app.core.db import session_scope
    from app.models.communication import OutboundMessage

    async with session_scope() as session:
        await session.execute(
            update(OutboundMessage)
            .where(
                OutboundMessage.status.in_(("en_cola", "enviando")),
                or_(
                    OutboundMessage.campaign_id.isnot(None),
                    OutboundMessage.idempotency_key.like("followup:%"),
                    OutboundMessage.idempotency_key.like("prueba%"),
                ),
            )
            .values(status="cancelado")
        )


async def _campaign(client, token: str, **overrides) -> dict:
    version_id = await _invitacion_version(client, token)
    payload = {
        "name": "Campaña de prueba",
        "segment": {"estado": "prospecto"},
        "template_version_id": version_id,
        "daily_cap": 50,
        "batch_size": 8,
        "interval_min": 20,
        "interval_max": 40,
    }
    payload.update(overrides)
    resp = await client.post(
        "/v1/admin/campaigns", json=payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def test_segmento_con_exclusiones(client):
    token = await _admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    await _company_with_email(client, token, "Elegible S.A.", "elegible@elegible.example")
    # Sin correo válido.
    resp = await client.post(
        "/v1/admin/companies",
        json={"legal_name": "Sin Correo S.A.", "country": "Bolivia",
              "status": "prospecto"},
        headers=headers,
    )
    assert resp.status_code == 201
    # No contactar.
    blocked = await _company_with_email(client, token, "Bloqueada S.A.", "bloq@bloqueada.example")
    resp = await client.post(
        f"/v1/admin/companies/{blocked['id']}/do-not-contact",
        json={"reason": "Lo pidió"}, headers=headers,
    )
    assert resp.status_code in (200, 204)

    campaign = await _campaign(client, token)
    resp = await client.post(
        f"/v1/admin/campaigns/{campaign['id']}/preview", headers=headers
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert any(r["email"] == "elegible@elegible.example" for r in body["eligible"])
    reasons = {r["company"]: r["reason"] for r in body["excluded"]}
    assert reasons.get("Sin Correo S.A.") == "sin_correo_valido"
    assert reasons.get("Bloqueada S.A.") == "no_contactar"


async def test_programacion_idempotente_sin_dobles_invitaciones(client):
    token = await _admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    await _company_with_email(client, token, "Doble S.A.", "doble@doble.example")
    campaign = await _campaign(client, token)
    resp = await client.post(
        f"/v1/admin/campaigns/{campaign['id']}/schedule", headers=headers
    )
    assert resp.status_code == 200, resp.text
    first = resp.json()
    assert first["scheduled"] >= 1
    resp = await client.post(
        f"/v1/admin/campaigns/{campaign['id']}/schedule", headers=headers
    )
    # Re-programar no duplica: la clave de idempotencia es {campaña}:{empresa}:{plantilla}.
    assert resp.json()["scheduled"] == 0
    from sqlalchemy import select

    from app.core.db import session_scope
    from app.models.communication import OutboundMessage

    async with session_scope() as session:
        messages = (await session.execute(
            select(OutboundMessage).where(
                OutboundMessage.campaign_id == uuid.UUID(campaign["id"]),
                OutboundMessage.kind == "invitacion",
            )
        )).scalars().all()
    companies = [str(m.company_id) for m in messages]
    # AF-06: ninguna empresa recibe dos invitaciones de la misma campaña.
    assert len(companies) == len(set(companies))
    await _clear_outbound()


async def test_lista_de_exclusion_bloquea_envios(client):
    token = await _admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    await _company_with_email(client, token, "Excluida S.A.", "excluida@excluida.example")
    resp = await client.post(
        "/v1/admin/suppression",
        json={"kind": "email", "value": "excluida@excluida.example", "reason": "Baja"},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    campaign = await _campaign(client, token)
    resp = await client.post(
        f"/v1/admin/campaigns/{campaign['id']}/preview", headers=headers
    )
    body = resp.json()
    assert not any(r["email"] == "excluida@excluida.example" for r in body["eligible"])
    excluded = {r["email"]: r["reason"] for r in body["excluded"]}
    assert excluded.get("excluida@excluida.example") == "lista_de_exclusion"
    # Quitar la entrada vuelve a habilitar (AF-15).
    entries = await client.get("/v1/admin/suppression", headers=headers)
    entry_id = next(e["id"] for e in entries.json() if e["value"] == "excluida@excluida.example")
    resp = await client.delete(f"/v1/admin/suppression/{entry_id}", headers=headers)
    assert resp.status_code == 200


async def test_seguimiento_n2_unico(client):
    from app.core.db import session_scope
    from app.models.communication import OutboundMessage

    token = await _admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    await _company_with_email(client, token, "Seguimiento S.A.", "seg@seguimiento.example")
    campaign = await _campaign(client, token, followup_days=5)
    resp = await client.post(
        f"/v1/admin/campaigns/{campaign['id']}/schedule", headers=headers
    )
    assert resp.status_code == 200, resp.text

    # Envejece el envío: enviado hace 6 días.
    async with session_scope() as session:
        from sqlalchemy import select

        messages = (await session.execute(
            select(OutboundMessage).where(OutboundMessage.campaign_id == uuid.UUID(campaign["id"]))
        )).scalars().all()
        for message in messages:
            message.status = "enviado"
            message.sent_at = datetime.now() - timedelta(days=6)

    resp = await client.post("/v1/internal/campaigns/followups", headers={
        "X-Internal-Key": _internal_key(),
    })
    assert resp.status_code == 200, resp.text
    assert resp.json()["scheduled"] >= 1
    # Una sola vez por empresa: repetir no programa más.
    resp = await client.post("/v1/internal/campaigns/followups", headers={
        "X-Internal-Key": _internal_key(),
    })
    assert resp.json()["scheduled"] == 0
    await _clear_outbound()


async def test_cancelar_envio_y_cuenta_de_prueba(client):
    token = await _admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    await _company_with_email(client, token, "Cola S.A.", "cola@cola.example")
    campaign = await _campaign(client, token)
    resp = await client.post(
        f"/v1/admin/campaigns/{campaign['id']}/schedule", headers=headers
    )
    assert resp.status_code == 200
    resp = await client.get("/v1/admin/outbound", params={"status": "en_cola"}, headers=headers)
    pending = [m for m in resp.json() if m["kind"] == "invitacion"]
    assert pending
    resp = await client.post(
        f"/v1/admin/outbound/{pending[0]['id']}/cancel", headers=headers
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "cancelado"

    # Cuentas de envío: alta y prueba (mensaje interno en cola).
    resp = await client.post(
        "/v1/admin/sender-accounts",
        json={"email": "ventas@emc.example", "n8n_credential": "SMTP EMC"},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    account_id = resp.json()["id"]
    resp = await client.post(
        f"/v1/admin/sender-accounts/{account_id}/test",
        json={"to_address": "admin@emc.example"}, headers=headers,
    )
    assert resp.status_code == 200, resp.text
    await _clear_outbound()
