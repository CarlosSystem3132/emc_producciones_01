"""Campañas de difusión por lotes (docs/03 §3.15, AF-06) y lista de exclusión (AF-15).

La API programa (segmento, lotes y ventana) y n8n despacha con
`dispatch_outbound`. Idempotencia: `{campana}:{empresa}:{plantilla}`; ninguna
empresa recibe dos invitaciones de la misma campaña y ninguna excluida recibe
correo (el despacho lo vuelve a comprobar).
"""

import random
import uuid
from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import write_audit
from app.core.errors import conflict, not_found, validation_error
from app.models.commercial import Company, Contact
from app.models.communication import Campaign, OutboundMessage
from app.models.documents import TemplateVersion
from app.models.identity import Event, SenderAccount, User
from app.models.inventory import Package
from app.modules.outbound.service import is_suppressed, queue_message, remove_suppressed

TZ = ZoneInfo("America/La_Paz")
DEFAULT_WINDOW = {"start": "08:30", "end": "18:00", "days": [1, 2, 3, 4, 5, 6]}


async def get_or_404(session: AsyncSession, campaign_id: uuid.UUID) -> Campaign:
    campaign = await session.get(Campaign, campaign_id)
    if campaign is None:
        raise not_found("La campaña no existe.")
    return campaign


def campaign_out(campaign: Campaign) -> dict[str, Any]:
    return {
        "id": campaign.id,
        "name": campaign.name,
        "segment": campaign.segment,
        "template_version_id": campaign.template_version_id,
        "sender_account_id": campaign.sender_account_id,
        "status": campaign.status,
        "daily_cap": campaign.daily_cap,
        "batch_size": campaign.batch_size,
        "interval_min": campaign.interval_min,
        "interval_max": campaign.interval_max,
        "window": campaign.window,
        "followup_days": campaign.followup_days,
        "starts_at": campaign.starts_at,
    }


async def list_campaigns(session: AsyncSession) -> list[dict[str, Any]]:
    campaigns = (await session.execute(
        select(Campaign).order_by(Campaign.created_at.desc())
    )).scalars().all()
    out = []
    for campaign in campaigns:
        row = campaign_out(campaign)
        counts = dict((await session.execute(
            select(OutboundMessage.status, func.count())
            .where(OutboundMessage.campaign_id == campaign.id)
            .group_by(OutboundMessage.status)
        )).all())
        row["counts"] = counts
        out.append(row)
    return out


async def create_campaign(
    session: AsyncSession, data: dict[str, Any], *, by_user: uuid.UUID
) -> Campaign:
    template_version_id = uuid.UUID(str(data["template_version_id"]))
    if await session.get(TemplateVersion, template_version_id) is None:
        raise validation_error({"template_version_id": "La versión de plantilla no existe."})
    sender_id = data.get("sender_account_id")
    if sender_id is not None and await session.get(SenderAccount, uuid.UUID(str(sender_id))) is None:
        raise validation_error({"sender_account_id": "La cuenta de envío no existe."})
    batch_size = int(data.get("batch_size") or 10)
    if not 8 <= batch_size <= 12:
        raise validation_error({"batch_size": "El lote va de 8 a 12 mensajes."})
    interval_min = int(data.get("interval_min") or 20)
    interval_max = int(data.get("interval_max") or 40)
    if not (20 <= interval_min <= interval_max <= 40):
        raise validation_error({"interval_min": "El intervalo va de 20 a 40 minutos."})
    followup = data.get("followup_days")
    if followup is not None and not 5 <= int(followup) <= 7:
        raise validation_error({"followup_days": "El seguimiento N2 espera de 5 a 7 días."})
    campaign = Campaign(
        name=str(data["name"]).strip(),
        segment=dict(data.get("segment") or {}),
        template_version_id=template_version_id,
        sender_account_id=uuid.UUID(str(sender_id)) if sender_id else None,
        status="borrador",
        daily_cap=int(data.get("daily_cap") or 50),
        batch_size=batch_size,
        interval_min=interval_min,
        interval_max=interval_max,
        window=dict(data.get("window") or DEFAULT_WINDOW),
        followup_days=int(followup) if followup is not None else None,
        starts_at=data.get("starts_at"),
    )
    session.add(campaign)
    await write_audit(
        session, action="campana_creada", entity="campaigns", entity_id=campaign.id,
        actor_user_id=by_user, diff={"name": campaign.name},
    )
    await session.flush()
    return campaign


