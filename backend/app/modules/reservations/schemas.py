"""Esquemas Pydantic de reservas y ventas."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field


class ReserveRequest(BaseModel):
    lead_id: uuid.UUID


class SellRequest(BaseModel):
    total_amount: Decimal | None = None
    manual_reason: str = Field(default="", max_length=500)
    advance_amount: Decimal | None = None
    proof_key: str | None = Field(default=None, max_length=255)
    contract_key: str | None = Field(default=None, max_length=255)
    notes: str = Field(default="", max_length=2000)


class ReleaseRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)
    lead_target_stage: str = "descartado"


class CancelSaleRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)
    lead_target_stage: str = "negociacion"


class ReservationOut(BaseModel):
    id: uuid.UUID
    lead_id: uuid.UUID
    stand_id: uuid.UUID
    package_id: uuid.UUID | None = None
    executive_id: uuid.UUID
    status: str
    reserved_at: datetime
    sold_at: datetime | None = None
    total_amount: Decimal | None = None
    advance_amount: Decimal | None = None
    currency: str
    proof_key: str | None = None
    contract_key: str | None = None
    price_snapshot: dict[str, Any] = Field(default_factory=dict)
    notes: str = ""

    model_config = {"from_attributes": True}


class DirectSaleCompany(BaseModel):
    """Empresa existente (`id`) o datos para crearla en el momento."""

    id: uuid.UUID | None = None
    legal_name: str | None = Field(default=None, max_length=150)
    rubro_id: uuid.UUID | None = None
    country: str | None = None
    department: str | None = None
    city: str | None = None
    tax_id: str | None = None


class DirectSaleContact(BaseModel):
    full_name: str = Field(default="", max_length=150)
    position: str = Field(default="", max_length=120)
    email: str | None = None
    whatsapp: str | None = None
    phone: str | None = None


class DirectSaleStand(BaseModel):
    stand_id: uuid.UUID
    package_id: uuid.UUID | None = None


class DirectSaleRequest(BaseModel):
    company: DirectSaleCompany
    contact: DirectSaleContact | None = None
    stands: list[DirectSaleStand] = Field(min_length=1)
    executive_id: uuid.UUID
    total_amount: Decimal | None = None
    manual_reason: str = Field(default="", max_length=500)
    advance_amount: Decimal | None = None
    sale_date: datetime | None = None
    proof_key: str | None = None
    contract_key: str | None = None
    notes: str = Field(default="", max_length=2000)


class DirectSaleOut(BaseModel):
    lead_id: str
    lead_code: str
    company_id: str
    total: str
    stands: list[str]
    duplicates: list[str]


class PageOut(BaseModel):
    items: list[Any]
    next_cursor: str | None = None
