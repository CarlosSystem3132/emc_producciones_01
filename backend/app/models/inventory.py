"""Inventario: zonas, stands, paquetes y eventos de stand (docs/04 §1.2)."""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import TimestampsMixin, UUIDPkMixin


class Zone(TimestampsMixin, Base):
    """Zona del recinto (docs/01 §5: Este, Oeste, Norte, Sur)."""

    __tablename__ = "zones"
    __table_args__ = (
        CheckConstraint("name IN ('este','oeste','norte','sur')", name="ck_zones_name"),
    )

    name: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)


class Stand(TimestampsMixin, Base):
    """Stand del plano. El bloqueo atómico se hace con UPDATE condicional (docs/02 §3)."""

    __tablename__ = "stands"
    __table_args__ = (
        Index("ix_stands_status_hold", "status", "hold_expires_at"),
        CheckConstraint(
            "status IN ('disponible','bloqueado_temporal','reservado','vendido')",
            name="ck_stands_status",
        ),
        CheckConstraint("type IN ('interior','exterior')", name="ck_stands_type"),
    )

    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    zone_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("zones.id"), nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    area_m2: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False, server_default="9")
    price_per_m2: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, server_default="USD")
    status: Mapped[str] = mapped_column(String(30), nullable=False, server_default="disponible")
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    hold_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    held_by_lead_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("leads.id", ondelete="SET NULL")
    )
    map_ref: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    notes: Mapped[str] = mapped_column(Text, nullable=False, server_default="")


class Package(TimestampsMixin, Base):
    """Paquete de participación. Incluye y REEMPLAZA el precio de sus stands (docs/04 §1.8)."""

    __tablename__ = "packages"
    __table_args__ = (
        CheckConstraint("applies_to IN ('interior','exterior','ambos')", name="ck_packages_applies_to"),
        CheckConstraint("stands_count >= 1", name="ck_packages_stands_count"),
    )

    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, server_default="USD")
    benefits: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    applies_to: Mapped[str] = mapped_column(String(20), nullable=False, server_default="ambos")
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    stands_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")


class StandEvent(UUIDPkMixin, Base):
    """Historial de transiciones del stand (sin `updated_at`; se escribe en la misma transacción)."""

    __tablename__ = "stand_events"
    __table_args__ = (Index("ix_stand_events_stand_created", "stand_id", "created_at"),)

    stand_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("stands.id", ondelete="CASCADE"), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(30))
    to_status: Mapped[str] = mapped_column(String(30), nullable=False)
    actor_kind: Mapped[str] = mapped_column(String(20), nullable=False, server_default="sistema")
    actor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    lead_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("leads.id", ondelete="SET NULL"))
    reason: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
