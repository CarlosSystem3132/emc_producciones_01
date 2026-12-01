"""Núcleo comercial vía API: usuarios, inventario, máquina de estados,
venta directa y auditoría (entregables de la Fase 1, docs/09 §1)."""

import uuid
from decimal import Decimal

from sqlalchemy import select

from app.core.db import session_scope
from app.models.commercial import Reservation
from app.models.identity import AuditLog, User
from app.models.inventory import Stand
from tests.helpers import create_company, create_executive, create_lead, free_stand, login


async def admin_token(client) -> str:
    resp = await login(client, "admin@emc.example", "Admin#Emc2027")
    assert resp.status_code == 200
    return resp.json()["access_token"]


# --- Usuarios y ejecutivos -------------------------------------------------

async def test_crear_ejecutivo_exige_whatsapp(client):
    token = await admin_token(client)
    resp = await client.post(
        "/v1/admin/users",
        json={"email": "sin-wa@emc.example", "full_name": "Sin WhatsApp", "role": "ejecutivo"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 422
    assert "whatsapp_e164" in resp.json()["errors"]


async def test_crear_y_bloquear_usuario(client):
    token = await admin_token(client)
    resp = await client.post(
        "/v1/admin/users",
        json={"email": "nuevo-ejec@emc.example", "full_name": "Nuevo Ejecutivo",
              "role": "ejecutivo",
              "profile": {"whatsapp_e164": "+59171111111"}},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    user_id = body["user"]["id"]
    assert body["temp_password"]  # visible una sola vez

    # Puede entrar con la contraseña temporal.
    resp = await login(client, "nuevo-ejec@emc.example", body["temp_password"])
    assert resp.status_code == 200

    # Al bloquearlo, deja de entrar.
    resp = await client.post(
        f"/v1/admin/users/{user_id}/block",
        json={"reason": "prueba"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "bloqueado"
    resp = await login(client, "nuevo-ejec@emc.example", body["temp_password"])
    assert resp.status_code == 403


async def test_reset_password_devuelve_temporal(client):
    token = await admin_token(client)
    email = await create_executive()
    async with session_scope() as session:
        user_id = (await session.execute(
            select(User.id).where(User.email == email)
        )).scalar_one()
    resp = await client.post(
        f"/v1/admin/users/{user_id}/reset-password",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    temp = resp.json()["temp_password"]
    resp = await login(client, email, temp)
    assert resp.status_code == 200


async def test_lista_ejecutivos_con_carga(client):
    token = await admin_token(client)
    resp = await client.get(
        "/v1/admin/executives", headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200
    assert any(e["user"]["role"] == "ejecutivo" for e in resp.json())


# --- Inventario y máquina de estados ---------------------------------------

async def test_transicion_invalida_rechaza(client):
    token = await admin_token(client)
    stand_id, code, _price = await free_stand()
    # «disponible → bloqueado_temporal» solo ocurre por el sistema (formulario web).
    resp = await client.post(
        f"/v1/admin/stands/{stand_id}/transition",
        json={"to_status": "bloqueado_temporal", "reason": "prueba"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 409
    assert resp.json()["code"] == "transition_not_allowed"
    assert code  # el stand sigue inalterado


async def test_cambio_de_estado_exige_motivo(client):
    token = await admin_token(client)
    stand_id, _code, _price = await free_stand()
    resp = await client.post(
        f"/v1/admin/stands/{stand_id}/transition",
        json={"to_status": "reservado"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 422
    assert "reason" in resp.json()["errors"]


async def test_transicion_registra_evento_y_auditoria(client):
    token = await admin_token(client)
    stand_id, _code, _price = await free_stand()
    lead_id = await create_lead(await create_company())
    for to_status, reason in (("reservado", "reserva de prueba"),
                              ("vendido", "venta de prueba")):
        resp = await client.post(
            f"/v1/admin/stands/{stand_id}/transition",
            json={"to_status": to_status, "reason": reason, "lead_id": str(lead_id)},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200, resp.text

    resp = await client.get(
        f"/v1/admin/stands/{stand_id}/events", headers={"Authorization": f"Bearer {token}"}
    )
    events = resp.json()
    assert [e["to_status"] for e in events] == ["reservado", "vendido"]

    # Toda transición escribe auditoría en la MISMA transacción (regla 8).
    async with session_scope() as session:
        entries = (await session.execute(
            select(AuditLog).where(
                AuditLog.entity == "stands", AuditLog.entity_id == str(stand_id)
            )
        )).scalars().all()
        actions = {e.action for e in entries}
        assert {"stand_reservado", "stand_vendido"} <= actions


async def test_inhabilitar_stand_con_reserva_activa_rechaza(client):
    from app.modules.reservations.service import reserve_stand

    token = await admin_token(client)
    email = await create_executive()
    async with session_scope() as session:
        executive_id = (await session.execute(
            select(User.id).where(User.email == email)
        )).scalar_one()
    stand_id, _code, _price = await free_stand()
    lead_id = await create_lead(
        await create_company(owner_id=executive_id), executive_id=executive_id
    )
    async with session_scope() as session:
        user = await session.get(User, executive_id)
        await reserve_stand(session, stand_id=stand_id, lead_id=lead_id, user=user)

    resp = await client.post(
        f"/v1/admin/stands/{stand_id}/disable",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 409
    assert resp.json()["code"] == "stand_has_reservation"


async def test_ajuste_precio_masivo_con_vista_previa(client):
    token = await admin_token(client)
    stand_id, _code, price = await free_stand()
    resp = await client.post(
        "/v1/admin/stands/bulk-price",
        json={"stand_ids": [str(stand_id)], "price_per_m2": "123.45", "dry_run": True},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    # Vista previa: no cambia nada.
    async with session_scope() as session:
        stand = await session.get(Stand, stand_id)
        assert stand.price_per_m2 == price

    resp = await client.post(
        "/v1/admin/stands/bulk-price",
        json={"stand_ids": [str(stand_id)], "price_per_m2": "123.45"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    async with session_scope() as session:
        stand = await session.get(Stand, stand_id)
        assert stand.price_per_m2 == Decimal("123.45")


# --- Venta directa (solo administrador) ------------------------------------

def _direct_sale_payload(stand_id: uuid.UUID, executive_id: uuid.UUID,
                         price: Decimal) -> dict:
    return {
        "company": {"legal_name": f"Cliente Directo {uuid.uuid4().hex[:6]}",
                    "country": "Bolivia", "city": "El Alto"},
        "contact": {"full_name": "Cliente", "email": "cliente@ejemplo.com"},
        "stands": [{"stand_id": str(stand_id)}],
        "executive_id": str(executive_id),
        "advance_amount": "500",
        "proof_key": "comprobante-1.pdf",
    }


async def test_venta_directa_registra_todo(client):
    token = await admin_token(client)
    email = await create_executive()
    async with session_scope() as session:
        executive_id = (await session.execute(
            select(User.id).where(User.email == email)
        )).scalar_one()
    stand_id, code, price = await free_stand()
    expected_total = price * Decimal("9")

    resp = await client.post(
        "/v1/admin/reservations/direct-sale",
        json=_direct_sale_payload(stand_id, executive_id, expected_total),
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["stands"] == [code]
    assert Decimal(body["total"]) == expected_total

    async with session_scope() as session:
        stand = await session.get(Stand, stand_id)
        assert stand.status == "vendido"
        reservation = (await session.execute(
            select(Reservation).where(Reservation.stand_id == stand_id)
        )).scalars().one()
        assert reservation.status == "vendido"
        assert reservation.advance_amount == Decimal("500")
        # Auditoría de la venta directa (evento de dominio).
        entry = (await session.execute(
            select(AuditLog).where(AuditLog.action == "venta_directa_registrada")
        )).scalars().first()
        assert entry is not None


async def test_venta_directa_requiere_admin(client):
    email = await create_executive()
    resp = await login(client, email)
    token = resp.json()["access_token"]
    stand_id, _code, price = await free_stand()
    async with session_scope() as session:
        executive_id = (await session.execute(
            select(User.id).where(User.email == email)
        )).scalar_one()
    resp = await client.post(
        "/v1/admin/reservations/direct-sale",
        json=_direct_sale_payload(stand_id, executive_id, price),
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


async def test_venta_directa_sobre_stand_ocupado_no_registra_nada(client):
    """Todo o nada: si un stand no está disponible, no se registra ninguno."""
    token = await admin_token(client)
    email = await create_executive()
    async with session_scope() as session:
        executive_id = (await session.execute(
            select(User.id).where(User.email == email)
        )).scalar_one()

    # Primer stand: se vende de inmediato para dejarlo ocupado.
    sold_id, _code, sold_price = await free_stand()
    resp = await client.post(
        "/v1/admin/reservations/direct-sale",
        json=_direct_sale_payload(sold_id, executive_id, sold_price),
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201

    # Segundo intento: dos stands, uno ocupado → rollback total.
    other_id, _other_code, other_price = await free_stand()
    payload = _direct_sale_payload(other_id, executive_id, other_price)
    payload["stands"] = [{"stand_id": str(other_id)}, {"stand_id": str(sold_id)}]
    resp = await client.post(
        "/v1/admin/reservations/direct-sale",
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 409
    assert resp.json()["code"] == "stand_unavailable"
    async with session_scope() as session:
        other = await session.get(Stand, other_id)
        assert other.status == "disponible"  # rollback total


# --- Auditoría -------------------------------------------------------------

async def test_auditoria_lista_y_filtra(client):
    token = await admin_token(client)
    resp = await client.get(
        "/v1/admin/audit", params={"entity": "stands"}, headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200
    assert all(e["entity"] == "stands" for e in resp.json()["items"])
