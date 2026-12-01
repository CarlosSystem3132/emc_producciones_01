"""Rutas CRUD de paquetes (`/v1/admin/packages`)."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.deps import require_roles
from app.core.errors import conflict
from app.models.identity import User
from app.models.inventory import Package
from app.modules.packages import service as packages_service
from app.modules.packages.schemas import PackageIn, PackageOut, PackagePatch

router = APIRouter(prefix="/v1/admin/packages", tags=["paquetes"])


@router.get("", response_model=list[PackageOut])
async def list_packages(
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> list[PackageOut]:
    result = await session.execute(
        select(Package).order_by(Package.sort_order, Package.name)
    )
    return [PackageOut.model_validate(p) for p in result.scalars().all()]


@router.post("", response_model=PackageOut, status_code=201)
async def create_package(
    payload: PackageIn,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> PackageOut:
    existing = (await session.execute(
        select(Package).where(Package.name == payload.name.strip())
    )).scalar_one_or_none()
    if existing is not None:
        raise conflict("package_exists", "Ya existe un paquete con ese nombre.")
    package = await packages_service.create_package(
        session, payload.model_dump(), by_user=admin.id
    )
    return PackageOut.model_validate(package)


@router.patch("/{package_id}", response_model=PackageOut)
async def update_package(
    package_id: uuid.UUID,
    payload: PackagePatch,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> PackageOut:
    package = await packages_service.get_package_or_404(session, package_id)
    package = await packages_service.update_package(
        session, package,
        {k: v for k, v in payload.model_dump().items() if v is not None},
        by_user=admin.id,
    )
    return PackageOut.model_validate(package)


@router.delete("/{package_id}", response_model=PackageOut)
async def deactivate_package(
    package_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> PackageOut:
    package = await packages_service.get_package_or_404(session, package_id)
    package = await packages_service.deactivate_package(session, package, by_user=admin.id)
    return PackageOut.model_validate(package)
