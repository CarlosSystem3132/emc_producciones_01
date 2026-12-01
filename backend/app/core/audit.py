"""Escritura de auditoría (docs/04 §1.1: tabla `audit_log`).

Toda acción crítica debe registrar aquí su rastro en la MISMA transacción
que la operación (AGENTS.md regla 8 para transiciones de stand).
"""

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.identity import AuditLog


async def write_audit(
    session: AsyncSession,
    *,
    action: str,
    entity: str,
    entity_id: str | uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
    actor_kind: str = "usuario",
    diff: dict[str, Any] | None = None,
    ip: str | None = None,
) -> AuditLog:
    """Registra una entrada de auditoría. No confirma la transacción."""
    entry = AuditLog(
        actor_user_id=actor_user_id,
        actor_kind=actor_kind,
        action=action,
        entity=entity,
        entity_id=str(entity_id) if entity_id is not None else None,
        diff=diff or {},
        ip=ip,
    )
    session.add(entry)
    return entry
