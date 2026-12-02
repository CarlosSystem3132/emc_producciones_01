"""Automatización: latido de n8n y aprobaciones (docs/04 §1.5).

Cada llamada de `/v1/internal/*` registra una fila aquí; la API la usa para
detectar que n8n se detuvo (los endpoints llegan en la Fase 2).
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import UUIDPkMixin


class AutomationRun(UUIDPkMixin, Base):
    """Registro de una ejecución de automatización (sin `updated_at`)."""

    __tablename__ = "automation_runs"
    __table_args__ = (
        Index("ix_automation_runs_workflow_created", "workflow", text("created_at DESC")),
        CheckConstraint("status IN ('ok','error')", name="ck_automation_runs_status"),
    )

    workflow: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False, server_default="ok")
    processed: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    detail: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Approval(UUIDPkMixin, Base):
    """Aprobación humana de una entidad (docs/04 §1.5; AF-07 «Enviar a revisión»)."""

    __tablename__ = "approvals"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pendiente','aprobado','rechazado')", name="ck_approvals_status"
        ),
        Index("ix_approvals_entity", "entity_type", "entity_id"),
    )

    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(40), nullable=False)
    requested_by_kind: Mapped[str] = mapped_column(String(20), nullable=False, default="usuario")
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="pendiente")
    decided_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str] = mapped_column(String(1000), nullable=False, default="")
