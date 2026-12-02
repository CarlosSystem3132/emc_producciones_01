"""Pantallas de apoyo del panel: perfil del ejecutivo, reservas propias,
dashboard del administrador (§3.1) y Presidencia (§5, solo lectura)."""


from sqlalchemy import select

from app.core.db import session_scope
from app.models.identity import User
from tests.helpers import (
    create_company,
    create_executive,
    create_lead,
    free_stand,
    login,
)


async def _token(client, email: str, password: str = "Prueba#Emc2027") -> str:
    resp = await login(client, email, password)
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


async def _admin_token(client) -> str:
    resp = await login(client, "admin@emc.example", "Admin#Emc2027")
    return resp.json()["access_token"]


# --- Perfil del ejecutivo (docs/03 §4.11) ----------------------------------

async def test_perfil_propio_legible(client):
    email = await create_executive()
    token = await _token(client, email)
    resp = await client.get("/v1/exec/profile", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["email"] == email
    assert body["whatsapp_e164"].startswith("+")
    assert body["accepts_assignments"] is True


async def test_perfil_se_actualiza(client):
    email = await create_executive()
    token = await _token(client, email)
    resp = await client.put(
        "/v1/exec/profile",
        json={"full_name": "Nombre Nuevo", "job_title": "Gerente Comercial",
              "experience": "5 años en ferias"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["full_name"] == "Nombre Nuevo"
    assert body["job_title"] == "Gerente Comercial"
    assert body["experience"] == "5 años en ferias"


async def test_perfil_cambio_de_whatsapp_exige_admin(client):
    """El WhatsApp aparece en documentos: su cambio lo confirma el administrador."""
    email = await create_executive()
    token = await _token(client, email)
    resp = await client.put(
        "/v1/exec/profile",
        json={"whatsapp_e164": "+59179999999"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 422
    assert "administrador" in resp.json()["errors"]["whatsapp_e164"]


# --- Reservas propias (docs/03 §4.6) ---------------------------------------

async def test_reservas_solo_las_propias(client):
    from app.modules.reservations.service import reserve_stand

    email_a = await create_executive()
    email_b = await create_executive()
    async with session_scope() as session:
        exec_b = (await session.execute(
            select(User.id).where(User.email == email_b)
        )).scalar_one()
        exec_a = (await session.execute(
            select(User.id).where(User.email == email_a)
        )).scalar_one()

    # Reserva ajena (de B).
    lead_b = await create_lead(await create_company(owner_id=exec_b), executive_id=exec_b)
    stand_b, _code_b, _price_b = await free_stand()
    async with session_scope() as session:
        user_b = await session.get(User, exec_b)
        await reserve_stand(session, stand_id=stand_b, lead_id=lead_b, user=user_b)

    # Reserva propia (de A).
    lead_a = await create_lead(await create_company(owner_id=exec_a), executive_id=exec_a)
    stand_a, code_a, _price_a = await free_stand()
    async with session_scope() as session:
        user_a = await session.get(User, exec_a)
        await reserve_stand(session, stand_id=stand_a, lead_id=lead_a, user=user_a)

    token = await _token(client, email_a)
    resp = await client.get("/v1/exec/reservations", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert [i["stand_code"] for i in items] == [code_a]
    assert items[0]["company_name"]
    assert items[0]["lead_code"].startswith("EMC-")


# --- Dashboard del administrador (docs/03 §3.1) ----------------------------

async def test_dashboard_admin_completo(client):
    token = await _admin_token(client)
    resp = await client.get("/v1/admin/dashboard", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["ocupacion"]["total"] == 52
    assert set(body["ocupacion"]["por_estado"]) <= {
        "disponible", "bloqueado_temporal", "reservado", "vendido"
    }
    assert body["ventas"]["monto_vendido"] >= 0
    assert body["ventas"]["anticipos"] >= 0
    assert isinstance(body["embudo"], dict)
    assert set(body["leads_nuevos"]) == {"hoy", "semana", "sin_primer_contacto"}
    assert isinstance(body["carga_por_ejecutivo"], list)
    assert body["alertas"]["sin_leer"] >= 0
    assert "leads_por_rubro" in body["graficos"]
    assert "leads_por_pais" in body["graficos"]


async def test_dashboard_admin_excluye_a_ejecutivos(client):
    email = await create_executive()
    token = await _token(client, email)
    resp = await client.get("/v1/admin/dashboard", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 403


# --- Presidencia (docs/03 §5, solo lectura) --------------------------------

async def test_presidencia_dashboard_y_ranking(client):
    resp = await login(client, "presidencia@emc.example", "Presi#Emc2027")
    token = resp.json()["access_token"]
    resp = await client.get("/v1/presidencia/dashboard", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["ocupacion"]["total"] == 52
    assert isinstance(body["ranking_ejecutivos"], list)
    assert all("monto_vendido" in e for e in body["ranking_ejecutivos"])

    resp = await client.get("/v1/presidencia/executives", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert all("abiertas" in e and "ventas" in e for e in resp.json())

    resp = await client.get("/v1/presidencia/announcements", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200


async def test_presidencia_es_solo_lectura(client):
    """Ningún endpoint de presidencia cambia estados: todos son GET."""
    resp = await login(client, "presidencia@emc.example", "Presi#Emc2027")
    token = resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    # Un POST hacia las rutas de presidencia no existe (405/404), nunca muta.
    resp = await client.post("/v1/presidencia/dashboard", json={}, headers=headers)
    assert resp.status_code in (404, 405)


async def test_ejecutivo_no_accede_a_presidencia(client):
    email = await create_executive()
    token = await _token(client, email)
    resp = await client.get("/v1/presidencia/dashboard", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 403
