"""Paquetes: alta y edición (el precio del paquete incluye y reemplaza al de
sus stands; nunca se suman — docs/04 §1.8).

La baja es lógica (`active = false`): un paquete ofrecido no desaparece de los
`price_snapshot` históricos.
"""

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import write_audit
from app.core.errors import conflict, not_found, validation_error
from app.models.inventory import Package

EDITABLE = ("name", "price", "currency", "benefits", "applies_to", "active", "sort_order",
            "stands_count")


async def create_package(
    session: AsyncSession, data: dict[str, Any], *, by_user: uuid.UUID | None
) -> Package:
    if data.get("applies_to", "ambos") not in ("interior", "exterior", "ambos"):
        raise validation_error({"applies_to": "Debe ser interior, exterior o ambos."})
    if int(data.get("stands_count") or 1) < 1:
        raise validation_error({"stands_count": "El paquete incluye al menos un stand."})
    package = Package(
        name=data["name"].strip(),
        price=data["price"],
        currency=data.get("currency") or "USD",
        benefits=data.get("benefits") or [],
        applies_to=data.get("applies_to") or "ambos",
        active=bool(data.get("active", True)),
        sort_order=int(data.get("sort_order") or 0),
        stands_count=int(data.get("stands_count") or 1),
    )
    session.add(package)
    await write_audit(
        session, action="paquete_creado", entity="packages", entity_id=package.id,
        actor_user_id=by_user, diff={"name": package.name, "price": str(package.price)},
    )
    await session.flush()
    return package


async def update_package(
    session: AsyncSession, package: Package, data: dict[str, Any], *, by_user: uuid.UUID | None
) -> Package:
    diff: dict[str, Any] = {}
    for field in EDITABLE:
        if field in data and data[field] is not None and getattr(package, field) != data[field]:
            diff[field] = str(data[field])
            setattr(package, field, data[field])
    if int(package.stands_count) < 1:
        raise validation_error({"stands_count": "El paquete incluye al menos un stand."})
    if diff:
        await write_audit(
            session, action="paquete_actualizado", entity="packages", entity_id=package.id,
            actor_user_id=by_user, diff=diff,
        )
    await session.flush()
    return package


async def deactivate_package(
    session: AsyncSession, package: Package, *, by_user: uuid.UUID | None
) -> Package:
    """Baja lógica: el paquete deja de ofrecerse sin borrar su historia."""
    if not package.active:
        raise conflict("package_inactive", "El paquete ya está inactivo.")
    package.active = False
    await write_audit(
        session, action="paquete_desactivado", entity="packages", entity_id=package.id,
        actor_user_id=by_user, diff={"name": package.name},
    )
    await session.flush()
    return package


async def get_package_or_404(session: AsyncSession, package_id: uuid.UUID) -> Package:
    package = await session.get(Package, package_id)
    if package is None:
        raise not_found("El paquete no existe.")
    return package
