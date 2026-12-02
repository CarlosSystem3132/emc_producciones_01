"""Rutas de empresas y contactos.

`/v1/admin/companies` (toda la cartera) y `/v1/exec/companies` (solo la propia).
El filtro por propietario se aplica aquí, en la única capa de acceso a datos
(docs/04 §5).
"""

import uuid

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.deps import require_roles
from app.core.errors import forbidden, not_found
from app.core.pagination import paginate
from app.models.commercial import Company, Contact
from app.models.identity import User
from app.modules.companies import service as companies_service
from app.modules.companies.schemas import (
    BulkReassignRequest,
    CompanyIn,
    CompanyOut,
    CompanyPatch,
    ContactIn,
    ContactOut,
    DoNotContactRequest,
    PageOut,
)

admin_router = APIRouter(prefix="/v1/admin/companies", tags=["empresas"])
exec_router = APIRouter(prefix="/v1/exec/companies", tags=["empresas"])


async def _company_or_404(session: AsyncSession, company_id: uuid.UUID) -> Company:
    company = await session.get(Company, company_id)
    if company is None:
        raise not_found("La empresa no existe.")
    return company


def _require_own(user: User, company: Company) -> None:
    if user.role != "admin" and company.owner_executive_id != user.id:
        raise forbidden("Esta empresa pertenece a otro ejecutivo.")


async def _attach_contacts(
    session: AsyncSession, companies: list[Company]
) -> list[CompanyOut]:
    """Filas de empresa con contacto principal, rubro y última actividad por lote."""
    if not companies:
        return []
    ids = [c.id for c in companies]
    result = await session.execute(
        select(Contact).where(
            Contact.company_id.in_(ids), Contact.is_primary.is_(True)
        )
    )
    primary = {c.company_id: c for c in result.scalars().all()}

    from app.models.commercial import Lead, Rubro

    rubro_ids = [c.rubro_id for c in companies if c.rubro_id]
    rubros: dict[uuid.UUID, str] = {}
    if rubro_ids:
        rows = (await session.execute(
            select(Rubro.id, Rubro.name).where(Rubro.id.in_(rubro_ids))
        )).all()
        rubros = dict(rows)
    activity_rows = (await session.execute(
        select(Lead.company_id, func.max(Lead.last_activity_at))
        .where(Lead.company_id.in_(ids))
        .group_by(Lead.company_id)
    )).all()
    last_activity = dict(activity_rows)

    out: list[CompanyOut] = []
    for company in companies:
        item = CompanyOut.model_validate(company)
        contact = primary.get(company.id)
        if contact is not None:
            item.contact = ContactOut.model_validate(contact)
        item.rubro_name = rubros.get(company.rubro_id) if company.rubro_id else None
        item.last_activity_at = last_activity.get(company.id)
        out.append(item)
    return out


async def _list(
    session: AsyncSession,
    *,
    owner_only: uuid.UUID | None,
    q: str | None,
    rubro_id: uuid.UUID | None,
    country: str | None,
    department: str | None,
    city: str | None,
    origin: str | None,
    status: str | None,
    owner_executive_id: uuid.UUID | None,
    contact_status: str | None,
    do_not_contact: bool | None,
    cursor: str | None,
    limit: int,
) -> PageOut:
    stmt = select(Company)
    if owner_only is not None:
        stmt = stmt.where(Company.owner_executive_id == owner_only)
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.join(Contact, Contact.company_id == Company.id, isouter=True).where(
            or_(
                Company.legal_name.ilike(pattern),
                Company.normalized_name.ilike(pattern),
                Contact.email.ilike(pattern),
                Contact.whatsapp_e164.ilike(pattern),
            )
        )
    for column, value in (
        (Company.rubro_id, rubro_id),
        (Company.country, country),
        (Company.department, department),
        (Company.city, city),
        (Company.origin, origin),
        (Company.status, status),
        (Company.owner_executive_id, owner_executive_id),
        (Company.contact_status, contact_status),
        (Company.do_not_contact, do_not_contact),
    ):
        if value is not None:
            stmt = stmt.where(column == value)
    stmt = stmt.distinct()
    page = await paginate(
        session, stmt, cursor=cursor, limit=limit,
        ts_column=Company.created_at, id_column=Company.id,
    )
    items = await _attach_contacts(session, page.items)
    return PageOut(items=items, next_cursor=page.next_cursor)


async def _create(
    session: AsyncSession,
    payload: CompanyIn,
    user: User,
    *,
    origin: str,
    owner_default: uuid.UUID | None,
) -> tuple[Company, list]:
    owner = payload.owner_executive_id
    if isinstance(owner, str):
        if owner == "equitativo":
            from app.modules.assignment.service import pick_executive

            picked = await pick_executive(session)
            owner = picked.id if picked else None
        else:
            try:
                owner = uuid.UUID(owner)
            except ValueError:
                owner = owner_default
    if owner is None:
        owner = owner_default
    company, candidates = await companies_service.create_company(
        session,
        {
            "legal_name": payload.legal_name,
            "rubro_id": payload.rubro_id,
            "country": payload.country,
            "department": payload.department,
            "city": payload.city,
            "tax_id": payload.tax_id,
            "website": payload.website,
            "social": payload.social,
            "contact": payload.contact.model_dump() if payload.contact else {},
        },
        origin=origin,
        created_by=user.id,
        owner_executive_id=owner,
    )
    company.status = payload.status
    return company, candidates


# --- Administrador ---------------------------------------------------------

