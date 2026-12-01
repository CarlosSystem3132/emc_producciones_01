"""Esquemas Pydantic del módulo de usuarios y ejecutivos."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, EmailStr, Field


class ProfileIn(BaseModel):
    display_name: str | None = None
    job_title: str | None = None
    experience: str | None = None
    whatsapp_e164: str | None = None
    public_email: str | None = None
    accepts_assignments: bool | None = None
    sales_goal: Decimal | None = None


class ProfileOut(BaseModel):
    display_name: str = ""
    job_title: str = ""
    experience: str = ""
    whatsapp_e164: str = ""
    public_email: str | None = None
    accepts_assignments: bool = True
    sales_goal: Decimal | None = None

    model_config = {"from_attributes": True}


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    role: str
    password: str | None = Field(default=None, min_length=10, max_length=128)
    profile: ProfileIn | None = None


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    role: str | None = None
    profile: ProfileIn | None = None


class UserOut(BaseModel):
    id: uuid.UUID
    email: EmailStr
    full_name: str
    role: str
    status: str
    must_change_password: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class UserCreated(BaseModel):
    user: UserOut
    temp_password: str


class StatusChangeRequest(BaseModel):
    reason: str = Field(default="", max_length=500)


class ExecutiveOut(BaseModel):
    user: UserOut
    profile: ProfileOut | None = None
    open_leads: int = 0
    sold_reservations: int = 0
    sold_amount: Decimal = Decimal("0")


class PerformanceOut(BaseModel):
    user_id: uuid.UUID
    funnel: dict[str, int]
    sold_reservations: int
    sold_amount: Decimal
    sales_goal: Decimal | None = None


class PageOut(BaseModel):
    items: list[Any]
    next_cursor: str | None = None
