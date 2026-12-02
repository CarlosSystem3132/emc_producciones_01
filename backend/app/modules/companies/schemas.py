"""Esquemas Pydantic de empresas y contactos."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ContactIn(BaseModel):
    full_name: str = Field(default="", max_length=150)
    position: str = Field(default="", max_length=120)
    email: str | None = Field(default=None, max_length=255)
    whatsapp: str | None = Field(default=None, max_length=32)
    phone: str | None = Field(default=None, max_length=32)


class ContactOut(BaseModel):
    id: uuid.UUID
    full_name: str
    position: str
    email: str | None = None
    whatsapp_e164: str | None = None
    phone: str | None = None
    is_primary: bool
    email_valid: bool

    model_config = {"from_attributes": True}


class CompanyIn(BaseModel):
    legal_name: str = Field(min_length=2, max_length=150)
    rubro_id: uuid.UUID | None = None
    country: str = Field(default="Bolivia", max_length=60)
    department: str = Field(default="", max_length=80)
    city: str = Field(default="", max_length=80)
    tax_id: str | None = Field(default=None, max_length=40)
    website: str = Field(default="", max_length=255)
    social: dict[str, Any] = Field(default_factory=dict)
    status: str = "prospecto"
    owner_executive_id: uuid.UUID | str | None = None
    contact: ContactIn | None = None


class CompanyPatch(BaseModel):
    legal_name: str | None = Field(default=None, min_length=2, max_length=150)
    rubro_id: uuid.UUID | None = None
    country: str | None = None
    department: str | None = None
    city: str | None = None
    tax_id: str | None = None
    website: str | None = None
    social: dict[str, Any] | None = None
    status: str | None = None
    owner_executive_id: uuid.UUID | None = None


class CompanyOut(BaseModel):
    id: uuid.UUID
    legal_name: str
    rubro_id: uuid.UUID | None = None
    country: str
    department: str
    city: str
    tax_id: str | None = None
    website: str
    social: dict[str, Any] = Field(default_factory=dict)
    origin: str
    owner_executive_id: uuid.UUID | None = None
    contact_status: str
    do_not_contact: bool
    status: str
    created_at: datetime
    rubro_name: str | None = None
    last_activity_at: datetime | None = None
    contact: ContactOut | None = None

    model_config = {"from_attributes": True}


class DoNotContactRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class BulkReassignRequest(BaseModel):
    company_ids: list[uuid.UUID]
    to_executive: uuid.UUID


class PageOut(BaseModel):
    items: list[Any]
    next_cursor: str | None = None
