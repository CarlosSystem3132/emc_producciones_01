"""Esquemas Pydantic de oportunidades (leads), actividades y líneas."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field


class LeadItemOut(BaseModel):
    id: uuid.UUID
    stand_id: uuid.UUID
    package_id: uuid.UUID | None = None
    package_group_id: uuid.UUID | None = None
    price_snapshot: dict[str, Any] = Field(default_factory=dict)
    discount_pct: Decimal
    discount_reason: str

    model_config = {"from_attributes": True}


class LeadOut(BaseModel):
    id: uuid.UUID
    code: str
    company_id: uuid.UUID
    contact_id: uuid.UUID | None = None
    executive_id: uuid.UUID | None = None
    stage: str
    origin: str
    interest_level: str | None = None
    message: str
    first_contact_at: datetime | None = None
    last_activity_at: datetime
    next_action_at: datetime | None = None
    discard_reason: str | None = None
    created_at: datetime
    company_name: str | None = None
    # Contacto para la fila de «Mis oportunidades» (docs/03 §4.2).
    contact_name: str = ""
    contact_email: str = ""
    contact_whatsapp: str = ""
    contact_phone: str = ""
    items: list[LeadItemOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class TimelineEntryOut(BaseModel):
    """Fila de la línea de tiempo de la ficha (docs/03 §4.4)."""

    id: str
    # actividad | etapa | documento | envio | sistema
    kind: str
    at: datetime
    title: str
    detail: str = ""
    actor: str = ""


class LeadPatch(BaseModel):
    interest_level: str | None = None
    message: str | None = Field(default=None, max_length=2000)
    next_action_at: datetime | None = None


class ActivityIn(BaseModel):
    type: str
    summary: str = Field(min_length=1, max_length=1000)
    occurred_at: datetime | None = None
    next_action_at: datetime | None = None


class ActivityOut(BaseModel):
    id: uuid.UUID
    lead_id: uuid.UUID
    user_id: uuid.UUID | None = None
    type: str
    summary: str
    occurred_at: datetime
    next_action_at: datetime | None = None

    model_config = {"from_attributes": True}


class StageRequest(BaseModel):
    stage: str
    reason: str = Field(default="", max_length=500)


class DiscardRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class DiscountRequest(BaseModel):
    discount_pct: Decimal = Field(ge=0, le=100)
    discount_reason: str = Field(default="", max_length=500)


class ReassignRequest(BaseModel):
    executive_id: uuid.UUID
    reason: str = Field(default="reasignacion", max_length=200)


class PageOut(BaseModel):
    items: list[Any]
    next_cursor: str | None = None