async def update_campaign(
    session: AsyncSession, campaign: Campaign, data: dict[str, Any], *, by_user: uuid.UUID
) -> Campaign:
    if campaign.status not in ("borrador", "programada"):
        raise conflict("campaign_state", "Solo se editan campañas en Borrador o Programada.")
    for field in ("name", "segment", "daily_cap", "batch_size", "interval_min",
                  "interval_max", "window", "followup_days", "starts_at",
                  "sender_account_id", "template_version_id"):
        if field in data and data[field] is not None:
            setattr(campaign, field, data[field])
    await write_audit(
        session, action="campana_actualizada", entity="campaigns", entity_id=campaign.id,
        actor_user_id=by_user, diff={"name": campaign.name},
    )
    await session.flush()
    return campaign


# --- Segmento (AF-06 paso 1) -------------------------------------------------


async def _contact_email_map(session: AsyncSession, company_ids: list[uuid.UUID]) -> dict[uuid.UUID, Contact]:
    result: dict[uuid.UUID, Contact] = {}
    if not company_ids:
        return result
    contacts = (await session.execute(
        select(Contact).where(Contact.company_id.in_(company_ids))
        .order_by(Contact.is_primary.desc())
    )).scalars().all()
    for contact in contacts:
        if contact.company_id not in result and contact.email and contact.email_valid:
            result[contact.company_id] = contact
    return result


async def eligible_companies(
    session: AsyncSession, campaign: Campaign
) -> list[dict[str, Any]]:
    """Empresas elegibles + motivo de exclusión de las no elegibles."""
    segment = dict(campaign.segment or {})
    stmt = select(Company)
    if segment.get("estado"):
        stmt = stmt.where(Company.status == str(segment["estado"]))
    else:
        stmt = stmt.where(Company.status == "prospecto")
    if segment.get("rubros"):
        stmt = stmt.where(Company.rubro_id.in_([uuid.UUID(str(r)) for r in segment["rubros"]]))
    if segment.get("pais"):
        stmt = stmt.where(Company.country == str(segment["pais"]))
    if segment.get("departamento"):
        stmt = stmt.where(Company.department == str(segment["departamento"]))
    if segment.get("ejecutivo_id"):
        stmt = stmt.where(Company.owner_executive_id == uuid.UUID(str(segment["ejecutivo_id"])))
    companies = (await session.execute(stmt.order_by(Company.legal_name))).scalars().all()
    emails = await _contact_email_map(session, [c.id for c in companies])
    already = set((await session.execute(
        select(OutboundMessage.company_id).where(
            OutboundMessage.campaign_id == campaign.id,
            OutboundMessage.kind == "invitacion",
            OutboundMessage.status.notin_(("cancelado", "omitido")),
        )
    )).scalars().all())
    rows: list[dict[str, Any]] = []
    for company in companies:
        contact = emails.get(company.id)
        reason = ""
        if company.do_not_contact:
            reason = "no_contactar"
        elif contact is None:
            reason = "sin_correo_valido"
        elif await is_suppressed(session, email=contact.email):
            reason = "lista_de_exclusion"
        elif company.id in already:
            reason = "invitacion_previa"
        rows.append({
            "company_id": company.id,
            "company": company.legal_name,
            "email": contact.email if contact else None,
            "contact_id": contact.id if contact else None,
            "eligible": not reason,
            "reason": reason,
        })
    return rows


# --- Programación (AF-06 pasos 2–4) ------------------------------------------


def _window_bounds(window: dict[str, Any]) -> tuple[time, time, set[int]]:
    start_raw = str(window.get("start") or "08:30")
    end_raw = str(window.get("end") or "18:00")
    days = {int(str(d)) for d in (window.get("days") or DEFAULT_WINDOW["days"])}
    sh, sm = (int(part) for part in start_raw.split(":"))
    eh, em = (int(part) for part in end_raw.split(":"))
    return time(hour=sh, minute=sm), time(hour=eh, minute=em), days


def _next_slot(cursor: datetime, window: dict[str, Any]) -> datetime:
    start, end, days = _window_bounds(window)
    while True:
        if cursor.weekday() + 1 in days and start <= cursor.timetz().replace(tzinfo=None) < end:
            return cursor
        if cursor.weekday() + 1 in days and cursor.timetz().replace(tzinfo=None) < start:
            cursor = cursor.replace(hour=start.hour, minute=start.minute, second=0, microsecond=0)
            return cursor
        cursor = (cursor + timedelta(days=1)).replace(
            hour=start.hour, minute=start.minute, second=0, microsecond=0
        )


