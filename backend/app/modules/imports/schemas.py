"""Esquemas Pydantic del módulo de importación."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ImportRowOut(BaseModel):
    row_number: int
    result: str
    error: str
    data: dict[str, Any]

    model_config = {"from_attributes": True}


class ImportOut(BaseModel):
    id: uuid.UUID
    filename: str
    status: str
    total: int
    ok: int
    duplicates: int
    errors: int
    created_at: datetime

    model_config = {"from_attributes": True}


class ImportDetail(BaseModel):
    summary: ImportOut
    rows: list[ImportRowOut]


class ConfirmRequest(BaseModel):
    """`assign_to`: «equitativo», «sin_asignar» o el id del ejecutivo."""

    assign_to: str = Field(default="equitativo", max_length=40)


class ImportSummaryOut(BaseModel):
    nuevas: int
    duplicadas: int
    errores: int
    sin_contacto: int
