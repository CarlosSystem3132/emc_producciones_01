"""Importación de empresas desde Excel/CSV con detección de duplicados (AF-05).

Flujo (docs/06 AF-05): cargar archivo (máx. 5 MB) → validar y normalizar por
fila → detectar duplicados contra la base y dentro del archivo → vista previa →
confirmar (crea empresas y contactos; los posibles duplicados van a
`duplicate_candidates`; sin ningún dato de contacto → «sin_contacto») → resumen
y archivo de errores.

La clasificación de rubros con IA (`import_classify`) es de la Fase 4; las filas
sin rubro reconocido quedan sin `rubro_id` para revisión.
"""

import csv
import io
import re
import unicodedata
import uuid
from typing import Any

from openpyxl import Workbook, load_workbook
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import write_audit
from app.core.errors import not_found, validation_error
from app.models.commercial import Company, Import, ImportRow
from app.models.identity import User
from app.modules.assignment.service import pick_executive
from app.modules.companies.service import create_company, normalize_name, normalize_phone
from app.modules.duplicates import service as duplicates_module

MAX_FILE_BYTES = 5 * 1024 * 1024
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Columnas de la plantilla (docs/03 §3.4) y sus alias.
COLUMNS: dict[str, list[str]] = {
    "legal_name": ["razon social", "razonsocial", "empresa", "nombre empresa", "legal name"],
    "rubro": ["rubro", "actividad", "sector"],
    "contact_name": ["nombre del contacto", "nombre contacto", "contacto", "nombre"],
    "position": ["cargo", "puesto"],
    "email": ["correo", "correo electronico", "email"],
    "whatsapp": ["whatsapp", "whats app", "celular", "movil"],
    "phone": ["telefono", "fono", "phone"],
    "city": ["ciudad"],
    "country": ["pais"],
    "department": ["departamento", "provincia"],
}
TEMPLATE_HEADERS = [
    "Razón social", "Rubro", "Nombre del contacto", "Cargo", "Correo",
    "WhatsApp", "Teléfono", "Ciudad", "País", "Departamento",
]


