"""Núcleo comercial: empresas, contactos, leads, reservas, importación y exclusión (docs/04 §1.3)."""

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
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import CITEXT, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import TimestampsMixin, UUIDPkMixin


class Rubro(TimestampsMixin, Base):
    """Rubro de la empresa (catálogo editable por el administrador)."""

    __tablename__ = "rubros"

    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")


class Company(TimestampsMixin, Base):
    """Empresa del CRM. El filtro por propietario se aplica en la capa de repositorio."""

    __tablename__ = "companies"
    __table_args__ = (
        Index("ix_companies_normalized_name_trgm", "normalized_name",
              postgresql_using="gin", postgresql_ops={"normalized_name": "gin_trgm_ops"}),
        Index("ix_companies_owner_status", "owner_executive_id", "status"),
        CheckConstraint(
            "origin IN ('carga_ejecutivo','carga_admin','web','chat','whatsapp','campana','prospeccion')",
            name="ck_companies_origin",
        ),
        CheckConstraint(
            "contact_status IN ('con_contacto','sin_contacto')", name="ck_companies_contact_status"
        ),
        CheckConstraint(
            "status IN ('sugerida','prospecto','en_gestion','cliente','descartada')",
            name="ck_companies_status",
        ),
    )

    legal_name: Mapped[str] = mapped_column(String(200), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(200), nullable=False)
    rubro_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("rubros.id", ondelete="SET NULL"))
    country: Mapped[str] = mapped_column(String(60), nullable=False, server_default="Bolivia")
    department: Mapped[str] = mapped_column(String(80), nullable=False, server_default="")
    city: Mapped[str] = mapped_column(String(80), nullable=False, server_default="")
    tax_id: Mapped[str | None] = mapped_column(String(40))
    website: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    social: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    origin: Mapped[str] = mapped_column(String(20), nullable=False)
    owner_executive_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    contact_status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="con_contacto")
    do_not_contact: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="prospecto")
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )


class Contact(TimestampsMixin, Base):
    """Contacto de una empresa."""

    __tablename__ = "contacts"
    __table_args__ = (
        Index("ix_contacts_email_lower", func.lower(text("email"))),
        Index("ix_contacts_whatsapp", "whatsapp_e164"),
    )

    company_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), nullable=False
    )
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    position: Mapped[str] = mapped_column(String(120), nullable=False, server_default="")
    email: Mapped[str | None] = mapped_column(CITEXT)
    whatsapp_e164: Mapped[str | None] = mapped_column(String(20))
    phone: Mapped[str | None] = mapped_column(String(30))
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    email_valid: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")


class Lead(TimestampsMixin, Base):
    """Oportunidad comercial. `executive_id` admite NULL solo cuando no hay candidatos (docs/04 §3.9)."""

    __tablename__ = "leads"
    __table_args__ = (
        Index("ix_leads_executive_stage", "executive_id", "stage"),
        Index("ix_leads_last_activity", "last_activity_at"),
        CheckConstraint(
            "stage IN ('nuevo','contactado','interesado','propuesta_enviada','negociacion',"
            "'reservado','vendido','descartado')",
            name="ck_leads_stage",
        ),
        CheckConstraint(
            "origin IN ('carga_ejecutivo','carga_admin','web','chat','whatsapp','campana','prospeccion')",
            name="ck_leads_origin",
        ),
        CheckConstraint(
            "interest_level IS NULL OR interest_level IN ('bajo','medio','alto')",
            name="ck_leads_interest_level",
        ),
    )

    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    company_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), nullable=False
    )
    contact_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("contacts.id", ondelete="SET NULL")
    )
    executive_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    stage: Mapped[str] = mapped_column(String(30), nullable=False, server_default="nuevo")
    origin: Mapped[str] = mapped_column(String(20), nullable=False)
    interest_level: Mapped[str | None] = mapped_column(String(10))
    message: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    first_contact_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_activity_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    next_action_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    discard_reason: Mapped[str | None] = mapped_column(Text)


