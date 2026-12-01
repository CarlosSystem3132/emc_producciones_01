"""Importación de cartera desde Excel con duplicados (AF-05) — criterio de
salida de la Fase 1: «5 empresas importadas» (docs/09 §1)."""

import io

from openpyxl import Workbook
from sqlalchemy import select

from app.core.db import session_scope
from app.models.commercial import Company, DuplicateCandidate, Import
from tests.helpers import create_company, create_executive, login

HEADERS = [
    "Razón social", "Rubro", "Nombre del contacto", "Cargo", "Correo",
    "WhatsApp", "Teléfono", "Ciudad", "País", "Departamento",
]


def _xlsx(rows: list[list[str]]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(HEADERS)
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _payload(content: bytes, filename: str = "cartera.xlsx") -> dict:
    return {"files": {"file": (filename, content,
                               "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}}


async def _upload(client, token: str, content: bytes) -> dict:
    resp = await client.post(
        "/v1/admin/imports",
        headers={"Authorization": f"Bearer {token}"},
        **_payload(content),
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


async def admin_token(client) -> str:
    resp = await login(client, "admin@emc.example", "Admin#Emc2027")
    return resp.json()["access_token"]


async def test_normalizacion_quita_sufijos_societarios():
    """docs/04 §4: sin tildes, sin puntuación y sin S.R.L., S.A., LTDA…"""
    from app.modules.companies.service import normalize_name

    assert normalize_name("Empresa Repetida S.R.L.") == "empresa repetida"
    assert normalize_name("Empresa Repetida") == "empresa repetida"
    assert normalize_name("Construcciones Tarija S.A.") == "construcciones tarija"
    assert normalize_name("Distribuidora Ñandú Ltda.") == "distribuidora nandu"


async def test_plantilla_descargable(client):
    token = await admin_token(client)
    resp = await client.get(
        "/v1/admin/imports/template/xlsx", headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200
    assert resp.content[:2] == b"PK"  # archivo xlsx (zip)


async def test_cinco_empresas_importadas(client):
    """Criterio de salida Fase 1: confirmar la importación crea 5 empresas."""
    content = _xlsx([
        ["Distribuidora Alfa", "Alimentos", "Ana Pérez", "Gerente", "alfa@ejemplo.com",
         "+59170000001", "", "El Alto", "Bolivia", "La Paz"],
        ["Comercial Beta", "Textil", "Beto López", "Ventas", "beta@ejemplo.com",
         "+59170000002", "", "El Alto", "Bolivia", "La Paz"],
        ["Industrias Gamma", "Metalmecánica", "Carla Ruiz", "Compras", "gamma@ejemplo.com",
         "+59170000003", "", "La Paz", "Bolivia", "La Paz"],
        ["Servicios Delta", "Servicios", "Diego Soto", "Gerente", "delta@ejemplo.com",
         "+59170000004", "", "El Alto", "Bolivia", "La Paz"],
        ["Agropecuaria Epsilon", "Agro", "Elena Vargas", "Dueña", "epsilon@ejemplo.com",
         "+59170000005", "", "Oruro", "Bolivia", "Oruro"],
    ])
    token = await admin_token(client)
    preview = await _upload(client, token, content)
    assert preview["summary"]["ok"] == 5
    assert preview["summary"]["errors"] == 0

    resp = await client.post(
        f"/v1/admin/imports/{preview['summary']['id']}/confirm",
        json={"assign_to": "sin_asignar"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200, resp.text
    summary = resp.json()
    assert summary["nuevas"] == 5
    assert summary["duplicadas"] == 0

    async with session_scope() as session:
        register = await session.get(Import, preview["summary"]["id"])
        assert register.status == "completada"
        names = {
            c.legal_name
            for c in (await session.execute(
                select(Company).where(Company.origin == "carga_admin")
            )).scalars().all()
        }
        assert {"Distribuidora Alfa", "Comercial Beta", "Industrias Gamma",
                "Servicios Delta", "Agropecuaria Epsilon"} <= names


async def test_duplicados_a_la_cola_del_administrador(client):
    """Las filas posibles duplicadas crean `sugerida` + `duplicate_candidates`."""
    await create_company(legal_name="Empresa Repetida S.R.L.", detect_duplicates=False)
    content = _xlsx([
        ["Empresa Repetida", "Servicios", "Rosa Díaz", "Gerente", "rosa@ejemplo.com",
         "", "", "El Alto", "Bolivia", "La Paz"],
    ])
    token = await admin_token(client)
    preview = await _upload(client, token, content)
    assert preview["summary"]["duplicates"] == 1

    resp = await client.post(
        f"/v1/admin/imports/{preview['summary']['id']}/confirm",
        json={"assign_to": "sin_asignar"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["duplicadas"] == 1

    async with session_scope() as session:
        candidate = (await session.execute(
            select(DuplicateCandidate)
            .join(Company, Company.id == DuplicateCandidate.company_b)
            .where(
                DuplicateCandidate.status == "pendiente",
                Company.legal_name == "Empresa Repetida",
            )
        )).scalars().first()
        assert candidate is not None
        suggested = await session.get(Company, candidate.company_b)
        assert suggested is not None
        assert suggested.status == "sugerida"


async def test_filas_invalidas_quedan_como_error(client):
    content = _xlsx([
        ["", "Servicios", "Sin nombre", "", "", "", "", "El Alto", "Bolivia", ""],
        ["Empresa Válida", "Servicios", "Uno", "", "", "", "",
         "El Alto", "Bolivia", ""],
        ["Empresa Correo Malo", "Servicios", "Dos", "", "no-es-correo", "", "",
         "El Alto", "Bolivia", ""],
    ])
    token = await admin_token(client)
    preview = await _upload(client, token, content)
    assert preview["summary"]["ok"] == 1
    assert preview["summary"]["errors"] == 2

    resp = await client.post(
        f"/v1/admin/imports/{preview['summary']['id']}/confirm",
        json={"assign_to": "sin_asignar"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.json() == {"nuevas": 1, "duplicadas": 0, "errores": 2, "sin_contacto": 1}

    # El archivo de errores se puede descargar.
    resp = await client.get(
        f"/v1/admin/imports/{preview['summary']['id']}/errors",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert resp.content[:2] == b"PK"


async def test_confirmar_dos_veces_rechaza(client):
    content = _xlsx([
        ["Empresa Única", "Servicios", "Tres", "", "unica@ejemplo.com", "", "",
         "El Alto", "Bolivia", ""],
    ])
    token = await admin_token(client)
    preview = await _upload(client, token, content)
    import_id = preview["summary"]["id"]
    for _ in range(2):
        resp = await client.post(
            f"/v1/admin/imports/{import_id}/confirm",
            json={"assign_to": "sin_asignar"},
            headers={"Authorization": f"Bearer {token}"},
        )
    assert resp.status_code == 409
    assert resp.json()["code"] == "import_already_confirmed"


async def test_importacion_ejecutivo_va_a_su_cartera(client):
    """La cartera de un ejecutivo queda a su nombre (AF-05 paso 6)."""
    email = await create_executive()
    resp = await login(client, email)
    token = resp.json()["access_token"]
    content = _xlsx([
        ["Empresa del Ejecutivo", "Servicios", "Cuatro", "", "ejec@ejemplo.com", "", "",
         "El Alto", "Bolivia", ""],
    ])
    resp = await client.post(
        "/v1/exec/imports",
        headers={"Authorization": f"Bearer {token}"},
        **_payload(content),
    )
    assert resp.status_code == 200, resp.text
    import_id = resp.json()["summary"]["id"]

    resp = await client.post(
        f"/v1/exec/imports/{import_id}/confirm",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["nuevas"] == 1

    async with session_scope() as session:
        company = (await session.execute(
            select(Company).where(Company.legal_name == "Empresa del Ejecutivo")
        )).scalar_one()
        assert company.origin == "carga_ejecutivo"
        assert company.owner_executive_id is not None


async def test_importacion_dentro_del_archivo(client):
    """Dos filas con la misma razón social: la segunda es duplicado del archivo."""
    content = _xlsx([
        ["Empresa Gemela", "Servicios", "A", "", "a@ejemplo.com", "", "", "El Alto", "Bolivia", ""],
        ["Empresa Gemela", "Servicios", "B", "", "b@ejemplo.com", "", "", "El Alto", "Bolivia", ""],
    ])
    token = await admin_token(client)
    preview = await _upload(client, token, content)
    assert preview["summary"]["ok"] == 1
    assert preview["summary"]["duplicates"] == 1
    rows = {r["row_number"]: r for r in preview["rows"]}
    assert "mismo archivo" in rows[3]["error"]


async def test_filas_vacias_se_ignoran(client):
    content = _xlsx([
        ["Empresa Con Aire", "Servicios", "E", "", "aire@ejemplo.com", "", "",
         "El Alto", "Bolivia", ""],
        ["", "", "", "", "", "", "", "", "", ""],
    ])
    token = await admin_token(client)
    preview = await _upload(client, token, content)
    assert preview["summary"]["total"] == 1
