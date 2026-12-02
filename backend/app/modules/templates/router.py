"""Routers de plantillas: administración (`/v1/admin`) y lectura (`/v1/exec`).

El administrador gestiona plantillas, versiones y tema (docs/03 §3.13); el
ejecutivo solo lista y previsualiza (§4.8).
"""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.deps import require_roles
from app.core.errors import validation_error
from app.models.identity import User
from app.modules.documents import service as documents_service
from app.modules.templates import service as templates_service

admin_router = APIRouter(prefix="/v1/admin/templates", tags=["plantillas"])
exec_router = APIRouter(prefix="/v1/exec/templates", tags=["plantillas"])
theme_router = APIRouter(prefix="/v1/admin/layouts", tags=["plantillas"])


class BlockIn(BaseModel):
    id: str = Field(min_length=1, max_length=60)
    tipo: str = Field(pattern="^(texto|texto_formato|clausula)$")
    contenido: str = Field(default="", max_length=20000)
    locked: bool = False


class TemplateIn(BaseModel):
    kind: str = Field(pattern="^(constancia|invitacion|invitacion_comercial|propuesta|contrato|nutricion)$")
    name: str = Field(min_length=3, max_length=120)
    layout_ref: str | None = Field(default=None, pattern="^(membrete|invitacion)$")
    subject: str | None = Field(default=None, max_length=255)
    is_default: bool = False


class VersionIn(BaseModel):
    subject: str = Field(default="", max_length=255)
    body: list[BlockIn]


class ThemePatch(BaseModel):
    model_config = {"extra": "allow"}


async def _current_version(
    session: AsyncSession, current_version_id: uuid.UUID | None
) -> Any:
    if current_version_id is None:
        return None
    return await session.get(documents_service.TemplateVersion, current_version_id)


@admin_router.get("")
async def list_templates(
    kind: str | None = None,
    include_archived: bool = False,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> list[dict[str, Any]]:
    return await templates_service.list_templates(
        session, kind=kind, include_archived=include_archived
    )


@admin_router.post("", status_code=201)
async def create_template(
    data: TemplateIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    template = await templates_service.create_template(
        session, data.model_dump(), by_user=user.id
    )
    version = await _current_version(session, template.current_version_id)
    return templates_service.template_out(template, version)


@admin_router.get("/{template_id}")
async def get_template(
    template_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    template = await templates_service.get_or_404(session, template_id)
    version = await _current_version(session, template.current_version_id)
    out = templates_service.template_out(template, version)
    out["body"] = version.body if version else []
    return out


@admin_router.post("/{template_id}/versions", status_code=201)
async def publish_version(
    template_id: uuid.UUID,
    data: VersionIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    template = await templates_service.get_or_404(session, template_id)
    version = await templates_service.publish_version(
        session, template, subject=data.subject,
        body=[block.model_dump() for block in data.body], by_user=user.id,
    )
    return templates_service.version_out(version)


@admin_router.get("/{template_id}/versions")
async def list_versions(
    template_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> list[dict[str, Any]]:
    template = await templates_service.get_or_404(session, template_id)
    return await templates_service.list_versions(session, template)


@admin_router.post("/{template_id}/versions/{version_id}/restore")
async def restore_version(
    template_id: uuid.UUID,
    version_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    template = await templates_service.get_or_404(session, template_id)
    template = await templates_service.restore_version(
        session, template, version_id, by_user=user.id
    )
    version = await _current_version(session, template.current_version_id)
    return templates_service.template_out(template, version)


@admin_router.post("/{template_id}/default")
async def set_default(
    template_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    template = await templates_service.get_or_404(session, template_id)
    template = await templates_service.set_default(session, template, by_user=user.id)
    return templates_service.template_out(template)


@admin_router.post("/{template_id}/duplicate", status_code=201)
async def duplicate_template(
    template_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    template = await templates_service.get_or_404(session, template_id)
    copy = await templates_service.duplicate_template(session, template, by_user=user.id)
    version = await _current_version(session, copy.current_version_id)
    return templates_service.template_out(copy, version)


@admin_router.post("/{template_id}/archive")
async def archive_template(
    template_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    template = await templates_service.get_or_404(session, template_id)
    template = await templates_service.archive_template(session, template, by_user=user.id)
    return templates_service.template_out(template)


async def _preview(
    session: AsyncSession, template_id: uuid.UUID, version_id: uuid.UUID | None
) -> Response | dict[str, str]:
    template = await templates_service.get_or_404(session, template_id)
    if version_id is not None:
        version = await documents_service.get_template_version_or_404(session, version_id)
    else:
        version = await _current_version(session, template.current_version_id)
    if version is None:
        raise validation_error({"template": "La plantilla no tiene versión publicada."})
    if template.channel == "correo_texto":
        return await documents_service.preview_template_text(version)
    pdf = await documents_service.preview_template_pdf(session, version, template.kind)
    return Response(content=pdf, media_type="application/pdf")


@admin_router.post("/{template_id}/preview", response_model=None)
async def preview_template(
    template_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
    version_id: uuid.UUID | None = None,
) -> Response | dict[str, str]:
    return await _preview(session, template_id, version_id)


@exec_router.get("")
async def exec_list_templates(
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("ejecutivo")),
) -> list[dict[str, Any]]:
    """Solo lectura (docs/03 §4.8)."""
    return await templates_service.list_templates(session)


@exec_router.post("/{template_id}/preview", response_model=None)
async def exec_preview_template(
    template_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("ejecutivo")),
    version_id: uuid.UUID | None = None,
) -> Response | dict[str, str]:
    return await _preview(session, template_id, version_id)


@theme_router.get("/theme")
async def get_theme(
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    return await templates_service.get_theme(session)


@theme_router.put("/theme")
async def put_theme(
    data: ThemePatch,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    return await templates_service.update_theme(
        session, dict(data.model_dump()), by_user=user.id
    )
