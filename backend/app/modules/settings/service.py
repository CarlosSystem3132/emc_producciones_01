"""Acceso a los ajustes de la organización (`organization_settings`)."""

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.identity import OrganizationSetting


async def get_setting(session: AsyncSession, key: str, default: Any = None) -> Any:
    """Lee un ajuste; devuelve `default` si no está configurado."""
    row = await session.get(OrganizationSetting, key)
    return row.value if row is not None else default


async def set_setting(
    session: AsyncSession, key: str, value: Any,
    updated_by: uuid.UUID | None = None,
) -> OrganizationSetting:
    """Crea o actualiza un ajuste (solo administrador; queda auditado por el router)."""
    row = await session.get(OrganizationSetting, key)
    if row is None:
        row = OrganizationSetting(key=key, value=value, updated_by=updated_by)
        session.add(row)
    else:
        row.value = value
        row.updated_by = updated_by
    await session.flush()
    return row
