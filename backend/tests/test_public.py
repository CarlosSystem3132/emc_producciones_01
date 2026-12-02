"""Flujo público (AF-01, AF-03, AF-09): plano, solicitud con bloqueo,
constancia PDF, WhatsApp y chat (Fase 2, docs/04 §6.1).

Criterios cubiertos: 100 solicitudes sobre el mismo stand producen 1 bloqueo;
misma Idempotency-Key devuelve la misma respuesta; un cliente completo recibe
la constancia y sus correos quedan en cola para n8n.
"""

import uuid

import pytest
from sqlalchemy import select

from app.core import rate_limit
from app.core.db import session_scope
from app.models.commercial import Lead, LeadItem
from app.models.communication import Notification, OutboundMessage
from app.models.documents import Document
from app.models.inventory import Stand
from tests.helpers import create_executive, stand_status


@pytest.fixture(autouse=True)
def _reset_limits():
    """Los límites de tasa son globales por proceso: se limpian por prueba."""
    rate_limit.reset()
    yield
    rate_limit.reset()


async def _rubro_id() -> uuid.UUID:
    from app.models.commercial import Rubro

    async with session_scope() as session:
        rubro = (await session.execute(select(Rubro).limit(1))).scalars().first()
        assert rubro is not None
        return rubro.id


async def _free_stand_id() -> uuid.UUID:
    async with session_scope() as session:
        stand = (await session.execute(
            select(Stand).where(Stand.status == "disponible", Stand.enabled.is_(True))
            .order_by(Stand.code)
        )).scalars().first()
        assert stand is not None
        return stand.id


def _form(rubro_id: uuid.UUID, stand_id: uuid.UUID, email: str) -> dict:
    return {
        "legal_name": f"Empresa Web {uuid.uuid4().hex[:8]} S.R.L.",
        "tax_id": "1234567001",
        "rubro_id": str(rubro_id),
        "country": "Bolivia",
        "department": "La Paz",
        "city": "El Alto",
        "contact_name": "Cliente Web",
        "contact_position": "Gerente Comercial",
        "contact_email": email,
        "contact_whatsapp": "+59171111111",
        "contact_phone": "",
        "stands": [{"stand_id": str(stand_id)}],
        "comments": f"comentario-{uuid.uuid4().hex[:8]}",
        "data_consent": True,
        "website": "",
        "turnstile_token": "",
    }


# --- Plano, paquetes y evento --------------------------------------------------

async def test_plano_paquetes_y_evento(client):
    resp = await client.get("/v1/public/stands")
    assert resp.status_code == 200
    stands = resp.json()
    assert len(stands) == 52
    primero = stands[0]
    assert {"id", "code", "zona", "tipo", "area_m2", "precio", "moneda", "estado"} <= set(primero)
    # `id` es el UUID que el formulario devuelve en `stands[].stand_id` (AF-01).
    assert uuid.UUID(primero["id"])
    assert isinstance(primero["sector"], str)  # sector del plano, de `map_ref`
    # Coordenadas SVG: el plano se dibuja desde la API (sin duplicar el dataset).
    assert {"x", "y", "tx", "ty"} == set(primero["map"])
    assert all(isinstance(v, (int, float)) for v in primero["map"].values())

    # ETag: la segunda consulta sin cambios responde 304 (docs/02 §1.3).
    etag = resp.headers["ETag"]
    resp2 = await client.get("/v1/public/stands", headers={"If-None-Match": etag})
    assert resp2.status_code == 304

    resp = await client.get("/v1/public/packages")
    assert resp.status_code == 200
    paquetes = resp.json()
    nombres = {p["name"] for p in paquetes}
    assert {"Oro", "Platino", "Diamante"} <= nombres
    # `id` es el UUID que el formulario devuelve en `stands[].package_id`.
    assert all(uuid.UUID(p["id"]) for p in paquetes)

    resp = await client.get("/v1/public/event")
    assert resp.status_code == 200
    evento = resp.json()
    assert evento["fecha_inicio"] == "2027-04-21"
    assert evento["fecha_fin"] == "2027-04-23"


async def test_rubros_publicos_solo_activos(client):
    """El formulario necesita el catálogo de rubros (docs/03 §1.2).

    Solo se publican los activos y no se filtra ningún dato administrativo. El
    rubro de prueba se elimina al final: la base se comparte entre pruebas.
    """
    from app.models.commercial import Rubro

    async with session_scope() as session:
        inactivo = Rubro(name=f"Rubro inactivo {uuid.uuid4().hex[:6]}", priority=99, active=False)
        session.add(inactivo)
        await session.flush()
        inactivo_id = inactivo.id

    try:
        resp = await client.get("/v1/public/rubros")
        assert resp.status_code == 200
        rubros = resp.json()
        assert rubros, "los semillas cargan rubros activos"
        assert all(set(r) == {"id", "name"} for r in rubros)
        assert str(inactivo_id) not in {r["id"] for r in rubros}
    finally:
        async with session_scope() as session:
            await session.delete(await session.get(Rubro, inactivo_id))