async def schedule_campaign(
    session: AsyncSession, campaign: Campaign, *, by_user: uuid.UUID
) -> dict[str, int]:
    """Crea la cola de invitaciones en lotes dentro de la ventana (AF-06)."""
    if campaign.status not in ("borrador", "programada", "pausada"):
        raise conflict("campaign_state", "La campaña no se puede programar en su estado actual.")
    rows = await eligible_companies(session, campaign)
    targets = [row for row in rows if row["eligible"]]
    if not targets:
        if rows:
            # Segmento válido sin elegibles (p. ej. re-programar): idempotente.
            return {"scheduled": 0, "excluded": len(rows)}
        raise validation_error({"segment": "El segmento no tiene destinatarios."})

    version = await session.get(TemplateVersion, campaign.template_version_id)
    if version is None or version.subject is None:
        raise validation_error({"template": "La plantilla no tiene asunto publicado."})
    body_text = "\n".join(str(b.get("contenido") or "") for b in (version.body or []))

    cursor = _next_slot(
        campaign.starts_at or datetime.now(tz=TZ).replace(tzinfo=None), dict(campaign.window)
    )
    day_count = 0
    current_day: date | None = None
    created = 0
    for index, row in enumerate(targets):
        if current_day != cursor.date():
            current_day = cursor.date()
            day_count = 0
        if day_count >= campaign.daily_cap:
            cursor = _next_slot(
                (cursor + timedelta(days=1)).replace(
                    hour=0, minute=0, second=0, microsecond=0
                ), dict(campaign.window)
            )
            continue
        if index > 0 and index % campaign.batch_size == 0:
            cursor = _next_slot(
                cursor + timedelta(minutes=random.randint(campaign.interval_min, campaign.interval_max)),
                dict(campaign.window),
            )
        message = await queue_message(
            session,
            kind="invitacion",
            company_id=row["company_id"],
            contact_id=row["contact_id"],
            to_address=str(row["email"]),
            subject=str(version.subject or ""),
            body=body_text,
            sender_account_id=campaign.sender_account_id,
            idempotency_key=f"{campaign.id}:{row['company_id']}:{campaign.template_version_id}",
            scheduled_at=cursor,
        )
        if message is not None:
            message.campaign_id = campaign.id
            created += 1
            day_count += 1
    campaign.status = "programada" if created else campaign.status
    await write_audit(
        session, action="campana_programada", entity="campaigns", entity_id=campaign.id,
        actor_user_id=by_user, diff={"created": created},
    )
    await session.flush()
    return {"scheduled": created, "excluded": len(rows) - len(targets)}


async def send_campaign_test(
    session: AsyncSession, campaign: Campaign, to_address: str, *, by_user: uuid.UUID
) -> dict[str, Any]:
    """«Enviar prueba»: mensaje `interno` al correo del administrador (§3.15)."""
    version = await session.get(TemplateVersion, campaign.template_version_id)
    body_text = "\n".join(str(b.get("contenido") or "") for b in (version.body or [])) if version else ""
    message = await queue_message(
        session,
        kind="interno",
        to_address=to_address,
        subject=f"[prueba] {campaign.name}",
        body=body_text,
        sender_account_id=campaign.sender_account_id,
        idempotency_key=f"prueba:{campaign.id}:{uuid.uuid4()}",
    )
    if message is None:
        raise conflict("recipient_excluded", "El correo de prueba está en la lista de exclusión.")
    await write_audit(
        session, action="campana_prueba", entity="campaigns", entity_id=campaign.id,
        actor_user_id=by_user, diff={"to": to_address},
    )
    await session.flush()
    return {"message_id": message.id, "to": to_address}


async def set_campaign_status(
    session: AsyncSession, campaign: Campaign, status: str, *, by_user: uuid.UUID
) -> Campaign:
    allowed = {
        "en_curso": ("programada",),
        "pausada": ("programada", "en_curso"),
        "finalizada": ("programada", "en_curso", "pausada"),
        "cancelada": ("borrador", "programada", "en_curso", "pausada"),
    }
    if status not in allowed or campaign.status not in allowed[status]:
        raise conflict("campaign_state", f"No se puede pasar de {campaign.status} a {status}.")
    campaign.status = status
    if status == "cancelada":
        await session.execute(
            update(OutboundMessage)
            .where(OutboundMessage.campaign_id == campaign.id,
                   OutboundMessage.status == "en_cola")
            .values(status="cancelado")
        )
    await write_audit(
        session, action=f"campana_{status}", entity="campaigns", entity_id=campaign.id,
        actor_user_id=by_user, diff={"status": status},
    )
    await session.flush()
    return campaign


# --- Seguimiento N2 (AF-06, `followups_n2`) ----------------------------------


