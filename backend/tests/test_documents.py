"""Pruebas de la Fase 3: plantillas y documentos (AF-07 y AF-08).

Criterios de `docs/06`: bloques bloqueados (`block_locked`), bloques
inexistentes (`block_unknown`), saneamiento de HTML, rechazo de sintaxis de
plantilla y variables fuera de la lista blanca, origen sin oportunidad (sin
crear lead ni bloquear stands), cláusulas vacías en contratos, marca de agua
BORRADOR y ciclo de estados (Borrador → En revisión → Aprobado → Enviado).

Cada prueba crea sus propias plantillas para no interferir con las demás (la
base se vacía una vez por sesión, no por prueba).
"""

import uuid

from tests.helpers import DEFAULT_PASSWORD, create_company, create_executive, login


async def _token(client, email: str, password: str = DEFAULT_PASSWORD) -> str:
    resp = await login(client, email, password)
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


async def _admin_token(client) -> str:
    return await _token(client, "admin@emc.example", "Admin#Emc2027")


async def _exec_token(client) -> tuple[str, str]:
    email = await create_executive()
    return await _token(client, email), email


async def _new_template(client, token: str, kind: str, body: list[dict], *,
                        subject: str = "") -> str:
    """Crea una plantilla propia y publica su versión 1."""
    headers = {"Authorization": f"Bearer {token}"}
    resp = await client.post(
        "/v1/admin/templates",
        json={"kind": kind, "name": f"Plantilla {kind} {uuid.uuid4().hex[:8]}"},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    template_id = resp.json()["id"]
    resp = await client.post(
        f"/v1/admin/templates/{template_id}/versions",
        json={"subject": subject, "body": body},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return template_id


PROPUESTA_BODY = [
    {"id": "portada", "tipo": "texto", "contenido": "Propuesta para {{ empresa.razon_social }}",
     "locked": False},
    {"id": "condiciones", "tipo": "texto_formato", "contenido": "Condiciones: {{ condiciones.pago }}",
     "locked": False},
]
CONTRATO_BODY = [
    {"id": "titulo", "tipo": "texto", "contenido": "Contrato {{ documento.codigo }}", "locked": False},
    {"id": "clausula_1", "tipo": "clausula", "contenido": "Texto legal de la cláusula.",
     "locked": True},
]


async def _company(client, token: str) -> str:
    company_id = await create_company(legal_name=f"Constructora {uuid.uuid4().hex[:8]} S.R.L.")
    return str(company_id)


async def _stand_id(client, token: str) -> str:
    resp = await client.get(
        "/v1/admin/stands", headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    items = data["items"] if isinstance(data, dict) else data
    stand = next(s for s in items if s["status"] == "disponible")
    return stand["id"]


async def _create_doc(client, token: str, template_id: str, company_id: str,
                      items: list[dict] | None = None) -> dict:
    payload: dict = {"template_id": template_id, "company_id": company_id}
    if items is not None:
        payload["items"] = items
    resp = await client.post(
        "/v1/admin/documents", json=payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


# --- Bloques (docs/07 §6) ---------------------------------------------------


async def test_bloque_bloqueado_y_bloque_desconocido(client):
    token = await _admin_token(client)
    template_id = await _new_template(client, token, "contrato", CONTRATO_BODY)
    company_id = await _company(client, token)
    stand_id = await _stand_id(client, token)
    document = await _create_doc(client, token, template_id, company_id,
                                 [{"stand_id": stand_id}])
    headers = {"Authorization": f"Bearer {token}"}
    resp = await client.patch(
        f"/v1/admin/documents/{document['id']}",
        json={"edits": {"clausula_1": "Editada"}}, headers=headers,
    )
    assert resp.status_code == 422
    assert resp.json()["code"] == "block_locked"
    resp = await client.patch(
        f"/v1/admin/documents/{document['id']}",
        json={"edits": {"no_existe": "texto"}}, headers=headers,
    )
    assert resp.status_code == 422
    assert resp.json()["code"] == "block_unknown"


async def test_saneamiento_y_variables(client):
    token = await _admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    body_base = [{"id": "texto", "tipo": "texto", "contenido": "Hola", "locked": False}]
    template_id = await _new_template(client, token, "propuesta", body_base)

    # <script> en `texto` se escapa; en `texto_formato` se elimina.
    resp = await client.post(
        f"/v1/admin/templates/{template_id}/versions",
        json={"subject": "", "body": [{"id": "texto", "tipo": "texto",
                                       "contenido": "<script>alert(1)</script>", "locked": False}]},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    assert "&lt;script&gt;" in resp.json()["body"][0]["contenido"]

    resp = await client.post(
        f"/v1/admin/templates/{template_id}/versions",
        json={"subject": "", "body": [{"id": "texto", "tipo": "texto_formato",
                                       "contenido": "<script>alert(1)</script><b>ok</b>",
                                       "locked": False}]},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    assert "script" not in resp.json()["body"][0]["contenido"]
    assert "<b>ok</b>" in resp.json()["body"][0]["contenido"]

    # Sintaxis de plantilla y variables fuera de la lista blanca se rechazan.
    for bad in ("{% if x %}a{% endif %}", "{{ inventada.variable }}"):
        resp = await client.post(
            f"/v1/admin/templates/{template_id}/versions",
            json={"subject": "", "body": [{"id": "texto", "tipo": "texto",
                                           "contenido": bad, "locked": False}]},
            headers=headers,
        )
        assert resp.status_code == 422, bad


async def test_contrato_sin_clausulas_no_se_publica(client):
    token = await _admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    resp = await client.post(
        "/v1/admin/templates",
        json={"kind": "contrato", "name": f"Contrato {uuid.uuid4().hex[:8]}"},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    template_id = resp.json()["id"]
    resp = await client.post(
        f"/v1/admin/templates/{template_id}/versions",
        json={"subject": "", "body": [
            {"id": "titulo", "tipo": "texto", "contenido": "Contrato", "locked": False},
            {"id": "clausula_1", "tipo": "clausula", "contenido": "  ", "locked": True},
        ]},
        headers=headers,
    )
    assert resp.status_code == 422
    assert "vacía" in resp.json()["detail"]


# --- Origen sin oportunidad (AF-07 criterio) --------------------------------


async def test_documento_sin_oportunidad_no_crea_lead_ni_bloquea(client):
    from app.core.db import session_scope
    from app.models.inventory import Stand

    token = await _admin_token(client)
    template_id = await _new_template(client, token, "propuesta", PROPUESTA_BODY)
    company_id = await _company(client, token)
    stand_id = await _stand_id(client, token)
    document = await _create_doc(client, token, template_id, company_id,
                                 [{"stand_id": stand_id}])
    assert document["lead_id"] is None
    async with session_scope() as session:
        fresh = await session.get(Stand, uuid.UUID(stand_id))
        assert fresh is not None
        assert fresh.status == "disponible"
        assert fresh.hold_expires_at is None


async def test_stands_maximo_cuatro(client):
    token = await _admin_token(client)
    template_id = await _new_template(client, token, "propuesta", PROPUESTA_BODY)
    company_id = await _company(client, token)
    resp = await client.get("/v1/admin/stands", headers={"Authorization": f"Bearer {token}"})
    items = resp.json()["items"] if isinstance(resp.json(), dict) else resp.json()
    ids = [s["id"] for s in items if s["status"] == "disponible"][:5]
    resp = await client.post(
        "/v1/admin/documents",
        json={"template_id": template_id, "company_id": company_id,
              "items": [{"stand_id": i} for i in ids]},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 422


# --- Ciclo de estados (AF-07 pasos 6–8) -------------------------------------


async def test_ciclo_de_estados_documento(client):
    token = await _admin_token(client)
    template_id = await _new_template(client, token, "propuesta", PROPUESTA_BODY)
    company_id = await _company(client, token)
    stand_id = await _stand_id(client, token)
    headers = {"Authorization": f"Bearer {token}"}
    document = await _create_doc(client, token, template_id, company_id,
                                 [{"stand_id": stand_id}])
    # Creado por el administrador: queda Aprobado al confirmar (sin contrato).
    assert document["status"] == "aprobado"
    resp = await client.get(f"/v1/admin/documents/{document['id']}/download", headers=headers)
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"

    # Editar un documento Aprobado lo devuelve a Borrador.
    resp = await client.patch(
        f"/v1/admin/documents/{document['id']}",
        json={"edits": {"portada": "Portada editada"}}, headers=headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "borrador"

    # Enviar exige Aprobado.
    resp = await client.post(
        f"/v1/admin/documents/{document['id']}/send",
        json={"to_address": "cliente@ejemplo.com"}, headers=headers,
    )
    assert resp.status_code == 409
    assert resp.json()["code"] == "document_not_approved"


async def test_ejecutivo_solo_opera_su_cartera(client):
    token = await _admin_token(client)
    exec_token, _email = await _exec_token(client)
    company_id = await _company(client, token)  # creada por el admin, sin dueño
    template_id = await _new_template(client, token, "propuesta", PROPUESTA_BODY)
    stand_id = await _stand_id(client, token)
    resp = await client.post(
        "/v1/exec/documents",
        json={"template_id": template_id, "company_id": company_id,
              "items": [{"stand_id": stand_id}]},
        headers={"Authorization": f"Bearer {exec_token}"},
    )
    assert resp.status_code == 403  # fuera de cartera (docs/03 §3.14.1)


async def test_contrato_nunca_enviable_sin_aprobacion(client):
    token = await _admin_token(client)
    template_id = await _new_template(client, token, "contrato", CONTRATO_BODY)
    company_id = await _company(client, token)
    stand_id = await _stand_id(client, token)
    headers = {"Authorization": f"Bearer {token}"}
    document = await _create_doc(client, token, template_id, company_id,
                                 [{"stand_id": stand_id}])
    assert document["status"] == "borrador"
    resp = await client.post(
        f"/v1/admin/documents/{document['id']}/send",
        json={"to_address": "cliente@ejemplo.com"}, headers=headers,
    )
    assert resp.status_code == 409
    # Tras la aprobación humana, sí.
    resp = await client.post(
        f"/v1/admin/documents/{document['id']}/approve", headers=headers
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "aprobado"


async def test_marca_de_agua_borrador_en_contrato(client):
    import fitz  # PyMuPDF (herramienta de render del repositorio)

    token = await _admin_token(client)
    template_id = await _new_template(client, token, "contrato", CONTRATO_BODY)
    company_id = await _company(client, token)
    stand_id = await _stand_id(client, token)
    headers = {"Authorization": f"Bearer {token}"}
    document = await _create_doc(client, token, template_id, company_id,
                                 [{"stand_id": stand_id}])
    resp = await client.get(f"/v1/admin/documents/{document['id']}/download", headers=headers)
    assert resp.status_code == 200
    pdf = fitz.open(stream=resp.content, filetype="pdf")
    assert "BORRADOR" in pdf[0].get_text()


# --- Invitación comercial (§6.7) --------------------------------------------


async def test_invitacion_comercial_renderiza(client):
    token = await _admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    resp = await client.get(
        "/v1/admin/templates", params={"kind": "invitacion_comercial"}, headers=headers
    )
    templates = [t for t in resp.json() if t["status"] == "activa"]
    assert templates
    company_id = await _company(client, token)
    document = await _create_doc(client, token, templates[0]["id"], company_id)
    resp = await client.get(f"/v1/admin/documents/{document['id']}/download", headers=headers)
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert len(resp.content) > 1000


# --- Plantillas (§3.13) ------------------------------------------------------


async def test_plantillas_crud_y_versiones(client):
    token = await _admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    resp = await client.post(
        "/v1/admin/templates",
        json={"kind": "nutricion", "name": f"Nutrición {uuid.uuid4().hex[:8]}"},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    template_id = resp.json()["id"]
    resp = await client.post(
        f"/v1/admin/templates/{template_id}/versions",
        json={"subject": "Asunto", "body": [{"id": "cuerpo", "tipo": "texto",
                                             "contenido": "Hola {{ contacto.nombre }}",
                                             "locked": False}]},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["variables_used"] == ["contacto.nombre"]
    resp = await client.post(
        f"/v1/admin/templates/{template_id}/default", headers=headers
    )
    assert resp.status_code == 200
    assert resp.json()["is_default"] is True
    resp = await client.post(
        f"/v1/admin/templates/{template_id}/duplicate", headers=headers
    )
    assert resp.status_code == 201
    assert "copia" in resp.json()["name"]


async def test_plantillas_ejecutivo_solo_lectura(client):
    exec_token, _email = await _exec_token(client)
    headers = {"Authorization": f"Bearer {exec_token}"}
    resp = await client.get("/v1/exec/templates", headers=headers)
    assert resp.status_code == 200
    resp = await client.post(
        "/v1/admin/templates",
        json={"kind": "nutricion", "name": "No debe crear"},
        headers=headers,
    )
    assert resp.status_code == 403


async def test_preview_plantilla_pdf(client):
    token = await _admin_token(client)
    template_id = await _new_template(client, token, "propuesta", PROPUESTA_BODY)
    resp = await client.post(
        f"/v1/admin/templates/{template_id}/preview",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"] == "application/pdf"


async def test_tema_editable(client):
    token = await _admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    resp = await client.put(
        "/v1/admin/layouts/theme",
        json={"marca_nombre": "EXPOINCO Prueba", "pagina": "letter"},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["theme"]["marca_nombre"] == "EXPOINCO Prueba"
    resp = await client.put(
        "/v1/admin/layouts/theme", json={"hack": "1"}, headers=headers
    )
    assert resp.status_code == 422
