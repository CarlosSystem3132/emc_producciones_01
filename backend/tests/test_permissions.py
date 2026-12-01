"""Permisos entre ejecutivos — criterio de salida de la Fase 1 (docs/04 §5).

«Propio»: empresa por `owner_executive_id`; lead y reserva por `executive_id`.
El filtro se aplica en una única capa; cada recurso exige pruebas negativas
entre ejecutivos (regla intocable).
"""

import uuid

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


async def _exec_ids() -> tuple[uuid.UUID, uuid.UUID]:
    """Crea dos ejecutivos y devuelve sus ids."""
    email_a = await create_executive()
    email_b = await create_executive()
    async with session_scope() as session:
        a = (await session.execute(
            select(User.id).where(User.email == email_a)
        )).scalar_one()
        b = (await session.execute(
            select(User.id).where(User.email == email_b)
        )).scalar_one()
    return a, b


async def test_ejecutivo_no_ve_lead_ajeno(client):
    exec_a, exec_b = await _exec_ids()
    company_id = await create_company(owner_id=exec_b)
    lead_id = await create_lead(company_id, executive_id=exec_b)

    email_a = (await _user_email(exec_a))
    resp = await login(client, email_a)
    token = resp.json()["access_token"]
    resp = await client.get(
        f"/v1/exec/leads/{lead_id}", headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 403
    assert resp.json()["code"] == "forbidden"


async def test_ejecutivo_no_edita_lead_ajeno(client):
    exec_a, exec_b = await _exec_ids()
    lead_id = await create_lead(
        await create_company(owner_id=exec_b), executive_id=exec_b
    )
    token = await _token(client, exec_a)

    resp = await client.patch(
        f"/v1/exec/leads/{lead_id}",
        json={"interest_level": "alto"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403

    resp = await client.post(
        f"/v1/exec/leads/{lead_id}/stage",
        json={"stage": "contactado"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403

    resp = await client.post(
        f"/v1/exec/leads/{lead_id}/discard",
        json={"reason": "prueba"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


async def test_ejecutivo_no_reserva_stand_para_lead_ajeno(client):
    exec_a, exec_b = await _exec_ids()
    lead_id = await create_lead(
        await create_company(owner_id=exec_b), executive_id=exec_b
    )
    stand_id, _code, _price = await free_stand()
    token = await _token(client, exec_a)

    resp = await client.post(
        f"/v1/exec/stands/{stand_id}/reserve",
        json={"lead_id": str(lead_id)},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


async def test_ejecutivo_no_vende_reserva_ajena(client):
    """La venta de una reserva ajena se rechaza en el servicio (capa única)."""
    from app.modules.reservations.service import reserve_stand

    exec_a, exec_b = await _exec_ids()
    lead_id = await create_lead(
        await create_company(owner_id=exec_b), executive_id=exec_b
    )
    stand_id, _code, _price = await free_stand()
    async with session_scope() as session:
        user_b = await session.get(User, exec_b)
        reservation = await reserve_stand(
            session, stand_id=stand_id, lead_id=lead_id, user=user_b
        )
        reservation_id = reservation.id

    token = await _token(client, exec_a)
    resp = await client.post(
        f"/v1/exec/reservations/{reservation_id}/sell",
        json={},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


async def test_ejecutivo_no_edita_empresa_ajena(client):
    exec_a, exec_b = await _exec_ids()
    company_id = await create_company(owner_id=exec_b)
    token = await _token(client, exec_a)

    resp = await client.patch(
        f"/v1/exec/companies/{company_id}",
        json={"city": "Cochabamba"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403

    resp = await client.post(
        f"/v1/exec/companies/{company_id}/do-not-contact",
        json={"reason": "prueba"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


async def test_ejecutivo_solo_lista_su_cartera(client):
    exec_a, exec_b = await _exec_ids()
    own_id = await create_company(owner_id=exec_a)
    await create_company(owner_id=exec_b)
    token = await _token(client, exec_a)

    resp = await client.get(
        "/v1/exec/companies", headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200
    ids = {item["id"] for item in resp.json()["items"]}
    assert str(own_id) in ids
    assert len(ids) == 1  # solo la suya


async def test_ejecutivo_no_confirma_importacion_ajena(client):
    exec_a, exec_b = await _exec_ids()
    import_id = await _import_of(exec_b)
    token = await _token(client, exec_a)

    resp = await client.get(
        f"/v1/exec/imports/{import_id}", headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 403
    resp = await client.post(
        f"/v1/exec/imports/{import_id}/confirm", headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 403


async def test_ejecutivo_no_accede_a_rutas_admin(client):
    email = await create_executive()
    resp = await login(client, email)
    token = resp.json()["access_token"]
    for path in ("/v1/admin/users", "/v1/admin/audit", "/v1/admin/duplicates"):
        resp = await client.get(path, headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 403, path


async def test_presidencia_es_solo_lectura(client):
    """Presidencia no opera la cartera (docs/04 §5)."""
    _, exec_b = await _exec_ids()
    lead_id = await create_lead(
        await create_company(owner_id=exec_b), executive_id=exec_b
    )
    resp = await login(client, "presidencia@emc.example", "Presi#Emc2027")
    token = resp.json()["access_token"]
    resp = await client.post(
        f"/v1/exec/leads/{lead_id}/discard",
        json={"reason": "prueba"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


# --- Apoyo ----------------------------------------------------------------

async def _user_email(user_id: uuid.UUID) -> str:
    async with session_scope() as session:
        user = await session.get(User, user_id)
        return user.email


async def _token(client, user_id: uuid.UUID) -> str:
    resp = await login(client, await _user_email(user_id))
    assert resp.status_code == 200
    return resp.json()["access_token"]


async def _import_of(owner_id: uuid.UUID) -> uuid.UUID:
    """Crea una importación mínima a nombre de `owner_id`."""
    from app.models.commercial import Import

    async with session_scope() as session:
        register = Import(user_id=owner_id, filename="cartera.xlsx", total=0, status="pendiente")
        session.add(register)
        await session.flush()
        return register.id
