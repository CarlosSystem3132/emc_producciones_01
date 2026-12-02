"""Rutas de oportunidades (`/v1/admin/leads`, `/v1/exec/leads`).

Las acciones de la ficha se definen UNA sola vez (`actions_router`) y se montan
en ambos prefijos: el administrador opera toda la cartera; el ejecutivo solo la
suya (la propiedad se valida en `leads.service`, capa única).
"""

import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import write_audit
from app.core.db import get_session
from app.core.deps import require_roles
from app.core.errors import forbidden, not_found, validation_error
from app.core.pagination import paginate
from app.models.commercial import Company, Contact, Lead, LeadItem
from app.models.identity import User
from app.modules.leads import service as leads_service
from app.modules.leads.schemas import (
    ActivityIn,
    ActivityOut,
    DiscardRequest,
    DiscountRequest,
    LeadItemOut,
    LeadOut,
    LeadPatch,
    PageOut,
    ReassignRequest,
    StageRequest,
    TimelineEntryOut,
)
from app.modules.stands.service import Actor

admin_router = APIRouter(prefix="/v1/admin/leads", tags=["oportunidades"])
exec_router = APIRouter(prefix="/v1/exec/leads", tags=["oportunidades"])
actions_router = APIRouter()

OPEN_FILTER = ("nuevo", "contactado", "interesado", "propuesta_enviada", "negociacion", "reservado")


async def _lead_or_404(session: AsyncSession, lead_id: uuid.UUID) -> Lead:
    lead = await session.get(Lead, lead_id)
    if lead is None:
        raise not_found("La oportunidad no existe.")
    return lead


def _require_owns(user: User, lead: Lead) -> None:
    if user.role != "admin" and lead.executive_id != user.id:
        raise forbidden("Esta oportunidad pertenece a otro ejecutivo.")


def _lead_out(lead: Lead, company_name: str | None = None,
              items: list[LeadItem] | None = None,
              contact: Contact | None = None) -> LeadOut:
    out = LeadOut.model_validate(lead)
    out.company_name = company_name
    if contact is not None:
        out.contact_name = contact.full_name or ""
        out.contact_email = contact.email or ""
        out.contact_whatsapp = contact.whatsapp_e164 or ""
        out.contact_phone = contact.phone or ""
    out.items = [LeadItemOut.model_validate(i) for i in (items or [])]
    return out


async def _lead_detail(session: AsyncSession, lead: Lead) -> LeadOut:
    company = await session.get(Company, lead.company_id)
    contact = await session.get(Contact, lead.contact_id) if lead.contact_id else None
    result = await session.execute(select(LeadItem).where(LeadItem.lead_id == lead.id))
    return _lead_out(
        lead, company.legal_name if company else None, list(result.scalars().all()), contact
    )


async def _list(
    session: AsyncSession,
    *,
    owner_only: uuid.UUID | None,
    executive_id: uuid.UUID | None,
    stage: str | None,
    origin: str | None,
    open_only: bool,
    without_activity_days: int | None,
    cursor: str | None,
    limit: int,
) -> PageOut:
    stmt = select(Lead)
    if owner_only is not None:
        stmt = stmt.where(Lead.executive_id == owner_only)
    if executive_id is not None:
        stmt = stmt.where(Lead.executive_id == executive_id)
    if stage:
        stmt = stmt.where(Lead.stage == stage)
    if origin:
        stmt = stmt.where(Lead.origin == origin)
    if open_only:
        stmt = stmt.where(Lead.stage.in_(OPEN_FILTER))
    if without_activity_days is not None:
        threshold = datetime.now(UTC) - timedelta(days=without_activity_days)
        stmt = stmt.where(Lead.last_activity_at < threshold)
    page = await paginate(
        session, stmt, cursor=cursor, limit=limit,
        ts_column=Lead.created_at, id_column=Lead.id,
    )
    names: dict[uuid.UUID, str] = {}
    contacts: dict[uuid.UUID, Contact] = {}
    if page.items:
        companies = (await session.execute(
            select(Company).where(Company.id.in_([lead.company_id for lead in page.items]))
        )).scalars().all()
        names = {c.id: c.legal_name for c in companies}
        contact_ids = [lead.contact_id for lead in page.items if lead.contact_id]
        if contact_ids:
            rows = (await session.execute(
                select(Contact).where(Contact.id.in_(contact_ids))
            )).scalars().all()
            contacts = {c.id: c for c in rows}
    items = [
        _lead_out(
            lead,
            names.get(lead.company_id),
            contact=contacts.get(lead.contact_id) if lead.contact_id else None,
        )
        for lead in page.items
    ]
    return PageOut(items=items, next_cursor=page.next_cursor)


