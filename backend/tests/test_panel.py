"""Panel del ejecutivo y administración de la Fase 2: comunicados,
notificaciones, inicio del ejecutivo y preguntas frecuentes (docs/03 §3.18–3.19,
§4.1, §4.9)."""

import uuid

from sqlalchemy import select

from app.core.db import session_scope
from app.models.communication import Notification, OutboundMessage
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


# --- Comunicados (docs/03 §3.19, AF-16) ------------------------------------------

async def test_comunicado_publica_notifica_y_se_lee(client):
    admin = await _admin_token(client)
    token_exec, email_exec = await _exec_login(client)

    resp = await client.post(
        "/v1/admin/announcements",
        json={
            "title": "Reunión de lanzamiento",
            "body": "Nos reunimos el viernes para coordinar la expo.",
            "audience": "todos",
            "priority": "alta",
        },
        headers={"Authorization": f"Bearer {admin}"},
    )
    assert resp.status_code == 201, resp.text
    ann = resp.json()

    # El ejecutivo lo ve como vigente y sin leer.
    resp = await client.get("/v1/exec/announcements",
                            headers={"Authorization": f"Bearer {token_exec}"})
    assert resp.status_code == 200
    vigentes = [a for a in resp.json() if a["id"] == ann["id"]]
    assert len(vigentes) == 1
    assert vigentes[0]["leido"] is False

    # Prioridad alta → también correo interno en la cola (AF-16).
    async with session_scope() as session:
        mensajes = (await session.execute(
            select(OutboundMessage).where(
                OutboundMessage.kind == "interno",
                OutboundMessage.to_address == email_exec,
                OutboundMessage.subject == f"Comunicado: {ann['title']}",
            )
        )).scalars().all()
        assert len(mensajes) == 1

    resp = await client.post(
        f"/v1/exec/announcements/{ann['id']}/read",
        headers={"Authorization": f"Bearer {token_exec}"},
    )
    assert resp.json() == {"leido": True}

    resp = await client.get(
        f"/v1/admin/announcements/{ann['id']}/reads",
        headers={"Authorization": f"Bearer {admin}"},
    )
    assert resp.status_code == 200
    assert resp.json()["total"] == 1


async def test_comunicado_archivado_deja_de_verse(client):
    admin = await _admin_token(client)
    token_exec, _email = await _exec_login(client)
    resp = await client.post(
        "/v1/admin/announcements",
        json={"title": "Aviso temporal", "body": "Texto", "audience": "todos",
              "priority": "normal"},
        headers={"Authorization": f"Bearer {admin}"},
    )
    ann = resp.json()
    await client.post(
        f"/v1/admin/announcements/{ann['id']}/archive",
        headers={"Authorization": f"Bearer {admin}"},
    )
    resp = await client.get("/v1/exec/announcements",
                            headers={"Authorization": f"Bearer {token_exec}"})
    assert all(a["id"] != ann["id"] for a in resp.json())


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
    assert isinstance(body["comunicados"], list)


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
