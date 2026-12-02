"""Comunicación: cola de envíos y notificaciones de panel (docs/04 §1.4).

`outbound_messages` es la ÚNICA cola de la plataforma: la API arma los mensajes
y n8n los envía (AGENTS.md regla 4). `notifications.dedup_key` garantiza que
cada alerta se crea una sola vez por condición.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import TimestampsMixin


class OutboundMessage(TimestampsMixin, Base):
    """Mensaje pendiente de envío por n8n (correo o enlace de WhatsApp)."""

    __tablename__ = "outbound_messages"
    __table_args__ = (
        Index("ix_outbound_status_scheduled", "status", "scheduled_at"),
        CheckConstraint("channel IN ('correo','whatsapp_link')", name="ck_outbound_channel"),
        CheckConstraint(
            "kind IN ('invitacion','constancia','propuesta','contrato','nutricion','interno')",
            name="ck_outbound_kind",
        ),
        CheckConstraint(
            "status IN ('en_cola','enviando','enviado','fallido','cancelado','omitido')",
            name="ck_outbound_status",
        ),
    )

    channel: Mapped[str] = mapped_column(String(20), nullable=False, server_default="correo")
    # Los mensajes internos (avisos, alertas) no tienen empresa asociada.
    company_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), nullable=True
    )
    contact_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("contacts.id", ondelete="SET NULL")
    )
    lead_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("leads.id", ondelete="SET NULL"))
    campaign_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True
    )
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    to_address: Mapped[str] = mapped_column(String(255), nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False, server_default="")
    body: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    reply_to: Mapped[str | None] = mapped_column(String(255))
    sender_account_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("sender_accounts.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="en_cola")
    scheduled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    claim_token: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    idempotency_key: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)


class Campaign(TimestampsMixin, Base):
    """Campaña de difusión por lotes (docs/04 §1.4, AF-06)."""

    __tablename__ = "campaigns"
    __table_args__ = (
        CheckConstraint(
            "status IN ('borrador','programada','en_curso','pausada','finalizada','cancelada')",
            name="ck_campaigns_status",
        ),
    )

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    segment: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    template_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("template_versions.id", ondelete="RESTRICT"), nullable=False
    )
    sender_account_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("sender_accounts.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="borrador")
    daily_cap: Mapped[int] = mapped_column(Integer, nullable=False, server_default="50")
    batch_size: Mapped[int] = mapped_column(Integer, nullable=False, server_default="10")
    interval_min: Mapped[int] = mapped_column(Integer, nullable=False, server_default="20")
    interval_max: Mapped[int] = mapped_column(Integer, nullable=False, server_default="40")
    window: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    followup_days: Mapped[int | None] = mapped_column(Integer)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Notification(TimestampsMixin, Base):
    """Notificación de panel (y correo interno cuando `channel = 'correo'`)."""

    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint("channel IN ('panel','correo')", name="ck_notifications_channel"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(60), nullable=False)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    channel: Mapped[str] = mapped_column(String(20), nullable=False, server_default="panel")
    dedup_key: Mapped[str | None] = mapped_column(String(200), unique=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Conversation(TimestampsMixin, Base):
    """Sesión del chat de atención (AF-09; sin LLM en la Fase 2: solo FAQ)."""

    __tablename__ = "conversations"
    __table_args__ = (
        Index("ix_conversations_session", "session_id"),
        CheckConstraint("status IN ('abierta','derivada','cerrada')", name="ck_conversations_status"),
    )

    session_id: Mapped[str] = mapped_column(String(64), nullable=False)
    lead_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("leads.id", ondelete="SET NULL")
    )
    intent: Mapped[str] = mapped_column(String(40), nullable=False, server_default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="abierta")


class ChatMessage(TimestampsMixin, Base):
    """Mensaje del chat (usuario, asistente o sistema)."""

    __tablename__ = "chat_messages"
    __table_args__ = (
        CheckConstraint("role IN ('usuario','asistente','sistema')", name="ck_chat_messages_role"),
    )

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    provider: Mapped[str | None] = mapped_column(String(40))
    model: Mapped[str | None] = mapped_column(String(80))
    tokens: Mapped[int | None] = mapped_column(Integer)


class FaqItem(TimestampsMixin, Base):
    """Pregunta frecuente con búsqueda de texto completo en español (AF-09)."""

    __tablename__ = "faq_items"
    __table_args__ = (Index("ix_faq_items_search", "search", postgresql_using="gin"),)

    question: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    keywords: Mapped[list] = mapped_column(ARRAY(Text), nullable=False, server_default="{}")
    language: Mapped[str] = mapped_column(String(10), nullable=False, server_default="es")
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    search: Mapped[object | None] = mapped_column(
        TSVECTOR(),
        Computed(
            "to_tsvector('spanish', coalesce(question, '') || ' ' || coalesce(answer, ''))",
            persisted=True,
        ),
    )


class Announcement(TimestampsMixin, Base):
    """Comunicado del panel (todos los roles o un ejecutivo; AF-16)."""

    __tablename__ = "announcements"
    __table_args__ = (
        CheckConstraint("audience IN ('todos','ejecutivo')", name="ck_announcements_audience"),
        CheckConstraint("priority IN ('normal','alta')", name="ck_announcements_priority"),
    )

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    audience: Mapped[str] = mapped_column(String(20), nullable=False)
    audience_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    priority: Mapped[str] = mapped_column(String(10), nullable=False, server_default="normal")
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )


class AnnouncementRead(Base):
    """Lectura de un comunicado (PK compuesta, sin timestamps)."""

    __tablename__ = "announcement_reads"

    announcement_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("announcements.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    read_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
