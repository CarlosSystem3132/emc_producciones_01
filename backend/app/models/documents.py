"""Documentos y plantillas (docs/04 §1.4; Fase 2 crea la constancia automática).

Los layouts viven en el repositorio (`templates/layouts/expoinco/`); el tema
(logo, colores, encabezado y pie) es editable por el administrador en `layouts`.
El PDF se genera bajo demanda desde `data_snapshot` + versión de plantilla.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import TimestampsMixin

KIND_CHECK = (
    "kind IN ('constancia','invitacion','invitacion_comercial','propuesta','contrato','nutricion')"
)


class Layout(TimestampsMixin, Base):
    """Tema del diseño EXPOINCO (el HTML y CSS viven en el repositorio)."""

    __tablename__ = "layouts"
    __table_args__ = (CheckConstraint("name = 'expoinco'", name="ck_layouts_name"),)

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    theme: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")


class Template(TimestampsMixin, Base):
    """Plantilla de documento (solo el administrador la edita; docs/04 §5)."""

    __tablename__ = "templates"
    __table_args__ = (
        CheckConstraint(KIND_CHECK, name="ck_templates_kind"),
        CheckConstraint("channel IN ('pdf','correo_texto')", name="ck_templates_channel"),
        CheckConstraint("status IN ('borrador','activa','archivada')", name="ck_templates_status"),
    )

    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    channel: Mapped[str] = mapped_column(String(20), nullable=False)
    layout_ref: Mapped[str | None] = mapped_column(String(120))
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="borrador")
    current_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("template_versions.id", ondelete="SET NULL")
    )


class TemplateVersion(TimestampsMixin, Base):
    """Versión inmutable de una plantilla (cuerpo = lista de bloques)."""

    __tablename__ = "template_versions"
    __table_args__ = (
        Index("uq_template_versions_template_version", "template_id", "version", unique=True),
    )

    template_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("templates.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    subject: Mapped[str | None] = mapped_column(String(255))
    body: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    variables_used: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )


class Document(TimestampsMixin, Base):
    """Documento generado (la constancia de solicitud es automática, AF-01)."""

    __tablename__ = "documents"
    __table_args__ = (
        Index("ix_documents_lead_status", "lead_id", "status"),
        CheckConstraint(KIND_CHECK, name="ck_documents_kind"),
        CheckConstraint(
            "status IN ('borrador','en_revision','aprobado','enviado','anulado')",
            name="ck_documents_status",
        ),
        CheckConstraint(
            "created_by_kind IN ('agente','usuario','sistema')",
            name="ck_documents_created_by_kind",
        ),
    )

    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    lead_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("leads.id", ondelete="SET NULL")
    )
    company_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), nullable=False
    )
    template_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("template_versions.id", ondelete="RESTRICT"), nullable=False
    )
    data_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    edited_blocks: Mapped[dict | None] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="borrador")
    file_key: Mapped[str | None] = mapped_column(String(255))
    created_by_kind: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="sistema"
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