@admin_router.get("", response_model=PageOut)
async def admin_list(
    q: str | None = Query(default=None),
    rubro_id: uuid.UUID | None = Query(default=None),
    country: str | None = Query(default=None),
    department: str | None = Query(default=None),
    city: str | None = Query(default=None),
    origin: str | None = Query(default=None),
    status: str | None = Query(default=None),
    owner_executive_id: uuid.UUID | None = Query(default=None),
    contact_status: str | None = Query(default=None),
    do_not_contact: bool | None = Query(default=None),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> PageOut:
    return await _list(
        session, owner_only=None, q=q, rubro_id=rubro_id, country=country,
        department=department, city=city, origin=origin, status=status,
        owner_executive_id=owner_executive_id, contact_status=contact_status,
        do_not_contact=do_not_contact, cursor=cursor, limit=limit,
    )


@admin_router.post("", response_model=CompanyOut, status_code=201)
async def admin_create(
    payload: CompanyIn,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> CompanyOut:
    company, _candidates = await _create(
        session, payload, admin, origin="carga_admin", owner_default=None
    )
    items = await _attach_contacts(session, [company])
    return items[0]


@admin_router.patch("/{company_id}", response_model=CompanyOut)
async def admin_update(
    company_id: uuid.UUID,
    payload: CompanyPatch,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> CompanyOut:
    company = await _company_or_404(session, company_id)
    company = await companies_service.update_company(
        session, company, payload.model_dump(exclude_unset=True), by_user=admin.id
    )
    items = await _attach_contacts(session, [company])
    return items[0]


@admin_router.post("/{company_id}/do-not-contact")
async def admin_do_not_contact(
    company_id: uuid.UUID,
    payload: DoNotContactRequest,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> dict:
    company = await _company_or_404(session, company_id)
    result = await companies_service.do_not_contact(
        session, company, reason=payload.reason, by_user=admin.id
    )
    return {"company_id": str(company.id), **result}


@admin_router.post("/bulk-reassign")
async def admin_bulk_reassign(
    payload: BulkReassignRequest,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> dict:
    count = await companies_service.bulk_reassign(
        session, payload.company_ids, payload.to_executive, by_user=admin.id
    )
    return {"reassigned": count}


# --- Ejecutivo (solo su cartera; docs/03 §4.5) -----------------------------

@exec_router.get("", response_model=PageOut)
async def exec_list(
    q: str | None = Query(default=None),
    status: str | None = Query(default=None),
    contact_status: str | None = Query(default=None),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> PageOut:
    return await _list(
        session, owner_only=user.id, q=q, rubro_id=None, country=None,
        department=None, city=None, origin=None, status=status,
        owner_executive_id=None, contact_status=contact_status,
        do_not_contact=None, cursor=cursor, limit=limit,
    )


@exec_router.post("", response_model=CompanyOut, status_code=201)
async def exec_create(
    payload: CompanyIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> CompanyOut:
    # La empresa queda en la cartera del ejecutivo que la carga.
    company, _candidates = await _create(
        session, payload, user, origin="carga_ejecutivo", owner_default=user.id
    )
    items = await _attach_contacts(session, [company])
    return items[0]


@exec_router.patch("/{company_id}", response_model=CompanyOut)
async def exec_update(
    company_id: uuid.UUID,
    payload: CompanyPatch,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> CompanyOut:
    company = await _company_or_404(session, company_id)
    _require_own(user, company)
    data = payload.model_dump(exclude_unset=True)
    # El ejecutivo no reasigna ni cambia el estado administrativo.
    data.pop("owner_executive_id", None)
    data.pop("status", None)
    company = await companies_service.update_company(session, company, data, by_user=user.id)
    items = await _attach_contacts(session, [company])
    return items[0]


@exec_router.post("/{company_id}/do-not-contact")
async def exec_do_not_contact(
    company_id: uuid.UUID,
    payload: DoNotContactRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> dict:
    company = await _company_or_404(session, company_id)
    _require_own(user, company)
    result = await companies_service.do_not_contact(
        session, company, reason=payload.reason, by_user=user.id
    )
    return {"company_id": str(company.id), **result}


@exec_router.get("/{company_id}/contacts", response_model=list[ContactOut])
async def exec_list_contacts(
    company_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> list[ContactOut]:
    company = await _company_or_404(session, company_id)
    _require_own(user, company)
    result = await session.execute(select(Contact).where(Contact.company_id == company_id))
    return [ContactOut.model_validate(c) for c in result.scalars().all()]


@exec_router.post("/{company_id}/contacts", response_model=ContactOut, status_code=201)
async def exec_add_contact(
    company_id: uuid.UUID,
    payload: ContactIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> ContactOut:
    company = await _company_or_404(session, company_id)
    _require_own(user, company)
    from app.modules.companies.service import normalize_phone

    contact = Contact(
        company_id=company.id,
        full_name=payload.full_name.strip(),
        position=payload.position,
        email=(payload.email or "").strip().lower() or None,
        whatsapp_e164=normalize_phone(payload.whatsapp),
        phone=payload.phone or None,
        is_primary=False,
    )
    session.add(contact)
    company.contact_status = "con_contacto"
    await session.flush()
    return ContactOut.model_validate(contact)


class InviteIn(BaseModel):
    company_ids: list[uuid.UUID] = Field(min_length=1, max_length=50)


@exec_router.post("/invite")
async def exec_invite(
    payload: InviteIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> dict[str, int]:
    """«Enviar invitación» a empresas de la cartera (docs/04 §6.4, AF-06)."""
    from app.modules.campaigns.service import invite_companies

    for company_id in payload.company_ids:
        company = await _company_or_404(session, company_id)
        _require_own(user, company)
    result = await invite_companies(
        session, company_ids=list(payload.company_ids), by_user=user
    )
    await session.commit()
    return result