async def run_followups(session: AsyncSession) -> int:
    """Un único recordatorio por empresa tras `followup_days` sin actividad."""
    now = datetime.now(tz=TZ)
    campaigns = (await session.execute(
        select(Campaign).where(
            Campaign.followup_days.isnot(None),
            Campaign.status.in_(("programada", "en_curso", "finalizada")),
        )
    )).scalars().all()
    scheduled = 0
    from app.modules.settings.service import get_setting

    event = (await session.execute(select(Event).limit(1))).scalar_one_or_none()
    profile = await get_setting(session, "org.profile", {}) or {}
    site_url = profile.get("sitio_url", "")
    for campaign in campaigns:
        sent = (await session.execute(
            select(OutboundMessage).where(
                OutboundMessage.campaign_id == campaign.id,
                OutboundMessage.kind == "invitacion",
                OutboundMessage.status == "enviado",
            )
        )).scalars().all()
        for message in sent:
            if message.company_id is None or message.sent_at is None:
                continue
            if now - message.sent_at < timedelta(days=int(campaign.followup_days or 5)):
                continue
            from app.models.commercial import Contact

            contact = await session.get(Contact, message.contact_id) if message.contact_id else None
            contact_name = contact.full_name if contact else ""
            event_name = event.name if event else ""
            # Texto N2 de `docs/03` §6.5 con los datos disponibles.
            body_n2 = (
                f"Estimado/a {contact_name}: le escribimos nuevamente por la invitación "
                f"a exponer. Si desea ver el plano y los paquetes, están en {site_url}."
            )
            followup = await queue_message(
                session,
                kind="nutricion",
                company_id=message.company_id,
                contact_id=message.contact_id,
                to_address=message.to_address,
                subject=f"Seguimos a su disposición para la {event_name}",
                body=body_n2,
                sender_account_id=campaign.sender_account_id,
                idempotency_key=f"followup:{campaign.id}:{message.company_id}",
            )
            if followup is not None:
                scheduled += 1
    return scheduled


# --- Cola de envíos y exclusión (§3.15) --------------------------------------


async def list_outbound(
    session: AsyncSession, *, status: str | None = None, limit: int = 100
) -> list[dict[str, Any]]:
    stmt = select(OutboundMessage).order_by(OutboundMessage.scheduled_at).limit(limit)
    if status:
        stmt = stmt.where(OutboundMessage.status == status)
    messages = (await session.execute(stmt)).scalars().all()
    return [{
        "id": m.id, "kind": m.kind, "to": m.to_address, "subject": m.subject,
        "status": m.status, "scheduled_at": m.scheduled_at, "sent_at": m.sent_at,
        "campaign_id": m.campaign_id, "attempts": m.attempts, "error": m.error,
    } for m in messages]


async def cancel_outbound(
    session: AsyncSession, message_id: uuid.UUID, *, by_user: uuid.UUID
) -> dict[str, Any]:
    message = await session.get(OutboundMessage, message_id)
    if message is None:
        raise not_found("El mensaje no existe.")
    if message.status != "en_cola":
        raise conflict("message_state", "Solo se cancelan mensajes en cola.")
    message.status = "cancelado"
    await write_audit(
        session, action="envio_cancelado", entity="outbound_messages", entity_id=message.id,
        actor_user_id=by_user, diff={"to": message.to_address},
    )
    await session.flush()
    return {"id": message.id, "status": message.status}


# --- Lista de exclusión (AF-15) ----------------------------------------------


async def list_suppression(session: AsyncSession) -> list[dict[str, Any]]:
    from app.models.commercial import SuppressionList

    rows = (await session.execute(
        select(SuppressionList).order_by(SuppressionList.created_at.desc())
    )).scalars().all()
    return [{"id": r.id, "kind": r.kind, "value": r.value, "reason": r.reason,
             "source": r.source, "created_at": r.created_at} for r in rows]


async def add_suppression(
    session: AsyncSession, data: dict[str, Any], *, by_user: uuid.UUID
) -> dict[str, Any]:
    from app.modules.outbound.service import mark_suppressed

    kind = str(data.get("kind") or "")
    if kind not in ("email", "dominio", "telefono"):
        raise validation_error({"kind": "Debe ser email, dominio o telefono."})
    added = await mark_suppressed(
        session, kind=kind, value=str(data["value"]),
        reason=str(data.get("reason") or ""), source="manual", created_by=by_user,
    )
    if not added:
        raise conflict("already_suppressed", "La entrada ya está en la lista de exclusión.")
    await write_audit(
        session, action="exclusion_agregada", entity="suppression_list",
        actor_user_id=by_user, diff={"kind": kind, "value": data["value"]},
    )
    await session.flush()
    return {"kind": kind, "value": data["value"]}


