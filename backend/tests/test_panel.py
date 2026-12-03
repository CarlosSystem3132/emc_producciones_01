"""Panel del ejecutivo y administración de la Fase 2: notificaciones,
inicio del ejecutivo y preguntas frecuentes (docs/03 §3.18, §4.1, §4.9)."""

import uuid

from sqlalchemy import select

from app.core.db import session_scope
from app.models.communication import Notification
from tests.helpers import create_executive, login


async def _admin_token(client) -> str:
    resp = await login(client, "admin@emc.example", "Admin#Emc2027")
    assert resp.status_code == 200
    return resp.json()["access_token"]


async def _exec_login(client) -> tuple[str, str]:
    """(token, email) de un ejecutivo nuevo."""
    from tests.helpers import DEFAULT_PASSWORD

    email = await create_executive(whatsapp=f"+5917{uuid.uuid4().hex[:7]}")
    resp = await login(client, email, DEFAULT_PASSWORD)
    assert resp.status_code == 200
    return resp.json()["access_token"], email


# --- Notificaciones (docs/03 §4.9) ------------------------------------------------

async def test_notificaciones_del_ejecutivo(client):
    from tests.helpers import DEFAULT_PASSWORD

    email = await create_executive(whatsapp=f"+5917{uuid.uuid4().hex[:7]}")
    async with session_scope() as session:
        from app.models.identity import User

        user = (await session.execute(select(User).where(User.email == email))
                ).scalars().one()
        session.add(Notification(user_id=user.id, kind="lead_asignado", payload={"lead": "EMC-1"}))
        session.add(Notification(user_id=user.id, kind="bloqueo_expirado", payload={}))

    resp = await login(client, email, DEFAULT_PASSWORD)
    token = resp.json()["access_token"]
    resp = await client.get("/v1/exec/notifications",
                            headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    page = resp.json()
    assert len(page["items"]) == 2
    assert page["items"][0]["read_at"] is None

    notif_id = page["items"][0]["id"]
    resp = await client.post(
        f"/v1/exec/notifications/{notif_id}/read",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.json() == {"leido": True}

    resp = await client.post("/v1/exec/notifications/read-all",
                             headers={"Authorization": f"Bearer {token}"})
    assert resp.json() == {"marcadas": 1}


# --- Inicio del ejecutivo (docs/03 §4.1) ------------------------------------------

async def test_inicio_del_ejecutivo(client):
    token, _email = await _exec_login(client)
    resp = await client.get("/v1/exec/home", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    body = resp.json()
    assert {"oportunidades_activas", "nuevas_sin_contactar", "propuestas_enviadas",
            "reservadas", "vendidas", "monto_vendido"} <= set(body["tarjetas"])
    assert "proximas" in body["hoy"]
    assert {"oportunidades_sin_actividad", "bloqueos_por_expirar",
            "notificaciones_sin_leer"} <= set(body["alertas"])


# --- Preguntas frecuentes (docs/03 §3.18) ------------------------------------------

async def test_faq_admin_crud_y_prueba(client):
    admin = await _admin_token(client)
    auth = {"Authorization": f"Bearer {admin}"}
    resp = await client.post(
        "/v1/admin/faq",
        json={
            "question": f"¿Pregunto por el parking? {uuid.uuid4().hex[:4]}",
            "answer": "El polideportivo cuenta con estacionamiento.",
            "keywords": ["parking", "estacionamiento", "auto"],
        },
        headers=auth,
    )
    assert resp.status_code == 201, resp.text
    item = resp.json()
    assert item["active"] is True

    resp = await client.post("/v1/admin/faq/test",
                             json={"message": "Quiero información sobre parking y estacionamiento"},
                             headers=auth)
    assert resp.status_code == 200
    matched = resp.json()["matched"]
    assert matched is not None and matched["id"] == item["id"]

    resp = await client.delete(f"/v1/admin/faq/{item['id']}", headers=auth)
    assert resp.json()["active"] is False

    resp = await client.post("/v1/admin/faq/test", json={"message": "parking"}, headers=auth)
    assert resp.json()["matched"] is None


# --- Ficha de la oportunidad (docs/03 §4.2 y §4.4) -------------------------------

async def test_ficha_trae_contacto_y_linea_de_tiempo(client):
    """La fila de «Mis oportunidades» muestra el contacto (§4.2) y la ficha
    expone la línea de tiempo unificada (§4.4)."""
    from app.models.identity import User
    from tests.helpers import create_company, create_lead, free_stand

    token, email = await _exec_login(client)
    headers = {"Authorization": f"Bearer {token}"}

    async with session_scope() as session:
        owner_id = (await session.execute(
            select(User).where(User.email == email)
        )).scalar_one().id
    company_id = await create_company(
        owner_id=owner_id,
        legal_name=f"Empresa Ficha {uuid.uuid4().hex[:6]}",
        contact={"full_name": "Persona Ficha", "email": f"ficha-{uuid.uuid4().hex[:6]}@x.com",
                 "whatsapp": "+59171111111"},
    )
    lead_id = await create_lead(company_id, executive_id=owner_id)
    await free_stand()

    # La lista incluye el contacto de la fila (§4.2).
    resp = await client.get("/v1/exec/leads", headers=headers)
    assert resp.status_code == 200
    fila = next(i for i in resp.json()["items"] if i["id"] == str(lead_id))
    assert fila["contact_name"] == "Persona Ficha"
    assert fila["contact_email"].endswith("@x.com")
    assert fila["contact_whatsapp"] == "+59171111111"
    # Registrar actividad + primer contacto → aparecen en la línea de tiempo.
    resp = await client.post(
        f"/v1/exec/leads/{lead_id}/activities",
        json={"type": "llamada", "summary": "Llamé a la empresa", "next_action_at": None},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    resp = await client.post(f"/v1/exec/leads/{lead_id}/first-contact", json={}, headers=headers)
    assert resp.status_code == 200

    resp = await client.get(f"/v1/exec/leads/{lead_id}/timeline", headers=headers)
    assert resp.status_code == 200
    linea = resp.json()
    assert linea, "la línea de tiempo no puede estar vacía"
    kinds = {e["kind"] for e in linea}
    assert "actividad" in kinds
    # Orden: de la más reciente a la más antigua.
    marcas = [e["at"] for e in linea]
    assert marcas == sorted(marcas, reverse=True)
    assert all({"id", "kind", "at", "title", "detail", "actor"} <= set(e) for e in linea)
    assert any("Llamé a la empresa" in e["title"] for e in linea)

    # El código del lead sigue expuesto para el encabezado de la ficha.
    resp = await client.get(f"/v1/exec/leads/{lead_id}", headers=headers)
    assert resp.json()["code"].startswith("EMC-")

    # Un ejecutivo sin la cartera no ve la línea de tiempo de otro.
    other, _ = await _exec_login(client)
    resp = await client.get(
        f"/v1/exec/leads/{lead_id}/timeline", headers={"Authorization": f"Bearer {other}"}
    )
    assert resp.status_code == 403
