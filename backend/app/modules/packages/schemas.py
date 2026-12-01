"""Esquemas Pydantic de paquetes."""

import uuid
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field


class PackageIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    price: Decimal
    currency: str = "USD"
    benefits: list[Any] = Field(default_factory=list)
    applies_to: str = "ambos"
    active: bool = True
    sort_order: int = 0
    stands_count: int = Field(default=1, ge=1)


class PackagePatch(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    price: Decimal | None = None
    currency: str | None = None
    benefits: list[Any] | None = None
    applies_to: str | None = None
    active: bool | None = None
    sort_order: int | None = None
    stands_count: int | None = Field(default=None, ge=1)


class PackageOut(BaseModel):
    id: uuid.UUID
    name: str
    price: Decimal
    currency: str
    benefits: list[Any]
    applies_to: str
    active: bool
    sort_order: int
    stands_count: int

    model_config = {"from_attributes": True}