def _header_key(text: str) -> str:
    """Encabezado normalizado: minúsculas, sin tildes ni puntuación."""
    normalized = unicodedata.normalize("NFD", (text or "").lower())
    normalized = "".join(c for c in normalized if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", normalized).strip()


# Mapa encabezado normalizado → campo.
_HEADER_ALIASES: dict[str, str] = {
    alias: field for field, aliases in COLUMNS.items() for alias in aliases
}


def map_headers(headers: list[str], column_map: dict[str, str] | None = None) -> dict[int, str]:
    """Asocia cada columna del archivo con un campo (mapeo explícito o por alias)."""
    explicit = {_header_key(k): v for k, v in (column_map or {}).items()}
    mapping: dict[int, str] = {}
    for index, header in enumerate(headers):
        key = _header_key(header)
        field = explicit.get(key) or _HEADER_ALIASES.get(key)
        if field:
            mapping[index] = field
    if "legal_name" not in mapping.values():
        raise validation_error({
            "columns": "No se encontró la columna de razón social (usa la plantilla)."
        })
    return mapping


def parse_workbook(filename: str, content: bytes) -> list[dict[str, Any]]:
    """Lee un `.xlsx` o `.csv` y devuelve las filas con sus campos normalizados."""
    if len(content) > MAX_FILE_BYTES:
        raise validation_error({"file": "El archivo supera el máximo de 5 MB."})
    name = (filename or "").lower()
    if name.endswith(".xlsx"):
        rows_raw = _read_xlsx(content)
    elif name.endswith(".csv"):
        rows_raw = _read_csv(content)
    else:
        raise validation_error({"file": "Formato no admitido: usa .xlsx o .csv."})
    if not rows_raw:
        raise validation_error({"file": "El archivo no tiene filas de datos."})
    return rows_raw


def _read_xlsx(content: bytes) -> list[dict[str, Any]]:
    try:
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception:
        raise validation_error({"file": "No se pudo leer el archivo Excel."}) from None
    sheet = workbook.active
    rows_iter = sheet.iter_rows(values_only=True)
    headers = [str(c) if c is not None else "" for c in next(rows_iter, [])]
    mapping = map_headers(headers)
    rows: list[dict[str, Any]] = []
    for number, values in enumerate(rows_iter, start=2):
        if all(v is None or str(v).strip() == "" for v in values):
            continue
        rows.append(_build_row(number, mapping, [str(v) if v is not None else "" for v in values]))
    return rows


def _read_csv(content: bytes) -> list[dict[str, Any]]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise validation_error({"file": "El CSV debe estar en codificación UTF-8."}) from None
    sample = text[:2048]
    delimiter = ";" if sample.count(";") > sample.count(",") else ","
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    headers = next(reader, [])
    mapping = map_headers(headers)
    rows: list[dict[str, Any]] = []
    for number, values in enumerate(reader, start=2):
        if all(v.strip() == "" for v in values):
            continue
        rows.append(_build_row(number, mapping, values))
    return rows


def _build_row(number: int, mapping: dict[int, str], values: list[str]) -> dict[str, Any]:
    data: dict[str, Any] = {"row_number": number}
    for index, field in mapping.items():
        data[field] = values[index].strip() if index < len(values) else ""
    return data


def _row_error(row: dict[str, Any], reason: str) -> dict[str, Any]:
    row = dict(row)
    row["result"] = "error"
    row["error"] = reason
    return row


async def classify_rows(
    session: AsyncSession, raw_rows: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Valida y clasifica las filas: `ok`, `error` o `duplicado` (con motivo)."""
    seen: dict[str, int] = {}          # nombre normalizado → fila original
    classified: list[dict[str, Any]] = []
    for raw in raw_rows:
        legal_name = (raw.get("legal_name") or "").strip()
        if not legal_name:
            classified.append(_row_error(raw, "Falta la razón social."))
            continue
        if len(legal_name) > 150:
            classified.append(_row_error(raw, "La razón social supera los 150 caracteres."))
            continue
        email = (raw.get("email") or "").strip().lower() or None
        if email and not EMAIL_RE.match(email):
            classified.append(_row_error(raw, f"Correo inválido: {email}"))
            continue

        row = dict(raw)
        row["legal_name"] = legal_name
        row["email"] = email
        row["whatsapp_e164"] = normalize_phone(raw.get("whatsapp"))
        row["phone_norm"] = normalize_phone(raw.get("phone")) or (raw.get("phone") or "").strip() or None
        normalized = normalize_name(legal_name)

        if normalized in seen:
            row["result"] = "duplicado"
            row["error"] = f"Posible duplicado de la fila {seen[normalized]} del mismo archivo."
            row["match"] = {"in_file_row": seen[normalized]}
            classified.append(row)
            continue

        matches = await duplicates_module.find_matches(
            session,
            normalized_name=normalized,
            legal_name=legal_name,
            email=email,
            phone=row["whatsapp_e164"] or row["phone_norm"],
        )
        if matches:
            company, score, signals = matches[0]
            row["result"] = "duplicado"
            row["error"] = f"Posible duplicado de «{company.legal_name}» (puntaje {score})."
            row["match"] = {
                "company_id": str(company.id),
                "score": str(score),
                "signals": list(signals),
            }
        else:
            row["result"] = "ok"
            row["error"] = ""
            seen[normalized] = raw["row_number"]
        classified.append(row)
    return classified


async def start_import(
    session: AsyncSession,
    *,
    user: User,
    filename: str,
    raw_rows: list[dict[str, Any]],
) -> tuple[Import, list[ImportRow]]:
    """Crea la importación con su vista previa (filas clasificadas, sin crear empresas)."""
    classified = await classify_rows(session, raw_rows)
    register = Import(
        user_id=user.id,
        filename=filename[:255],
        total=len(classified),
        status="pendiente",
    )
    session.add(register)
    await session.flush()

    row_objects: list[ImportRow] = []
    counts = {"ok": 0, "duplicado": 0, "error": 0}
    for row in classified:
        result = row.pop("result")
        error = row.pop("error", "")
        row_number = row.pop("row_number")
        counts[result] = counts.get(result, 0) + 1
        row_objects.append(ImportRow(
            import_id=register.id,
            row_number=row_number,
            data=row,
            result=result,
            error=error,
        ))
    session.add_all(row_objects)
    register.ok = counts["ok"]
    register.duplicates = counts["duplicado"]
    register.errors = counts["error"]
    await write_audit(
        session, action="importacion_creada", entity="imports", entity_id=register.id,
        actor_user_id=user.id, actor_kind="usuario",
        diff={"filename": filename, "total": register.total},
    )
    await session.flush()
    return register, row_objects


async def confirm_import(
    session: AsyncSession,
    register: Import,
    *,
    user: User,
    assign_to: str = "equitativo",
) -> dict[str, int]:
    """Confirma la importación (AF-05 pasos 4–6) y devuelve el resumen.

    - Filas `ok` → empresa + contacto nuevos.
    - Filas `duplicado` → empresa en estado `sugerida` + `duplicate_candidates`
      contra el registro existente (decide el administrador; nunca se fusiona).
    - Filas `error` → se omiten.
    - Asignación: la cartera de un ejecutivo queda a su nombre; la del
      administrador se reparte por equidad o al elegido (`assign_to`).
    """
    if register.status == "completada":
        from app.core.errors import conflict

        raise conflict("import_already_confirmed", "Esta importación ya fue confirmada.")
    forced: uuid.UUID | None = None
    if user.role == "admin" and assign_to not in ("equitativo", "sin_asignar"):
        try:
            forced = uuid.UUID(assign_to)
        except ValueError:
            raise validation_error(
                {"assign_to": "Destino de asignación no válido."}
            ) from None

    result = await session.execute(
        select(ImportRow).where(ImportRow.import_id == register.id).order_by(ImportRow.row_number)
    )
    rows = list(result.scalars().all())
    origin = "carga_admin" if user.role == "admin" else "carga_ejecutivo"

    summary = {"nuevas": 0, "duplicadas": 0, "errores": 0, "sin_contacto": 0}
    for row in rows:
        if row.result == "error":
            summary["errores"] += 1
            continue
        data = dict(row.data or {})
        contact_data = {
            "full_name": data.get("contact_name") or "",
            "position": data.get("position") or "",
            "email": data.get("email") or "",
            "whatsapp": data.get("whatsapp_e164") or data.get("whatsapp") or "",
            "phone": data.get("phone_norm") or data.get("phone") or "",
        }
        owner = await _resolve_owner(session, user, assign_to, forced)
        is_duplicate = row.result == "duplicado"
        company, _candidates = await create_company(
            session,
            {
                "legal_name": data.get("legal_name"),
                "rubro_id": None,
                "country": data.get("country") or "Bolivia",
                "department": data.get("department") or "",
                "city": data.get("city") or "",
                "contact": contact_data,
            },
            origin=origin,
            created_by=user.id,
            owner_executive_id=owner,
            detect_duplicates=False,
        )
        if is_duplicate:
            # Va a la cola del administrador: la decide, nunca se fusiona solo.
            company.status = "sugerida"
            match = data.get("match") or {}
            against = None
            if match.get("company_id"):
                existing = await session.get(Company, uuid.UUID(match["company_id"]))
                against = [existing] if existing is not None else None
            await duplicates_module.register_for_company(session, company, against=against)
            summary["duplicadas"] += 1
        else:
            summary["nuevas"] += 1
        if company.contact_status == "sin_contacto":
            summary["sin_contacto"] += 1

    register.status = "completada"
    await write_audit(
        session, action="importacion_confirmada", entity="imports", entity_id=register.id,
        actor_user_id=user.id, actor_kind="usuario", diff=dict(summary),
    )
    await session.flush()
    return summary


async def _resolve_owner(
    session: AsyncSession, user: User, assign_to: str, forced: uuid.UUID | None
) -> uuid.UUID | None:
    """Propietario de la empresa importada (AF-05 paso 6)."""
    if user.role == "ejecutivo":
        return user.id
    if assign_to == "sin_asignar":
        return None
    if forced is not None:
        return forced
    executive = await pick_executive(session)
    return executive.id if executive else None


def template_workbook() -> bytes:
    """Plantilla Excel de carga (docs/03 §3.4)."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Cartera"
    sheet.append(TEMPLATE_HEADERS)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def errors_workbook(register: Import, rows: list[ImportRow]) -> bytes:
    """Excel con las filas rechazadas y su causa (docs/03 §3.4 paso 3)."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Errores"
    sheet.append(["Fila", "Razón social", "Correo", "Ciudad", "Causa"])
    for row in rows:
        if row.result != "error":
            continue
        data = row.data or {}
        sheet.append([
            row.row_number,
            data.get("legal_name", ""),
            data.get("email", ""),
            data.get("city", ""),
            row.error,
        ])
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def summary_of(register: Import) -> dict[str, Any]:
    """Resumen de la importación para la API."""
    return {
        "id": register.id,
        "filename": register.filename,
        "status": register.status,
        "total": register.total,
        "ok": register.ok,
        "duplicates": register.duplicates,
        "errors": register.errors,
        "created_at": register.created_at,
    }


async def get_import_or_404(session: AsyncSession, import_id: uuid.UUID) -> Import:
    register = await session.get(Import, import_id)
    if register is None:
        raise not_found("La importación no existe.")
    return register