async def drop_suppression(
    session: AsyncSession, entry_id: uuid.UUID, *, by_user: uuid.UUID
) -> dict[str, Any]:
    removed = await remove_suppressed(session, entry_id)
    if not removed:
        raise not_found("La entrada no existe.")
    await write_audit(
        session, action="exclusion_retirada", entity="suppression_list",
        entity_id=entry_id, actor_user_id=by_user, diff={},
    )
    await session.flush()
    return {"id": entry_id, "removed": True}


# --- Cuentas de envío (§3.15) ------------------------------------------------


async def list_senders(session: AsyncSession) -> list[dict[str, Any]]:
    accounts = (await session.execute(
        select(SenderAccount).order_by(SenderAccount.email)
    )).scalars().all()
    return [{"id": a.id, "email": a.email, "status": a.status, "daily_cap": a.daily_cap,
             "n8n_credential": a.n8n_credential} for a in accounts]


async def create_sender(
    session: AsyncSession, data: dict[str, Any], *, by_user: uuid.UUID
) -> dict[str, Any]:
    account = SenderAccount(
        email=str(data["email"]).strip().lower(),
        status="activa",
        daily_cap=int(data.get("daily_cap") or 200),
        n8n_credential=str(data.get("n8n_credential") or ""),
    )
    session.add(account)
    await write_audit(
        session, action="cuenta_envio_creada", entity="sender_accounts",
        actor_user_id=by_user, diff={"email": account.email},
    )
    await session.flush()
    return {"id": account.id, "email": account.email, "status": account.status}


async def send_sender_test(
    session: AsyncSession, account_id: uuid.UUID, to_address: str, *, by_user: uuid.UUID
) -> dict[str, Any]:
    account = await session.get(SenderAccount, account_id)
    if account is None:
        raise not_found("La cuenta de envío no existe.")
    message = await queue_message(
        session,
        kind="interno",
        to_address=to_address,
        subject="[prueba] Cuenta de envío EMC",
        body=f"Mensaje de prueba de la cuenta {account.email}.",
        sender_account_id=account.id,
        idempotency_key=f"prueba_cuenta:{account.id}:{uuid.uuid4()}",
    )
    if message is None:
        raise conflict("recipient_excluded", "El correo está en la lista de exclusión.")
    await write_audit(
        session, action="cuenta_envio_prueba", entity="sender_accounts",
        entity_id=account.id, actor_user_id=by_user, diff={"to": to_address},
    )
    await session.flush()
    return {"message_id": message.id, "to": to_address}


async def packages_for_segment(session: AsyncSession) -> list[dict[str, Any]]:
    """Paquetes activos (referencia para el formulario de campaña)."""
    packages = (await session.execute(
        select(Package).where(Package.active.is_(True)).order_by(Package.sort_order)
    )).scalars().all()
    return [{"id": p.id, "name": p.name, "price": str(p.price)} for p in packages]


async def invite_companies(
    session: AsyncSession,
    *,
    company_ids: list[uuid.UUID],
    by_user: User,
) -> dict[str, int]:
    """«Enviar invitación» desde la cartera (AF-06): cola de Difusión.

    Usa la plantilla de invitación activa y predeterminada; cada empresa recibe
    una sola invitación por versión (`invite:{empresa}:{version}`).
    """
    from app.models.documents import Template

    template = (await session.execute(
        select(Template).where(
            Template.kind == "invitacion",
            Template.status == "activa",
        ).order_by(Template.is_default.desc())
    )).scalars().first()
    if template is None or template.current_version_id is None:
        raise validation_error({"template": "No hay plantilla de invitación activa."})
    version = await session.get(TemplateVersion, template.current_version_id)
    if version is None:
        raise validation_error({"template": "La plantilla de invitación no tiene versión."})
    body_text = "\n".join(str(b.get("contenido") or "") for b in (version.body or []))
    emails = await _contact_email_map(session, company_ids)
    created = 0
    for company_id in company_ids:
        contact = emails.get(company_id)
        if contact is None:
            continue
        message = await queue_message(
            session,
            kind="invitacion",
            company_id=company_id,
            contact_id=contact.id,
            to_address=str(contact.email),
            subject=str(version.subject or ""),
            body=body_text,
            idempotency_key=f"invite:{company_id}:{version.id}",
        )
        if message is not None:
            created += 1
    await write_audit(
        session, action="invitaciones_encoladas", entity="companies",
        actor_user_id=by_user.id, diff={"created": created},
    )
    await session.flush()
    return {"scheduled": created}