# --- Listados y detalle ----------------------------------------------------

@admin_router.get("", response_model=PageOut)
async def admin_list(
    executive_id: uuid.UUID | None = Query(default=None),
    stage: str | None = Query(default=None),
    origin: str | None = Query(default=None),
    open_only: bool = Query(default=True),
    without_activity_days: int | None = Query(default=None, ge=1),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> PageOut:
    return await _list(
        session, owner_only=None, executive_id=executive_id, stage=stage, origin=origin,
        open_only=open_only, without_activity_days=without_activity_days,
        cursor=cursor, limit=limit,
    )


@exec_router.get("", response_model=PageOut)
async def exec_list(
    stage: str | None = Query(default=None),
    open_only: bool = Query(default=True),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> PageOut:
    return await _list(
        session, owner_only=user.id, executive_id=None, stage=stage, origin=None,
        open_only=open_only, without_activity_days=None, cursor=cursor, limit=limit,
    )


# --- Reasignación (solo administrador) ------------------------------------

@admin_router.post("/{lead_id}/reassign", response_model=LeadOut)
async def reassign_lead(
    lead_id: uuid.UUID,
    payload: ReassignRequest,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> LeadOut:
    from app.modules.assignment.service import reassign

    lead = await _lead_or_404(session, lead_id)
    await reassign(
        session, lead, payload.executive_id, by_user=admin.id, reason="manual"
    )
    await write_audit(
        session, action="lead_reasignado", entity="leads", entity_id=lead.id,
        actor_user_id=admin.id,
        diff={"a": str(payload.executive_id), "reason": payload.reason},
    )
    await session.flush()
    return await _lead_detail(session, lead)


# --- Acciones de la ficha (admin y ejecutivo) ------------------------------

@actions_router.get("/{lead_id}", response_model=LeadOut)
async def get_lead(
    lead_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> LeadOut:
    lead = await _lead_or_404(session, lead_id)
    _require_owns(user, lead)
    return await _lead_detail(session, lead)


@actions_router.get("/{lead_id}/timeline", response_model=list[TimelineEntryOut])
async def get_lead_timeline(
    lead_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> list[TimelineEntryOut]:
    """Línea de tiempo de la ficha (docs/03 §4.4).

    Actividades, etapas, documentos, envíos y avisos del sistema, de la más
    reciente a la más antigua. Solo lectura: se carga por separado del detalle
    para no penalizar el listado.
    """
    lead = await _lead_or_404(session, lead_id)
    _require_owns(user, lead)
    rows = await leads_service.lead_timeline(session, lead)
    return [TimelineEntryOut.model_validate(row) for row in rows]


@actions_router.patch("/{lead_id}", response_model=LeadOut)
async def patch_lead(
    lead_id: uuid.UUID,
    payload: LeadPatch,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> LeadOut:
    lead = await _lead_or_404(session, lead_id)
    _require_owns(user, lead)
    data = payload.model_dump(exclude_unset=True)
    if "interest_level" in data and data["interest_level"] not in (None, "bajo", "medio", "alto"):
        raise validation_error({"interest_level": "Nivel de interés no válido."})
    for field, value in data.items():
        setattr(lead, field, value)
    await session.flush()
    return await _lead_detail(session, lead)


@actions_router.post("/{lead_id}/activities", response_model=ActivityOut, status_code=201)
async def add_activity(
    lead_id: uuid.UUID,
    payload: ActivityIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> ActivityOut:
    lead = await _lead_or_404(session, lead_id)
    _require_owns(user, lead)
    activity = await leads_service.add_activity(
        session, lead,
        type=payload.type,
        summary=payload.summary,
        user_id=user.id,
        next_action_at=payload.next_action_at,
    )
    return ActivityOut.model_validate(activity)


@actions_router.post("/{lead_id}/first-contact", response_model=LeadOut)
async def first_contact(
    lead_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> LeadOut:
    """«Contacté por WhatsApp»: primer contacto en un clic (docs/03 §4.2)."""
    lead = await _lead_or_404(session, lead_id)
    _require_owns(user, lead)
    now = datetime.now(UTC)
    if lead.first_contact_at is None:
        lead.first_contact_at = now
    if lead.stage == "nuevo":
        await leads_service.set_stage(session, lead, "contactado", actor_user_id=user.id)
    await leads_service.add_activity(
        session, lead, type="whatsapp",
        summary="Primer contacto por WhatsApp.", user_id=user.id,
    )
    await session.flush()
    return await _lead_detail(session, lead)


@actions_router.post("/{lead_id}/stage", response_model=LeadOut)
async def change_stage(
    lead_id: uuid.UUID,
    payload: StageRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> LeadOut:
    lead = await _lead_or_404(session, lead_id)
    _require_owns(user, lead)
    await leads_service.set_stage(
        session, lead, payload.stage, actor_user_id=user.id, reason=payload.reason
    )
    return await _lead_detail(session, lead)


@actions_router.post("/{lead_id}/discard", response_model=LeadOut)
async def discard_lead(
    lead_id: uuid.UUID,
    payload: DiscardRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> LeadOut:
    """Descarta la oportunidad y libera sus stands (bloqueados o reservados)."""
    lead = await _lead_or_404(session, lead_id)
    _require_owns(user, lead)
    await leads_service.discard_lead(
        session, lead, actor=Actor.from_user(user), reason=payload.reason
    )
    return await _lead_detail(session, lead)


@actions_router.patch("/{lead_id}/items/{item_id}", response_model=LeadItemOut)
async def set_discount(
    lead_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: DiscountRequest,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("ejecutivo")),
) -> LeadItemOut:
    """Ajusta el descuento de una línea (docs/03 §4.4 «Ajustar descuento»).

    El ejecutivo aplica hasta su tope (`discount.exec_max_pct`); sobre el tope
    solo el administrador. El descuento exige motivo.
    """
    from decimal import Decimal

    from app.modules.settings.service import get_setting

    lead = await _lead_or_404(session, lead_id)
    _require_owns(user, lead)
    item = (await session.execute(
        select(LeadItem).where(LeadItem.id == item_id, LeadItem.lead_id == lead_id)
    )).scalar_one_or_none()
    if item is None:
        raise not_found("La línea no existe.")
    if payload.discount_pct > 0 and not payload.discount_reason.strip():
        raise validation_error({"discount_reason": "El descuento exige motivo."})
    if user.role == "ejecutivo":
        cap = Decimal(str(await get_setting(session, "discount.exec_max_pct", 0)))
        if payload.discount_pct > cap:
            raise forbidden(
                f"El descuento supera tu tope ({cap}%). Solicítalo al administrador."
            )
    previous = item.discount_pct
    item.discount_pct = payload.discount_pct
    item.discount_reason = payload.discount_reason
    await write_audit(
        session, action="descuento_ajustado", entity="lead_items", entity_id=item.id,
        actor_user_id=user.id,
        diff={"lead": lead.code, "from": str(previous), "to": str(payload.discount_pct),
              "reason": payload.discount_reason},
    )
    await session.flush()
    return LeadItemOut.model_validate(item)


# Las mismas acciones cuelgan de ambos prefijos (sin duplicar código).
admin_router.include_router(actions_router)
exec_router.include_router(actions_router)
