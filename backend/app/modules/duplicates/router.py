"""Rutas de duplicados (`/v1/admin/duplicates`). Solo el administrador decide:
vincular, mantener distintos, fusionar o dejar en revisión (docs/04 §4)."""

import uuid

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.deps import require_roles
from app.core.errors import not_found
from app.core.pagination import paginate
from app.models.commercial import Company, DuplicateCandidate
from app.models.identity import User
from app.modules.duplicates import service as duplicates_service

router = APIRouter(prefix="/v1/admin/duplicates", tags=["duplicados"])


class DuplicateOut(BaseModel):
    id: uuid.UUID
    company_a: uuid.UUID
    company_b: uuid.UUID
    company_a_name: str = ""
    company_b_name: str = ""
    score: str
    signals: dict
    status: str

    model_config = {"from_attributes": True}


class ResolveRequest(BaseModel):
    action: str = Field(pattern="^(vincular|distinto|fusionar|revision)$")
    link_to_loader: uuid.UUID | None = None


class PageOut(BaseModel):
    items: list[DuplicateOut]
    next_cursor: str | None = None


@router.get("", response_model=PageOut)
async def list_duplicates(
    status: str | None = Query(default="pendiente"),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> PageOut:
    stmt = select(DuplicateCandidate)
    if status:
        stmt = stmt.where(DuplicateCandidate.status == status)
    page = await paginate(
        session, stmt, cursor=cursor, limit=limit,
        ts_column=DuplicateCandidate.created_at, id_column=DuplicateCandidate.id,
    )
    names: dict[uuid.UUID, str] = {}
    if page.items:
        ids = {c.company_a for c in page.items} | {c.company_b for c in page.items}
        companies = (await session.execute(select(Company).where(Company.id.in_(ids)))).scalars()
        names = {c.id: c.legal_name for c in companies}
    items = [
        DuplicateOut(
            id=c.id,
            company_a=c.company_a,
            company_b=c.company_b,
            company_a_name=names.get(c.company_a, ""),
            company_b_name=names.get(c.company_b, ""),
            score=str(c.score),
            signals=dict(c.signals or {}),
            status=c.status,
        )
        for c in page.items
    ]
    return PageOut(items=items, next_cursor=page.next_cursor)


@router.post("/{candidate_id}/resolve")
async def resolve_duplicate(
    candidate_id: uuid.UUID,
    payload: ResolveRequest,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(require_roles("admin")),
) -> dict:
    candidate = await session.get(DuplicateCandidate, candidate_id)
    if candidate is None:
        raise not_found("El candidato no existe.")
    status = await duplicates_service.resolve(
        session, candidate, payload.action,
        by_user=admin.id, link_to_loader=payload.link_to_loader,
    )
    return {"id": str(candidate_id), "status": status}
