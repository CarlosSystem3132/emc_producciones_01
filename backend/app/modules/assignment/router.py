"""Rutas de asignación equitativa (`/v1/admin/assignment`).

La lógica de reparto vive en `assignment.service` (AF-04); aquí solo se expone
la tabla de carga, el historial y la redistribución.
"""

import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import write_audit
from app.core.db import get_session
from app.core.deps import require_roles
from app.models.commercial import AssignmentHistory, Company, Lead
from app.models.identity import ExecutiveProfile, User
from app.modules.assignment import service as assignment_service
from app.modules.assignment.service import OPEN_STAGES

router = APIRouter(prefix="/v1/admin/assignment", tags=["asignación"])


class LoadRow(BaseModel):
    user_id: uuid.UUID
    full_name: str
    open_leads: int
    new_without_contact: int
    companies_without_channel: int
    accepts_assignments: bool


class HistoryRow(BaseModel):
    id: uuid.UUID
    lead_id: uuid.UUID
    lead_code: str
    from_executive: uuid.UUID | None
    to_executive: uuid.UUID | None
    reason: str
    by_user: uuid.UUID | None


class AssignmentView(BaseModel):
    mode: str
    load: list[LoadRow]
    history: list[HistoryRow]


class RedistributeRequest(BaseModel):
    lead_ids: list[uuid.UUID] | None = None


class RedistributeResponse(BaseModel):
    redistributed: int


@router.get("", response_model=AssignmentView)
async def assignment_view(
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> AssignmentView:
    """Modo vigente, tabla de carga por ejecutivo e historial (docs/03 §3.9)."""
    result = await session.execute(
        select(User, ExecutiveProfile)
        .join(ExecutiveProfile, ExecutiveProfile.user_id == User.id)
        .where(User.role == "ejecutivo")
        .order_by(User.full_name)
    )
    load: list[LoadRow] = []
    for user, profile in result.all():
        open_leads = (await session.execute(
            select(func.count()).select_from(Lead).where(
                Lead.executive_id == user.id, Lead.stage.in_(OPEN_STAGES)
            )
        )).scalar() or 0
        new_without_contact = (await session.execute(
            select(func.count()).select_from(Lead).where(
                Lead.executive_id == user.id,
                Lead.stage == "nuevo",
                Lead.first_contact_at.is_(None),
            )
        )).scalar() or 0
        without_channel = (await session.execute(
            select(func.count()).select_from(Company).where(
                Company.owner_executive_id == user.id,
                Company.contact_status == "sin_contacto",
                Company.status != "descartada",
            )
        )).scalar() or 0
        load.append(LoadRow(
            user_id=user.id,
            full_name=user.full_name,
            open_leads=int(open_leads),
            new_without_contact=int(new_without_contact),
            companies_without_channel=int(without_channel),
            accepts_assignments=profile.accepts_assignments,
        ))

    history_rows = (await session.execute(
        select(AssignmentHistory).order_by(AssignmentHistory.id).limit(200)
    )).scalars().all()
    codes = {
        lead.id: lead.code
        for lead in (await session.execute(
            select(Lead).where(Lead.id.in_([h.lead_id for h in history_rows] or [uuid.uuid4()]))
        )).scalars().all()
    }
    history = [
        HistoryRow(
            id=h.id,
            lead_id=h.lead_id,
            lead_code=codes.get(h.lead_id, ""),
            from_executive=h.from_executive,
            to_executive=h.to_executive,
            reason=h.reason,
            by_user=h.by_user,
        )
        for h in history_rows
    ]
    return AssignmentView(mode="equitativa_por_carga", load=load, history=history)


@router.post("/redistribute", response_model=RedistributeResponse)
async def redistribute(
    payload: RedistributeRequest,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> RedistributeResponse:
    """Reparte equitativamente las oportunidades indicadas (o las marcadas)."""
    count = await assignment_service.redistribute(
        session, by_user=admin.id, lead_ids=payload.lead_ids
    )
    await write_audit(
        session, action="cartera_redistribuida", entity="leads", actor_user_id=admin.id,
        diff={"redistribuidas": count, "seleccion": [str(i) for i in payload.lead_ids or []]},
    )
    await session.flush()
    return RedistributeResponse(redistributed=count)
