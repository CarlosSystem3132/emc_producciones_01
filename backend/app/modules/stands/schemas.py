"""Esquemas Pydantic del inventario (stands, zonas y eventos de stand)."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field


class ZoneIn(BaseModel):
    name: str = Field(min_length=3, max_length=20)


class ZoneOut(BaseModel):
    id: uuid.UUID
    name: str

    model_config = {"from_attributes": True}


class StandIn(BaseModel):
    code: str = Field(min_length=1, max_length=20)
    zone_id: uuid.UUID
    type: str
    area_m2: Decimal = Decimal("9")
    price_per_m2: Decimal
    currency: str = "USD"
    map_ref: dict[str, Any] = Field(default_factory=dict)
    notes: str = ""


class StandPatch(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=20)
    zone_id: uuid.UUID | None = None
    type: str | None = None
    area_m2: Decimal | None = None
    price_per_m2: Decimal | None = None
    map_ref: dict[str, Any] | None = None
    notes: str | None = None


class StandOut(BaseModel):
    id: uuid.UUID
    code: str
    zone_id: uuid.UUID
    type: str
    area_m2: Decimal
    price_per_m2: Decimal
    currency: str
    status: str
    enabled: bool
    hold_expires_at: datetime | None = None
    held_by_lead_id: uuid.UUID | None = None
    map_ref: dict[str, Any] = Field(default_factory=dict)
    notes: str = ""

    model_config = {"from_attributes": True}


class StandClientOut(StandOut):
    """Vista del ejecutivo: incluye cliente solo en sus propios stands."""

    zone_name: str = ""
    lead_code: str | None = None
    company_name: str | None = None


class TransitionRequest(BaseModel):
    to_status: str
    # El cambio manual de estado exige motivo (docs/03 §3.10).
    reason: str = Field(min_length=1, max_length=500)
    lead_id: uuid.UUID | None = None


class StandEventOut(BaseModel):
    id: uuid.UUID
    from_status: str | None
    to_status: str
    actor_kind: str
    actor_id: uuid.UUID | None = None
    lead_id: uuid.UUID | None = None
    reason: str
    created_at: datetime

    model_config = {"from_attributes": True}


class BulkPriceRequest(BaseModel):
    stand_ids: list[uuid.UUID]
    price_per_m2: Decimal
    dry_run: bool = False


class PageOut(BaseModel):
    items: list[Any]
    next_cursor: str | None = None
