"""Plantillas de documentos (docs/03 §3.13, docs/07 §6).

Solo el administrador crea, edita y publica plantillas; el ejecutivo las lee y
previsualiza (§4.8). El cuerpo es una lista de bloques validados contra la
lista blanca de variables (`documents/blocks.py`). Las versiones son
inmutables: «Publicar versión» crea una nueva y «Restaurar versión» vuelve a
señalar una anterior.
"""

import uuid
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import write_audit
from app.core.errors import conflict, not_found, validation_error
from app.models.documents import Layout, Template, TemplateVersion
from app.modules.documents import service as documents_service
from app.modules.documents.blocks import (
    ALLOWED_VARIABLES,
    check_contract_clauses,
    extract_variables,
    validate_body,
)

KIND_CHANNELS = {
    "constancia": "pdf",
    "invitacion": "correo_texto",
    "invitacion_comercial": "pdf",
    "propuesta": "pdf",
    "contrato": "pdf",
    "nutricion": "correo_texto",
}
PDF_LAYOUTS = {"constancia": "membrete", "propuesta": "membrete", "contrato": "membrete",
               "invitacion_comercial": "invitacion"}


async def get_or_404(session: AsyncSession, template_id: uuid.UUID) -> Template:
    template = await session.get(Template, template_id)
    if template is None:
        raise not_found("La plantilla no existe.")
    return template


def template_out(template: Template, version: TemplateVersion | None = None) -> dict[str, Any]:
    return {
        "id": template.id,
        "kind": template.kind,
        "name": template.name,
        "channel": template.channel,
        "layout_ref": template.layout_ref,
        "is_default": template.is_default,
        "status": template.status,
        "current_version_id": template.current_version_id,
        "version": version.version if version else None,
        "subject": version.subject if version else None,
    }


def version_out(version: TemplateVersion) -> dict[str, Any]:
    return {
        "id": version.id,
        "template_id": version.template_id,
        "version": version.version,
        "subject": version.subject,
        "body": version.body,
        "variables_used": version.variables_used,
    }


async def list_templates(
    session: AsyncSession, *, kind: str | None = None, include_archived: bool = False
) -> list[dict[str, Any]]:
    stmt = select(Template).order_by(Template.kind, Template.name)
    if kind is not None:
        stmt = stmt.where(Template.kind == kind)
    if not include_archived:
        stmt = stmt.where(Template.status != "archivada")
    templates = (await session.execute(stmt)).scalars().all()
    result = []
    for template in templates:
        version = None
        if template.current_version_id is not None:
            version = await session.get(TemplateVersion, template.current_version_id)
        result.append(template_out(template, version))
    return result


async def create_template(
    session: AsyncSession, data: dict[str, Any], *, by_user: uuid.UUID
) -> Template:
    kind = str(data.get("kind") or "")
    if kind not in KIND_CHANNELS:
        raise validation_error({"kind": f"Tipo desconocido: {kind}."})
    channel = KIND_CHANNELS[kind]
    layout_ref = data.get("layout_ref") or PDF_LAYOUTS.get(kind)
    if channel == "pdf" and layout_ref not in ("membrete", "invitacion"):
        raise validation_error({"layout_ref": "El layout debe ser membrete o invitacion."})
    if channel == "correo_texto" and layout_ref:
        raise validation_error({"layout_ref": "Las plantillas de correo no usan layout."})
    template = Template(
        kind=kind,
        name=str(data["name"]).strip(),
        channel=channel,
        layout_ref=layout_ref,
        is_default=bool(data.get("is_default", False)),
        status="borrador",
    )
    session.add(template)
    await session.flush()
    if kind == "invitacion_comercial":
        version = await publish_version(
            session, template,
            subject=str(data.get("subject") or ""),
            body=documents_service.load_invitacion_blocks(),
            by_user=by_user,
            create_only=True,
        )
        template.current_version_id = version.id
    await write_audit(
        session, action="plantilla_creada", entity="templates", entity_id=template.id,
        actor_user_id=by_user, diff={"kind": kind, "name": template.name},
    )
    await session.flush()
    return template


async def publish_version(
    session: AsyncSession,
    template: Template,
    *,
    subject: str,
    body: list[dict[str, Any]],
    by_user: uuid.UUID,
    create_only: bool = False,
) -> TemplateVersion:
    """Nueva versión publicada (punto de control del editor, §3.13)."""
    validate_body(body, kind=template.kind)
    check_contract_clauses(body, kind=template.kind)  # el contrato exige cláusulas
    from app.modules.documents.blocks import sanitize_content

    # El saneamiento es del diseño (docs/07 §6): `texto` se escapa;
    # `texto_formato`/`clausula` conservan solo las etiquetas permitidas.
    body = [
        dict(block, contenido=sanitize_content(
            str(block.get("contenido") or ""), str(block.get("tipo") or "")
        ))
        for block in body
    ]
    if template.channel == "correo_texto" and not subject.strip():
        raise validation_error({"subject": "Las plantillas de correo necesitan asunto."})
    used = sorted({var for block in body for var in extract_variables(str(block.get("contenido") or ""))})
    unknown = [var for var in used if var not in ALLOWED_VARIABLES]
    if unknown:
        raise validation_error({"body": f"Variables no permitidas: {', '.join(unknown)}."})
    last = (await session.execute(
        select(TemplateVersion)
        .where(TemplateVersion.template_id == template.id)
        .order_by(TemplateVersion.version.desc())
        .limit(1)
    )).scalar_one_or_none()
    version = TemplateVersion(
        template_id=template.id,
        version=(last.version + 1) if last else 1,
        subject=subject or None,
        body=body,
        variables_used=used,
        created_by=by_user,
    )
    session.add(version)
    await session.flush()
    if not create_only:
        template.current_version_id = version.id
        if template.status != "activa":
            template.status = "activa"
        await write_audit(
            session, action="plantilla_version_publicada", entity="templates",
            entity_id=template.id, actor_user_id=by_user, diff={"version": version.version},
        )
        await session.flush()
    return version