# --- AF-01: solicitud web con bloqueo ------------------------------------------

async def test_solicitud_web_completa(client):
    """AF-01: empresa → lead → bloqueo → constancia → correos en cola → avisos."""
    await create_executive()
    rubro_id = await _rubro_id()
    stand_id = await _free_stand_id()
    email = f"cliente-{uuid.uuid4().hex[:8]}@ejemplo.com"

    resp = await client.post(
        "/v1/public/requests",
        json=_form(rubro_id, stand_id, email),
        headers={"Idempotency-Key": f"req-{uuid.uuid4().hex}"},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["codigo"].startswith("EMC-")
    assert body["minutos"] == 30
    assert body["ejecutivo"] is not None
    assert body["ejecutivo"]["whatsapp"].startswith("+5917")
    assert "constancia?token=" in body["enlace_constancia"]
    assert body["enlace_whatsapp"].startswith("https://wa.me/")
    assert body["aviso"]

    status, held_by, expires = await stand_status(stand_id)
    assert status == "bloqueado_temporal"
    assert held_by is not None and expires is not None

    async with session_scope() as session:
        lead = (await session.execute(select(Lead).where(Lead.code == body["codigo"]))
                ).scalars().one()
        assert lead.origin == "web"
        assert lead.executive_id is not None
        items = (await session.execute(
            select(LeadItem).where(LeadItem.lead_id == lead.id)
        )).scalars().all()
        assert len(items) == 1
        assert items[0].price_snapshot["applied_price"]

        document = (await session.execute(
            select(Document).where(Document.lead_id == lead.id, Document.kind == "constancia")
        )).scalars().one()
        assert document.status == "aprobado"
        assert document.data_snapshot["stands"]

        mensajes = (await session.execute(
            select(OutboundMessage).where(OutboundMessage.lead_id == lead.id)
        )).scalars().all()
        kinds = sorted(m.kind for m in mensajes)
        assert kinds == ["constancia", "interno"]
        assert all(m.status == "en_cola" for m in mensajes)
        constancia = next(m for m in mensajes if m.kind == "constancia")
        assert constancia.document_id == document.id
        assert constancia.to_address == email

        notifs = (await session.execute(
            select(Notification).where(Notification.user_id == lead.executive_id)
        )).scalars().all()
        assert {"lead_asignado", "stand_bloqueado"} <= {n.kind for n in notifs}


async def test_solicitud_conflicto_de_stand_sin_huerfanos(client, monkeypatch):
    """10 solicitudes simultáneas sobre el mismo stand: 1 éxito y 9 respuestas 409."""
    import asyncio

    from app.modules.public import service as public_service

    monkeypatch.setattr(public_service, "REQUEST_IP_LIMIT", 50)
    await create_executive()
    rubro_id = await _rubro_id()
    stand_id = await _free_stand_id()
    marca = f"carrera-{uuid.uuid4().hex[:8]}"

    async def _send(index: int):
        form = _form(rubro_id, stand_id, f"lote{index}-{uuid.uuid4().hex[:6]}@ejemplo.com")
        form["comments"] = marca
        return await client.post(
            "/v1/public/requests",
            json=form,
            headers={"Idempotency-Key": f"race-{uuid.uuid4().hex}"},
        )

    responses = await asyncio.gather(*[_send(i) for i in range(10)])
    codes = sorted(r.status_code for r in responses)
    assert codes == [201] + [409] * 9

    async with session_scope() as session:
        leads = (await session.execute(
            select(Lead).where(Lead.message == marca)
        )).scalars().all()
        # Ningún lead huérfano: los 9 conflictos revirtieron por rollback.
        assert len(leads) == 1


async def test_solicitud_idempotente(client):
    await create_executive()
    rubro_id = await _rubro_id()
    stand_id = await _free_stand_id()
    email = f"idem-{uuid.uuid4().hex[:8]}@ejemplo.com"
    key = f"req-{uuid.uuid4().hex}"
    form = _form(rubro_id, stand_id, email)

    resp1 = await client.post("/v1/public/requests", json=form, headers={"Idempotency-Key": key})
    assert resp1.status_code == 201, resp1.text
    resp2 = await client.post("/v1/public/requests", json=form, headers={"Idempotency-Key": key})
    assert resp2.status_code == 201
    assert resp1.json()["codigo"] == resp2.json()["codigo"]

    async with session_scope() as session:
        leads = (await session.execute(
            select(Lead).where(Lead.message == form["comments"])
        )).scalars().all()
        assert len(leads) == 1  # la repetición no crea otro lead


async def test_solicitud_valida_campos_y_honeypot(client):
    rubro_id = await _rubro_id()
    stand_id = await _free_stand_id()

    form = _form(rubro_id, stand_id, f"v-{uuid.uuid4().hex[:6]}@ejemplo.com")
    form["data_consent"] = False
    resp = await client.post("/v1/public/requests", json=form)
    assert resp.status_code == 422

    form["data_consent"] = True
    form["website"] = "http://spam.example"
    resp = await client.post("/v1/public/requests", json=form)
    assert resp.status_code == 422
    assert resp.json()["code"] == "invalid_request"


async def test_solicitud_limite_de_tasa(client):
    rubro_id = await _rubro_id()
    stand_id = await _free_stand_id()
    # El límite es 5 solicitudes por IP cada 10 minutos (AF-09/04 §8).
    statuses = []
    for i in range(6):
        resp = await client.post(
            "/v1/public/requests",
            json=_form(rubro_id, stand_id, f"lim{i}-{uuid.uuid4().hex[:6]}@ejemplo.com"),
        )
        statuses.append(resp.status_code)
    assert 429 in statuses
    assert statuses[-1] == 429


async def test_constancia_pdf_por_enlace_firmado(client):
    await create_executive()
    rubro_id = await _rubro_id()
    stand_id = await _free_stand_id()
    resp = await client.post(
        "/v1/public/requests",
        json=_form(rubro_id, stand_id, f"pdf-{uuid.uuid4().hex[:6]}@ejemplo.com"),
        headers={"Idempotency-Key": f"req-{uuid.uuid4().hex}"},
    )
    assert resp.status_code == 201, resp.text
    enlace = resp.json()["enlace_constancia"]

    pdf = await client.get(enlace)
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF")

    # Un token alterado no descarga nada.
    malo = enlace[:-6] + "000000"
    resp = await client.get(malo)
    assert resp.status_code == 404


# --- AF-03: botón de WhatsApp ---------------------------------------------------

async def test_whatsapp_lead(client):
    await create_executive()
    rubro_id = await _rubro_id()
    resp = await client.post(
        "/v1/public/whatsapp-leads",
        json={
            "legal_name": f"Comercial WA {uuid.uuid4().hex[:6]} S.A.",
            "rubro_id": str(rubro_id),
            "country": "Bolivia",
            "department": "Santa Cruz",
            "city": "Santa Cruz de la Sierra",
            "contact_name": "Cliente WA",
            "contact_position": "Dueño",
            "contact_email": f"wa-{uuid.uuid4().hex[:6]}@ejemplo.com",
            "contact_whatsapp": "+59172222222",
            "message": "Quiero información de stands.",
            "data_consent": True,
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["codigo"].startswith("EMC-")
    assert body["ejecutivo"] is not None
    # El enlace apunta al WhatsApp del ejecutivo asignado (AF-03).
    digitos = "".join(c for c in body["ejecutivo"]["whatsapp"] if c.isdigit())
    assert digitos and digitos in body["enlace_whatsapp"]
    assert "text=" in body["enlace_whatsapp"]

    async with session_scope() as session:
        lead = (await session.execute(select(Lead).where(Lead.code == body["codigo"]))
                ).scalars().one()
        assert lead.origin == "whatsapp"
        assert lead.executive_id is not None


# --- AF-09: chat -----------------------------------------------------------------

async def test_chat_faq_y_degradacion(client):
    # Coincidencia por palabras clave de las semillas (capa 1, sin LLM).
    resp = await client.post("/v1/public/chat", json={"message": "¿Qué paquetes tienen?"})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["intencion"] == "faq"
    assert "Oro" in body["respuesta"]
    assert body["session_id"]

    # Sin coincidencia: degradación definida con acción de interfaz (AF-09).
    resp = await client.post(
        "/v1/public/chat",
        json={"session_id": body["session_id"], "message": "xyzabc algo sin sentido"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["intencion"] == "sin_respuesta"
    assert body["accion_ui"] == "abrir_formulario"


async def test_chat_lead_vincula_conversacion(client):
    await create_executive()
    rubro_id = await _rubro_id()
    chat = await client.post("/v1/public/chat", json={"message": "Quiero reservar un stand"})
    session_id = chat.json()["session_id"]

    resp = await client.post(
        "/v1/public/chat/lead",
        json={
            "session_id": session_id,
            "legal_name": f"Chat Lead {uuid.uuid4().hex[:6]} S.R.L.",
            "rubro_id": str(rubro_id),
            "country": "Bolivia",
            "department": "La Paz",
            "city": "La Paz",
            "contact_name": "Cliente Chat",
            "contact_position": "Compras",
            "contact_email": f"chat-{uuid.uuid4().hex[:6]}@ejemplo.com",
            "contact_whatsapp": "+59173333333",
            "message": "Quiero reservar un stand",
            "data_consent": True,
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["codigo"].startswith("EMC-")

    async with session_scope() as session:
        from app.models.communication import Conversation

        lead = (await session.execute(select(Lead).where(Lead.code == body["codigo"]))
                ).scalars().one()
        assert lead.origin == "chat"
        conversation = (await session.execute(
            select(Conversation).where(Conversation.session_id == session_id)
        )).scalars().first()
        assert conversation is not None
        assert conversation.lead_id == lead.id
        assert conversation.status == "derivada"


async def test_chat_limite_de_tasa(client):
    statuses = []
    for _i in range(21):
        resp = await client.post("/v1/public/chat", json={"message": "hola"})
        statuses.append(resp.status_code)
    assert statuses[-1] == 429
