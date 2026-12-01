"""Tipos base compartidos por los modelos ORM."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column


class UUIDPkMixin:
    """Clave primaria UUID (docs/04: convención `uuid` para claves)."""

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)


class TimestampsOnlyMixin:
    """Solo `created_at` / `updated_at`, para tablas cuya clave natural no es un UUID propio."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class TimestampsMixin(UUIDPkMixin, TimestampsOnlyMixin):
    """Clave UUID + `created_at` / `updated_at` en UTC (convención docs/04)."""