async def list_versions(session: AsyncSession, template: Template) -> list[dict[str, Any]]:
    versions = (await session.execute(
        select(TemplateVersion)
        .where(TemplateVersion.template_id == template.id)
        .order_by(TemplateVersion.version.desc())
    )).scalars().all()
    return [version_out(v) for v in versions]


async def restore_version(
    session: AsyncSession, template: Template, version_id: uuid.UUID, *, by_user: uuid.UUID
) -> Template:
    version = await session.get(TemplateVersion, version_id)
    if version is None or version.template_id != template.id:
        raise not_found("La versión no pertenece a esta plantilla.")
    template.current_version_id = version.id
    template.status = "activa"
    await write_audit(
        session, action="plantilla_version_restaurada", entity="templates", entity_id=template.id,
        actor_user_id=by_user, diff={"version": version.version},
    )
    await session.flush()
    return template


async def set_default(
    session: AsyncSession, template: Template, *, by_user: uuid.UUID
) -> Template:
    if template.status != "activa":
        raise conflict("template_state", "Solo una plantilla activa puede ser la predeterminada.")
    await session.execute(
        update(Template)
        .where(Template.kind == template.kind, Template.id != template.id)
        .values(is_default=False)
    )
    template.is_default = True
    await write_audit(
        session, action="plantilla_predeterminada", entity="templates", entity_id=template.id,
        actor_user_id=by_user, diff={"kind": template.kind},
    )
    await session.flush()
    return template


async def duplicate_template(
    session: AsyncSession, template: Template, *, by_user: uuid.UUID
) -> Template:
    copy = Template(
        kind=template.kind,
        name=f"{template.name} (copia)",
        channel=template.channel,
        layout_ref=template.layout_ref,
        is_default=False,
        status="borrador",
    )
    session.add(copy)
    await session.flush()
    current = None
    if template.current_version_id is not None:
        current = await session.get(TemplateVersion, template.current_version_id)
    if current is not None:
        version = TemplateVersion(
            template_id=copy.id,
            version=1,
            subject=current.subject,
            body=list(current.body or []),
            variables_used=list(current.variables_used or []),
            created_by=by_user,
        )
        session.add(version)
        await session.flush()
        copy.current_version_id = version.id
    await write_audit(
        session, action="plantilla_duplicada", entity="templates", entity_id=copy.id,
        actor_user_id=by_user, diff={"from": str(template.id)},
    )
    await session.flush()
    return copy


async def archive_template(
    session: AsyncSession, template: Template, *, by_user: uuid.UUID
) -> Template:
    if template.is_default:
        raise conflict("template_state", "La plantilla predeterminada no se archiva; marca otra primero.")
    template.status = "archivada"
    await write_audit(
        session, action="plantilla_archivada", entity="templates", entity_id=template.id,
        actor_user_id=by_user, diff={},
    )
    await session.flush()
    return template


# --- Tema del layout (solo administrador, §3.13) ----------------------------


async def get_theme(session: AsyncSession) -> dict[str, Any]:
    layout = (await session.execute(
        select(Layout).where(Layout.name == "expoinco")
    )).scalar_one_or_none()
    return {
        "id": layout.id if layout else None,
        "name": "expoinco",
        "theme": dict(layout.theme) if layout else {},
        "version": layout.version if layout else 1,
    }


async def update_theme(
    session: AsyncSession, theme: dict[str, Any], *, by_user: uuid.UUID
) -> dict[str, Any]:
    """Actualiza el tema editable (logo, colores, encabezado y pie)."""
    allowed = {
        "pagina", "logo_key", "color_dorado", "color_ondas",
        "marca_nombre", "marca_subtitulo", "marca_firma_pie",
    }
    unknown = sorted(set(theme) - allowed)
    if unknown:
        raise validation_error({"theme": f"Claves no editables: {', '.join(unknown)}."})
    layout = (await session.execute(
        select(Layout).where(Layout.name == "expoinco")
    )).scalar_one_or_none()
    if layout is None:
        layout = Layout(name="expoinco", theme={}, version=1)
        session.add(layout)
        await session.flush()
    merged = dict(layout.theme or {})
    merged.update(theme)
    layout.theme = merged
    layout.version = int(layout.version or 1) + 1
    await write_audit(
        session, action="tema_actualizado", entity="layouts", entity_id=layout.id,
        actor_user_id=by_user, diff={"keys": sorted(theme)},
    )
    await session.flush()
    return {"id": layout.id, "name": layout.name, "theme": dict(layout.theme),
            "version": layout.version}
