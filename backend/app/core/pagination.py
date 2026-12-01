"""Paginación por cursor para las listas de la API (docs/04 §6).

El cursor es opaco para el cliente: base64url de `{"ts": ..., "id": ...}` con la
última fila devuelta. La consulta se ordena por `created_at DESC, id DESC` y la
página siguiente toma las filas estrictamente anteriores a ese punto.
"""

import base64
import json
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import Select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import validation_error

DEFAULT_LIMIT = 25
MAX_LIMIT = 100


@dataclass
class Page:
    """Página de resultados con cursor para la siguiente (None = última)."""

    items: list[Any]
    next_cursor: str | None


def encode_cursor(ts: datetime, item_id: uuid.UUID) -> str:
    raw = json.dumps({"ts": ts.isoformat(), "id": str(item_id)}).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        data = json.loads(base64.urlsafe_b64decode(padded))
        return datetime.fromisoformat(data["ts"]), uuid.UUID(data["id"])
    except (ValueError, KeyError, TypeError):
        raise validation_error({"cursor": "El cursor no es válido."}) from None


async def paginate(
    session: AsyncSession,
    stmt: Select,
    *,
    cursor: str | None = None,
    limit: int = DEFAULT_LIMIT,
    ts_column: Any,
    id_column: Any,
) -> Page:
    """Ejecuta `stmt` paginado por `(ts, id)` en orden descendente."""
    limit = max(1, min(limit, MAX_LIMIT))
    stmt = stmt.order_by(ts_column.desc(), id_column.desc())
    if cursor:
        ts, item_id = decode_cursor(cursor)
        stmt = stmt.where(tuple_(ts_column, id_column) < (ts, item_id))
    result = await session.execute(stmt.limit(limit + 1))
    rows = list(result.scalars().all())
    next_cursor = None
    if len(rows) > limit:
        rows = rows[:limit]
        last = rows[-1]
        next_cursor = encode_cursor(last.created_at, last.id)
    return Page(items=rows, next_cursor=next_cursor)
