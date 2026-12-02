"""Router de campañas, cola de envíos, exclusión y cuentas de envío (§3.15)."""

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.deps import require_roles
from app.models.identity import User
from app.modules.campaigns import service as campaigns_service

router = APIRouter(prefix="/v1/admin", tags=["difusion"])


class CampaignIn(BaseModel):
    name: str = Field(min_length=3, max_length=120)
    segment: dict[str, Any] = Field(default_factory=dict)
    template_version_id: uuid.UUID
    sender_account_id: uuid.UUID | None = None
    daily_cap: int = Field(default=50, ge=1, le=500)
    batch_size: int = Field(default=10, ge=8, le=12)
    interval_min: int = Field(default=20, ge=20, le=40)
    interval_max: int = Field(default=40, ge=20, le=40)
    window: dict[str, Any] = Field(default_factory=dict)
    followup_days: int | None = Field(default=None, ge=5, le=7)
    starts_at: datetime | None = None


class CampaignPatch(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=120)
    segment: dict[str, Any] | None = None
    template_version_id: uuid.UUID | None = None
    sender_account_id: uuid.UUID | None = None
    daily_cap: int | None = Field(default=None, ge=1, le=500)
    batch_size: int | None = Field(default=None, ge=8, le=12)
    interval_min: int | None = Field(default=None, ge=20, le=40)
    interval_max: int | None = Field(default=None, ge=20, le=40)
    window: dict[str, Any] | None = None
    followup_days: int | None = Field(default=None, ge=5, le=7)
    starts_at: datetime | None = None


class TestIn(BaseModel):
    to_address: str = Field(min_length=5, max_length=255)


class SuppressionIn(BaseModel):
    kind: str = Field(pattern="^(email|dominio|telefono)$")
    value: str = Field(min_length=3, max_length=255)
    reason: str = Field(default="", max_length=300)


class SenderIn(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    daily_cap: int = Field(default=200, ge=1, le=2000)
    n8n_credential: str = Field(default="", max_length=120)


# --- Campañas ----------------------------------------------------------------


@router.get("/campaigns")
async def list_campaigns(
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> list[dict[str, Any]]:
    return await campaigns_service.list_campaigns(session)


@router.post("/campaigns", status_code=201)
async def create_campaign(
    data: CampaignIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    campaign = await campaigns_service.create_campaign(
        session, data.model_dump(mode="json"), by_user=user.id
    )
    await session.commit()
    return campaigns_service.campaign_out(campaign)


@router.get("/campaigns/{campaign_id}")
async def get_campaign(
    campaign_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    campaign = await campaigns_service.get_or_404(session, campaign_id)
    return campaigns_service.campaign_out(campaign)


@router.patch("/campaigns/{campaign_id}")
async def update_campaign(
    campaign_id: uuid.UUID,
    data: CampaignPatch,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    campaign = await campaigns_service.get_or_404(session, campaign_id)
    campaign = await campaigns_service.update_campaign(
        session, campaign,
        {k: v for k, v in data.model_dump(mode="json").items() if v is not None},
        by_user=user.id,
    )
    await session.commit()
    return campaigns_service.campaign_out(campaign)


@router.post("/campaigns/{campaign_id}/preview")
async def preview_recipients(
    campaign_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    """Previsualiza destinatarios con exclusiones y motivos (§3.15)."""
    campaign = await campaigns_service.get_or_404(session, campaign_id)
    rows = await campaigns_service.eligible_companies(session, campaign)
    return {
        "eligible": [r for r in rows if r["eligible"]],
        "excluded": [r for r in rows if not r["eligible"]],
    }


@router.post("/campaigns/{campaign_id}/test")
async def send_test(
    campaign_id: uuid.UUID,
    data: TestIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    campaign = await campaigns_service.get_or_404(session, campaign_id)
    result = await campaigns_service.send_campaign_test(
        session, campaign, data.to_address, by_user=user.id
    )
    await session.commit()
    return result


@router.post("/campaigns/{campaign_id}/schedule")
async def schedule_campaign(
    campaign_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, int]:
    campaign = await campaigns_service.get_or_404(session, campaign_id)
    result = await campaigns_service.schedule_campaign(session, campaign, by_user=user.id)
    await session.commit()
    return result


@router.post("/campaigns/{campaign_id}/pause")
async def pause_campaign(
    campaign_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    campaign = await campaigns_service.get_or_404(session, campaign_id)
    campaign = await campaigns_service.set_campaign_status(
        session, campaign, "pausada", by_user=user.id
    )
    await session.commit()
    return campaigns_service.campaign_out(campaign)


@router.post("/campaigns/{campaign_id}/resume")
async def resume_campaign(
    campaign_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    campaign = await campaigns_service.get_or_404(session, campaign_id)
    campaign = await campaigns_service.set_campaign_status(
        session, campaign, "en_curso", by_user=user.id
    )
    await session.commit()
    return campaigns_service.campaign_out(campaign)


@router.post("/campaigns/{campaign_id}/cancel")
async def cancel_campaign(
    campaign_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    campaign = await campaigns_service.get_or_404(session, campaign_id)
    campaign = await campaigns_service.set_campaign_status(
        session, campaign, "cancelada", by_user=user.id
    )
    await session.commit()
    return campaigns_service.campaign_out(campaign)


# --- Cola de envíos ----------------------------------------------------------


@router.get("/outbound")
async def list_outbound(
    status: str | None = None,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> list[dict[str, Any]]:
    return await campaigns_service.list_outbound(session, status=status)


@router.post("/outbound/{message_id}/cancel")
async def cancel_outbound(
    message_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    result = await campaigns_service.cancel_outbound(session, message_id, by_user=user.id)
    await session.commit()
    return result


# --- Lista de exclusión (AF-15) ----------------------------------------------


@router.get("/suppression")
async def list_suppression(
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> list[dict[str, Any]]:
    return await campaigns_service.list_suppression(session)


@router.post("/suppression", status_code=201)
async def add_suppression(
    data: SuppressionIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    result = await campaigns_service.add_suppression(
        session, data.model_dump(), by_user=user.id
    )
    await session.commit()
    return result


@router.delete("/suppression/{entry_id}")
async def drop_suppression(
    entry_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    result = await campaigns_service.drop_suppression(session, entry_id, by_user=user.id)
    await session.commit()
    return result


# --- Cuentas de envío --------------------------------------------------------


@router.get("/sender-accounts")
async def list_senders(
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_roles("admin")),
) -> list[dict[str, Any]]:
    return await campaigns_service.list_senders(session)


@router.post("/sender-accounts", status_code=201)
async def create_sender(
    data: SenderIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    result = await campaigns_service.create_sender(session, data.model_dump(), by_user=user.id)
    await session.commit()
    return result


@router.post("/sender-accounts/{account_id}/test")
async def send_sender_test(
    account_id: uuid.UUID,
    data: TestIn,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    result = await campaigns_service.send_sender_test(
        session, account_id, data.to_address, by_user=user.id
    )
    await session.commit()
    return result
