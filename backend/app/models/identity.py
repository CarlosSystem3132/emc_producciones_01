"""Identidad y configuración (docs/04 §1.1)."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import CITEXT, INET, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import TimestampsMixin, TimestampsOnlyMixin, UUIDPkMixin


class User(TimestampsMixin, Base):
    """Usuario de los paneles: administrador, ejecutivo o Presidencia."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('admin','ejecutivo','presidencia')", name="ck_users_role"
        ),
        CheckConstraint(
            "status IN ('activo','bloqueado','inactivo')", name="ck_users_status"
        ),
    )

    email: Mapped[str] = mapped_column(CITEXT, unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="activo")
    must_change_password: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    failed_logins: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ExecutiveProfile(TimestampsOnlyMixin, Base):
    """Perfil público del ejecutivo (aparece en documentos y enlaces wa.me).

    Su clave es `user_id` (docs/04 §1.1), sin id propio.
    """

    __tablename__ = "executive_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    display_name: Mapped[str] = mapped_column(String(150), nullable=False)
    job_title: Mapped[str] = mapped_column(String(120), nullable=False, server_default="")
    experience: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    whatsapp_e164: Mapped[str] = mapped_column(String(20), nullable=False)
    public_email: Mapped[str | None] = mapped_column(CITEXT)
    avatar_key: Mapped[str | None] = mapped_column(String(255))
    accepts_assignments: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    sales_goal: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))


class RefreshToken(UUIDPkMixin, Base):
    """Token de refresco rotativo; solo se guarda su hash SHA-256."""

    __tablename__ = "refresh_tokens"
    __table_args__ = (Index("ix_refresh_tokens_user_id", "user_id"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    user_agent: Mapped[str | None] = mapped_column(String(255))
    ip: Mapped[str | None] = mapped_column(INET)


class OrganizationSetting(Base):
    """Ajustes de la organización en claves JSONB (docs/04 §1.1, lista de claves)."""

    __tablename__ = "organization_settings"

    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    updated_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class Event(TimestampsMixin, Base):
    """Evento de negocio (uno solo en esta edición)."""

    __tablename__ = "events"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    event_date: Mapped[date | None] = mapped_column(Date)
    venue: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    goals: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")


class SenderAccount(TimestampsMixin, Base):
    """Buzón SMTP de la empresa. La contraseña vive SOLO en n8n (`n8n_credential` es el nombre)."""

    __tablename__ = "sender_accounts"
    __table_args__ = (
        CheckConstraint("status IN ('activa','pausada','error')", name="ck_sender_accounts_status"),
    )

    email: Mapped[str] = mapped_column(CITEXT, unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="activa")
    daily_cap: Mapped[int] = mapped_column(Integer, nullable=False, server_default="200")
    warmup_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    n8n_credential: Mapped[str] = mapped_column(String(120), nullable=False, server_default="")


class AuditLog(UUIDPkMixin, Base):
    """Trazabilidad de acciones críticas (sin `updated_at`, solo lectura)."""

    __tablename__ = "audit_log"
    __table_args__ = (
        Index("ix_audit_log_entity_created", "entity", "entity_id", "created_at"),
        CheckConstraint("actor_kind IN ('usuario','sistema','agente')", name="ck_audit_log_actor_kind"),
    )

    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    actor_kind: Mapped[str] = mapped_column(String(20), nullable=False, server_default="usuario")
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    entity: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(64))
    diff: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    ip: Mapped[str | None] = mapped_column(INET)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