class LeadItem(TimestampsMixin, Base):
    """Línea de stand de una oportunidad, con precio congelado (`price_snapshot`, docs/04 §1.8)."""

    __tablename__ = "lead_items"

    lead_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("leads.id", ondelete="CASCADE"), nullable=False
    )
    stand_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("stands.id"), nullable=False)
    package_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("packages.id", ondelete="SET NULL"))
    package_group_id: Mapped[uuid.UUID | None] = mapped_column()
    price_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    discount_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, server_default="0")
    discount_reason: Mapped[str] = mapped_column(Text, nullable=False, server_default="")


class Activity(TimestampsMixin, Base):
    """Actividad registrada sobre un lead."""

    __tablename__ = "activities"
    __table_args__ = (
        Index("ix_activities_lead_occurred", "lead_id", text("occurred_at DESC")),
        CheckConstraint(
            "type IN ('llamada','whatsapp','correo','reunion','nota','sistema')",
            name="ck_activities_type",
        ),
    )

    lead_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("leads.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    next_action_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Reservation(TimestampsMixin, Base):
    """Reserva o venta de un stand. A lo sumo una reserva activa por stand (índice parcial)."""

    __tablename__ = "reservations"
    __table_args__ = (
        Index(
            "uq_reservations_stand_active",
            "stand_id",
            unique=True,
            postgresql_where=text("status IN ('reservado','vendido')"),
        ),
        CheckConstraint(
            "status IN ('reservado','vendido','cancelado')", name="ck_reservations_status"
        ),
    )

    lead_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("leads.id", ondelete="CASCADE"), nullable=False)
    stand_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("stands.id"), nullable=False)
    package_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("packages.id", ondelete="SET NULL"))
    executive_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="reservado")
    reserved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    sold_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    total_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    advance_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(10), nullable=False, server_default="USD")
    proof_key: Mapped[str | None] = mapped_column(String(255))
    contract_key: Mapped[str | None] = mapped_column(String(255))
    price_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    notes: Mapped[str] = mapped_column(Text, nullable=False, server_default="")


class AssignmentHistory(UUIDPkMixin, Base):
    """Trazabilidad de asignaciones y reasignaciones de leads."""

    __tablename__ = "assignment_history"
    __table_args__ = (
        CheckConstraint(
            "reason IN ('auto','manual','reasignacion_masiva','bloqueo_ejecutivo')",
            name="ck_assignment_history_reason",
        ),
    )

    lead_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("leads.id", ondelete="CASCADE"), nullable=False)
    from_executive: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    to_executive: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    reason: Mapped[str] = mapped_column(String(30), nullable=False)
    by_user: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class DuplicateCandidate(TimestampsMixin, Base):
    """Posible duplicado entre empresas. Decide el administrador; nunca se fusiona solo."""

    __tablename__ = "duplicate_candidates"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pendiente','vinculado','distinto','fusionado')",
            name="ck_duplicate_candidates_status",
        ),
    )

    company_a: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), nullable=False
    )
    company_b: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), nullable=False
    )
    score: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False, server_default="0")
    signals: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="pendiente")
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Import(TimestampsMixin, Base):
    """Carga de empresas desde Excel/CSV (Fase 1: AF-05)."""

    __tablename__ = "imports"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    total: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    ok: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    duplicates: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    errors: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="pendiente")


class ImportRow(UUIDPkMixin, Base):
    """Fila procesada (o pendiente) de una importación."""

    __tablename__ = "import_rows"

    import_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("imports.id", ondelete="CASCADE"), nullable=False
    )
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    data: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    result: Mapped[str] = mapped_column(String(20), nullable=False, server_default="pendiente")
    error: Mapped[str] = mapped_column(Text, nullable=False, server_default="")


class SuppressionList(TimestampsMixin, Base):
    """Lista de exclusión de envíos (intocable: AF-15)."""

    __tablename__ = "suppression_list"
    __table_args__ = (
        UniqueConstraint("kind", "value", name="uq_suppression_kind_value"),
        CheckConstraint("kind IN ('email','dominio','telefono')", name="ck_suppression_kind"),
    )

    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    value: Mapped[str] = mapped_column(String(255), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    source: Mapped[str] = mapped_column(String(40), nullable=False, server_default="manual")
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
