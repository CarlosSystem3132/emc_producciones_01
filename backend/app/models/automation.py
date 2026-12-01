"""Automatización: latido de n8n (docs/04 §1.5).

Cada llamada de `/v1/internal/*` registra una fila aquí; la API la usa para
detectar que n8n se detuvo (los endpoints llegan en la Fase 2).
"""

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Index, Integer, String, Text, func, text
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
