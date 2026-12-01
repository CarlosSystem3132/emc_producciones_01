"""Rutas de importación de cartera (`/v1/admin/imports`, `/v1/exec/imports`).

Delgadas: leen la petición, delegan en `imports.service` y responden. La regla
de negocio vive en el servicio (AF-05).
"""

import uuid

from fastapi import APIRouter, Depends, File, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.deps import require_roles
from app.core.errors import forbidden
from app.models.commercial import Import, ImportRow
from app.models.identity import User
from app.modules.imports import service as imports_service
from app.modules.imports.schemas import (
    ConfirmRequest,
    ImportDetail,
    ImportOut,
    ImportRowOut,
    ImportSummaryOut,
)

admin_router = APIRouter(prefix="/v1/admin/imports", tags=["importación"])
exec_router = APIRouter(prefix="/v1/exec/imports", tags=["importación"])

XLSX_MEDIA = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


async def _load_rows(file: UploadFile) -> list[dict]:
    content = await file.read()
    return imports_service.parse_workbook(file.filename or "carga.xlsx", content)


def _detail(register: Import, rows: list[ImportRow]) -> ImportDetail:
    return ImportDetail(
        summary=ImportOut.model_validate(register),
        rows=[ImportRowOut.model_validate(r) for r in rows],
    )


async def _rows_of(
    session: AsyncSession, import_id: uuid.UUID
) -> list[ImportRow]:
    result = await session.execute(
        select(ImportRow)
        .where(ImportRow.import_id == import_id)
        .order_by(ImportRow.row_number)
    )
    return list(result.scalars().all())


# --- Administrador ---------------------------------------------------------

@admin_router.post("", response_model=ImportDetail)
async def upload_import(
    file: UploadFile = File(...),
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> ImportDetail:
    """Carga el archivo y genera la vista previa (no crea empresas todavía).

    El destino de asignación se elige al confirmar (`assign_to`).
    """
    rows = await _load_rows(file)
    register, row_objects = await imports_service.start_import(
        session, user=user, filename=file.filename or "carga.xlsx", raw_rows=rows
    )
    return _detail(register, row_objects)


@admin_router.get("/{import_id}", response_model=ImportDetail)
async def get_import(
    import_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> ImportDetail:
    register = await imports_service.get_import_or_404(session, import_id)
    return _detail(register, await _rows_of(session, import_id))


@admin_router.post("/{import_id}/confirm", response_model=ImportSummaryOut)
async def confirm_import(
    import_id: uuid.UUID,
    payload: ConfirmRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> ImportSummaryOut:
    register = await imports_service.get_import_or_404(session, import_id)
    summary = await imports_service.confirm_import(
        session, register, user=user, assign_to=payload.assign_to
    )
    return ImportSummaryOut(**summary)


@admin_router.get("/template/xlsx")
async def download_template(
    _: User = Depends(require_roles("admin")),
) -> Response:
    """Plantilla Excel de carga (docs/03 §3.4)."""
    return Response(
        content=imports_service.template_workbook(),
        media_type=XLSX_MEDIA,
        headers={"Content-Disposition": 'attachment; filename="plantilla-cartera.xlsx"'},
    )


@admin_router.get("/{import_id}/errors")
async def download_errors(
    import_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> Response:
    register = await imports_service.get_import_or_404(session, import_id)
    rows = await _rows_of(session, import_id)
    return Response(
        content=imports_service.errors_workbook(register, rows),
        media_type=XLSX_MEDIA,
        headers={"Content-Disposition": f'attachment; filename="errores-{import_id}.xlsx"'},
    )


# --- Ejecutivo (su cartera; docs/03 §4.5) ---------------------------------

def _require_own_import(user: User, register: Import) -> None:
    if user.role != "admin" and register.user_id != user.id:
        raise forbidden("Esta importación pertenece a otro ejecutivo.")


@exec_router.get("/template/xlsx")
async def exec_download_template(
    _: User = Depends(require_roles("ejecutivo")),
) -> Response:
    """Plantilla Excel de carga para la cartera del ejecutivo (docs/03 §4.5)."""
    return Response(
        content=imports_service.template_workbook(),
        media_type=XLSX_MEDIA,
        headers={"Content-Disposition": 'attachment; filename="plantilla-cartera.xlsx"'},
    )


@exec_router.post("", response_model=ImportDetail)
async def exec_upload_import(
    file: UploadFile = File(...),
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> ImportDetail:
    rows = await _load_rows(file)
    register, row_objects = await imports_service.start_import(
        session, user=user, filename=file.filename or "carga.xlsx", raw_rows=rows
    )
    return _detail(register, row_objects)


@exec_router.get("/{import_id}", response_model=ImportDetail)
async def exec_get_import(
    import_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> ImportDetail:
    register = await imports_service.get_import_or_404(session, import_id)
    _require_own_import(user, register)
    return _detail(register, await _rows_of(session, import_id))


@exec_router.post("/{import_id}/confirm", response_model=ImportSummaryOut)
async def exec_confirm_import(
    import_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> ImportSummaryOut:
    register = await imports_service.get_import_or_404(session, import_id)
    _require_own_import(user, register)
    # La cartera de un ejecutivo queda a su nombre (AF-05 paso 6).
    summary = await imports_service.confirm_import(session, register, user=user)
    return ImportSummaryOut(**summary)
