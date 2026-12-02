"""Servicio del flujo público (AF-01, AF-03, AF-09).

La solicitud web (AF-01) es una transacción «todo o nada» (docs/02 §2):
empresa → contacto → lead → asignación → bloqueo atómico → `lead_items` →
constancia → cola de envíos → notificaciones. Si un stand no está disponible,
se revierte todo (409) sin dejar datos huérfanos.

La corrección del bloqueo NO depende de n8n: un bloqueo vencido se expone como
Disponible en cada lectura (docs/02 §3).
"""

import hashlib
import time
import urllib.parse
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, not_found, validation_error
from app.core.rate_limit import check_rate
from app.core.turnstile import verify_turnstile
from app.models.commercial import Company, Contact, Lead, LeadItem, Rubro
from app.models.documents import Document
from app.models.identity import Event, ExecutiveProfile, User
from app.models.inventory import Package, Stand, Zone
from app.modules.assignment import service as assignment_service
from app.modules.companies import service as companies_service
from app.modules.documents import service as documents_service
from app.modules.leads import service as leads_service
from app.modules.notifications.service import notify, notify_admins
from app.modules.outbound.service import queue_message
from app.modules.pricing import service as pricing_service
from app.modules.pricing.service import SolicitudItem
from app.modules.settings.service import get_setting
from app.modules.stands import service as stands_service

# Límites de tasa públicos (docs/04 §8). Valores técnicos configurables.
REQUEST_IP_LIMIT = 5
REQUEST_IP_WINDOW = 600          # 5 solicitudes por IP cada 10 minutos
REQUEST_EMAIL_LIMIT = 3
REQUEST_EMAIL_WINDOW = 86400     # 3 solicitudes por correo al día

# Caché en memoria del plano público (docs/02 §1.3: 5 segundos).
STANDS_CACHE_SECONDS = 5
_stands_cache: tuple[float, list[dict[str, Any]]] | None = None


def reset_stands_cache() -> None:
    """Vacía la caché del plano (pruebas y transiciones de stand)."""
    global _stands_cache
    _stands_cache = None


# --- Datos públicos (plano, paquetes, evento) --------------------------------

def _public_status(stand: Stand) -> str:
    """Estado visible: un bloqueo vencido se expone como Disponible (docs/02 §3)."""
    if stand.status == "bloqueado_temporal" and (
        stand.hold_expires_at is None or stand.hold_expires_at <= datetime.now(UTC)
    ):
        return "disponible"
    return stand.status


async def public_stands(session: AsyncSession) -> list[dict[str, Any]]:
    """Stands visibles al público (sin clientes ni notas), con caché de 5 s."""
    global _stands_cache
    now = time.monotonic()
    if _stands_cache is not None and now - _stands_cache[0] < STANDS_CACHE_SECONDS:
        return _stands_cache[1]

    rows = await session.execute(
        select(Stand, Zone.name)
        .join(Zone, Zone.id == Stand.zone_id)
        .where(Stand.enabled.is_(True))
        .order_by(Stand.code)
    )
    payload = [
        {
            # `id` es el que el formulario devuelve en `stands[].stand_id` (AF-01);
            # `code` es la referencia visible para el cliente (docs/03 §1.1).
            "id": str(stand.id),
            "code": stand.code,
            "zona": zone_name,
            "tipo": stand.type,
            "area_m2": float(stand.area_m2),
            "precio": float(pricing_service.stand_price(stand)),
            "moneda": stand.currency,
            "estado": _public_status(stand),
            "sector": (stand.map_ref or {}).get("sector", ""),
            # Coordenadas SVG del plano: una sola fuente de verdad
            # (docs/data/stands-52.json → semillas → API → plano).
            "map": {
                key: (stand.map_ref or {}).get(key)
                for key in ("x", "y", "tx", "ty")
            },
        }
        for stand, zone_name in rows.all()
    ]
    _stands_cache = (now, payload)
    return payload


def stands_etag(payload: list[dict[str, Any]]) -> str:
    """ETag del plano para `If-None-Match` (docs/02 §1.3)."""
    raw = repr(payload).encode()
    return f'W/"{hashlib.sha256(raw).hexdigest()[:16]}"'


async def public_packages(session: AsyncSession) -> list[dict[str, Any]]:
    result = await session.execute(
        select(Package).where(Package.active.is_(True)).order_by(Package.sort_order, Package.name)
    )
    return [
        {
            # `id` es el que el formulario devuelve en `stands[].package_id`.
            "id": str(p.id),
            "name": p.name,
            "price": float(p.price),
            "moneda": p.currency,
            "stands_count": p.stands_count,
            "aplica_a": p.applies_to,
            "beneficios": list(p.benefits or []),
        }
        for p in result.scalars().all()
    ]


async def public_rubros(session: AsyncSession) -> list[dict[str, Any]]:
    """Rubros activos para el formulario público (docs/03 §1.2).

    El público necesita el catálogo para elegir `rubro_id`, pero el CRUD de
    rubros es del administrador; esta lectura es solo de los activos.
    """
    result = await session.execute(
        select(Rubro).where(Rubro.active.is_(True)).order_by(Rubro.priority, Rubro.name)
    )
    return [{"id": str(r.id), "name": r.name} for r in result.scalars().all()]


async def public_event(session: AsyncSession) -> dict[str, Any]:
    event = (await session.execute(select(Event).limit(1))).scalar_one_or_none()
    if event is None:
        raise not_found("El evento no está configurado.")
    goals = dict(event.goals or {})
    return {
        "name": event.name,
        "fecha_inicio": event.event_date.isoformat() if event.event_date else None,
        "fecha_fin": goals.get("fecha_fin"),
        "lugar": event.venue,
    }


# --- Utilidades compartidas ---------------------------------------------------

def wa_link(whatsapp: str, text: str) -> str:
    """Enlace `wa.me` con mensaje prellenado (docs/03 §1.3/§1.4)."""
    digits = "".join(c for c in (whatsapp or "") if c.isdigit() or c == "+").lstrip("+")
    return f"https://wa.me/{digits}?text={urllib.parse.quote(text)}"


async def _executive_info(session: AsyncSession, user: User | None) -> dict[str, str] | None:
    if user is None:
        return None
    profile = await session.get(ExecutiveProfile, user.id)
    return {
        "nombre": user.full_name,
        "cargo": (profile.job_title if profile else "") or "",
        "whatsapp": (profile.whatsapp_e164 if profile else "") or "",
        "correo": user.email,
    }


def _constancia_link(lead_code: str, document_id: uuid.UUID) -> str:
    from app.core.config import get_settings

    token = documents_service.sign_document_token(document_id)
    path = f"/v1/public/requests/{lead_code}/constancia?token={token}"
    base = get_settings().api_url.rstrip("/")
    return f"{base}{path}" if base else path


def _check_request_limits(ip: str, email: str) -> None:
    """Límite de tasa por IP y por correo (docs/04 §8, error 429 del formulario)."""
    check_rate(f"public:req:{ip}", limit=REQUEST_IP_LIMIT, window_seconds=REQUEST_IP_WINDOW)
    check_rate(
        f"public:req:correo:{email.lower()}",
        limit=REQUEST_EMAIL_LIMIT, window_seconds=REQUEST_EMAIL_WINDOW,
    )


def _check_honeypot(data: dict[str, Any]) -> None:
    if (data.get("website") or "").strip():
        # Honeypot lleno: la solicitud se descarta (docs/03 §1.2).
        raise AppError(422, "invalid_request", "Solicitud no válida",
                       "No pudimos procesar la solicitud.")


async def _verify_turnstile(data: dict[str, Any], ip: str) -> None:
    if not await verify_turnstile(data.get("turnstile_token") or None, ip):
        raise AppError(422, "turnstile_invalid", "Verificación fallida",
                       "No pudimos verificar que no eres un robot. Intenta de nuevo.")


# --- Empresa y contacto (AF-01 paso 4–5) --------------------------------------

async def resolve_company(
    session: AsyncSession, data: dict[str, Any], *, origin: str
) -> tuple[Company, Contact | None, uuid.UUID | None]:
    """Busca o crea la empresa con sus reglas de duplicados (docs/04 §4).

    Coincidencia exacta (correo, teléfono/WhatsApp o razón social normalizada)
    → reutiliza la empresa y su propietario. Si no existe, la crea con
    detección de duplicados: las coincidencias dudosas van a
    `duplicate_candidates` y NUNCA se fusionan solas.
    """
    email = str(data["contact_email"]).strip().lower()
    whatsapp = companies_service.normalize_phone(data.get("contact_whatsapp"))
    normalized = companies_service.normalize_name(data["legal_name"])

    company: Company | None = None
    contact: Contact | None = None

    by_email = await session.execute(
        select(Contact).where(func.lower(Contact.email) == email)
    )
    contact = by_email.scalars().first()
    if contact is not None:
        company = await session.get(Company, contact.company_id)
    if contact is None and whatsapp:
        by_phone = await session.execute(
            select(Contact).where(Contact.whatsapp_e164 == whatsapp)
        )
        contact = by_phone.scalars().first()
        if contact is not None:
            company = await session.get(Company, contact.company_id)
    if company is None:
        by_name = await session.execute(
            select(Company).where(Company.normalized_name == normalized)
        )
        company = by_name.scalars().first()

    if company is not None:
        contact = await _sync_contact(session, company, data, contact)
        return company, contact, company.owner_executive_id

    company, _candidates = await companies_service.create_company(
        session,
        {
            "legal_name": data["legal_name"].strip(),
            "rubro_id": data.get("rubro_id"),
            "tax_id": (data.get("tax_id") or "").strip() or None,
            "country": data.get("country") or "Bolivia",
            "department": data.get("department") or "",
            "city": data.get("city") or "",
            "origin": origin,
            "contact": {
                "full_name": data["contact_name"],
                "position": data.get("contact_position") or "",
                "email": email,
                "whatsapp": data.get("contact_whatsapp"),
                "phone": data.get("contact_phone") or None,
            },
        },
        origin=origin,
        detect_duplicates=True,
    )
    result = await session.execute(
        select(Contact).where(Contact.company_id == company.id).order_by(Contact.is_primary.desc())
    )
    contact = result.scalars().first()
    return company, contact, None


async def _sync_contact(
    session: AsyncSession,
    company: Company,
    data: dict[str, Any],
    contact: Contact | None,
) -> Contact | None:
    """Crea o ACTUALIZA el contacto con los datos del formulario (AF-01 paso 5).

    El envío más reciente del cliente manda: los datos de contacto se
    sobrescriben con los del formulario (no solo si estaban vacíos).
    """
    whatsapp = companies_service.normalize_phone(data.get("contact_whatsapp"))
    email = str(data["contact_email"]).strip().lower()
    if contact is not None:
        contact.full_name = data["contact_name"].strip()
        contact.position = data.get("contact_position") or contact.position
        contact.email = email
        contact.whatsapp_e164 = whatsapp or contact.whatsapp_e164
        if data.get("contact_phone"):
            contact.phone = data["contact_phone"]
        await session.flush()
        return contact

    result = await session.execute(
        select(Contact).where(
            Contact.company_id == company.id,
            func.lower(Contact.email) == email,
        )
    )
    contact = result.scalars().first()
    if contact is not None:
        contact.full_name = data["contact_name"].strip()
        contact.position = data.get("contact_position") or contact.position
        contact.whatsapp_e164 = whatsapp or contact.whatsapp_e164
        if data.get("contact_phone"):
            contact.phone = data["contact_phone"]
        await session.flush()
        return contact

    has_primary = (await session.execute(
        select(func.count()).select_from(Contact).where(Contact.company_id == company.id)
    )).scalar() or 0
    contact = Contact(
        company_id=company.id,
        full_name=data["contact_name"].strip(),
        position=data.get("contact_position") or "",
        email=email,
        whatsapp_e164=whatsapp,
        phone=data.get("contact_phone") or None,
        is_primary=has_primary == 0,
    )
    session.add(contact)
    await session.flush()
    return contact


# --- Avisos al ejecutivo (AF-16) -----------------------------------------------

async def notify_new_lead(
    session: AsyncSession, lead: Lead, company: Company, executive: User
) -> None:
    """Panel + correo al ejecutivo por la nueva oportunidad (AF-16)."""
    await notify(
        session,
        user_id=executive.id,
        kind="lead_asignado",
        payload={"lead": lead.code, "empresa": company.legal_name},
        dedup_key=f"lead_asignado:{lead.id}",
    )
    await queue_message(
        session,
        kind="interno",
        company_id=company.id,
        lead_id=lead.id,
        to_address=executive.email,
        subject=f"Nueva oportunidad {lead.code} — {company.legal_name}",
        body=(
            f"Se registró la oportunidad {lead.code} de {company.legal_name} "
            f"(origen {lead.origin}). Revisa tu panel para hacer el seguimiento."
        ),
        idempotency_key=f"aviso:{lead.id}",
    )


# --- AF-01: solicitud web con bloqueo ------------------------------------------

async def _find_prior_request(
    session: AsyncSession, idempotency_key: str
) -> tuple[Lead, Document] | None:
    """Respuesta anterior para la misma `Idempotency-Key` (AF-01 paso 1)."""
    from app.models.communication import OutboundMessage

    row = (await session.execute(
        select(OutboundMessage).where(
            OutboundMessage.idempotency_key == f"solicitud:{idempotency_key}"
        )
    )).scalars().first()
    if row is None or row.lead_id is None or row.document_id is None:
        return None
    lead = await session.get(Lead, row.lead_id)
    document = await session.get(Document, row.document_id)
    if lead is None or document is None:
        return None
    return lead, document


async def rebuild_response(
    session: AsyncSession, lead: Lead, document: Document
) -> dict[str, Any]:
    """Reconstruye la respuesta de la solicitud desde la base (repetición)."""
    executive = await session.get(User, lead.executive_id) if lead.executive_id else None
    executive_info = await _executive_info(session, executive)
    snapshot = dict(document.data_snapshot or {})
    expira_en = document.valid_until or datetime.now(UTC)
    whatsapp_target = (executive_info or {}).get("whatsapp", "")
    link = ""
    if whatsapp_target:
        link = wa_link(
            whatsapp_target,
            f"Hola, soy {snapshot.get('contacto', {}).get('nombre', '')} "
            f"de {snapshot.get('empresa', {}).get('razon_social', '')}. "
            f"Mi solicitud es {lead.code}.",
        )
    return {
        "codigo": lead.code,
        "expira_en": expira_en.isoformat(),
        "minutos": int(snapshot.get("bloqueo", {}).get("minutos", 0)),
        "ejecutivo": executive_info,
        "enlace_constancia": _constancia_link(lead.code, document.id),
        "enlace_whatsapp": link,
        "aviso": snapshot.get("aviso", ""),
    }


async def create_web_request(
    session: AsyncSession,
    data: dict[str, Any],
    *,
    idempotency_key: str,
    ip: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """AF-01 completo. Devuelve (respuesta, info de webhooks tras confirmar)."""
    _check_request_limits(ip, str(data["contact_email"]))
    _check_honeypot(data)
    await _verify_turnstile(data, ip)

    prior = await _find_prior_request(session, idempotency_key)
    if prior is not None:
        lead, document = prior
        return await rebuild_response(session, lead, document), {"webhooks": False}

    company, contact, owner_id = await resolve_company(session, data, origin="web")
    lead = await leads_service.create_lead(
        session,
        company_id=company.id,
        contact_id=contact.id if contact else None,
        executive_id=owner_id,
        origin="web",
        stage="nuevo",
        message=data.get("comments") or "",
    )

    executive: User | None = None
    if owner_id is not None:
        # La empresa ya pertenece a un ejecutivo: el lead va con él y se avisa
        # al administrador (docs/04 §4).
        executive = await session.get(User, owner_id)
        await notify_admins(
            session,
            kind="solicitud_empresa_asignada",
            payload={"lead": lead.code, "empresa": company.legal_name},
            dedup_key=f"solicitud_propietario:{lead.id}",
        )
    else:
        executive = await assignment_service.assign_lead(session, lead)
    if executive is not None:
        await notify_new_lead(session, lead, company, executive)

    # Precio (docs/04 §1.8): valida paquetes y congela el snapshot por línea.
    currency = await get_setting(session, "pricing.currency", "USD")
    picks = [p if isinstance(p, dict) else p.model_dump() for p in data["stands"]]
    items: list[SolicitudItem] = []
    for pick in picks:
        stand = await session.get(Stand, pick["stand_id"])
        if stand is None:
            raise not_found("El stand solicitado no existe.")
        package = None
        if pick.get("package_id"):
            package = await session.get(Package, pick["package_id"])
            if package is None or not package.active:
                raise validation_error({"stands": "El paquete elegido no está activo."})
        items.append(SolicitudItem(stand=stand, package=package))
    calculo = pricing_service.calcular(items, currency)

    hold_minutes = int(await get_setting(session, "hold.minutes", 30))
    blocked = await stands_service.hold_stands(
        session, [pick["stand_id"] for pick in picks], lead.id,
        hold_minutes=hold_minutes,
    )
    reset_stands_cache()

    lineas_por_stand = {linea.stand.id: linea for linea in calculo.lineas}
    snapshot_lines: list[dict[str, Any]] = []
    for stand in blocked:
        linea = lineas_por_stand[stand.id]
        session.add(LeadItem(
            lead_id=lead.id,
            stand_id=stand.id,
            package_id=linea.package_id,
            package_group_id=linea.package_group_id,
            price_snapshot=linea.price_snapshot,
            discount_pct=linea.discount_pct,
            discount_reason=linea.discount_reason,
        ))
        zone = await session.get(Zone, stand.zone_id)
        package_name = None
        if linea.package_id is not None:
            package = await session.get(Package, linea.package_id)
            package_name = package.name if package else None
        snapshot_lines.append({
            "stand": stand,
            "zone_name": zone.name if zone else "",
            "package_name": package_name,
            "total": linea.total,
        })

    await leads_service.add_activity(
        session, lead, type="nota", system=True,
        summary=f"Solicitud web recibida ({len(blocked)} stand(s) bloqueados 30 min).",
    )

    now = datetime.now(UTC)
    valid_until = now + timedelta(minutes=hold_minutes)
    document = await documents_service.create_constancia(
        session,
        lead=lead, company=company, contact=contact, executive=executive,
        lines=snapshot_lines, hold_minutes=hold_minutes,
        valid_until=valid_until, issued_at=now,
    )

    legal_texts = await get_setting(session, "legal.texts", {}) or {}
    snapshot = dict(document.data_snapshot or {})
    snapshot["aviso"] = (
        legal_texts.get("leyenda_constancia")
        or "Esta solicitud está sujeta a validación y no constituye una venta confirmada."
    )
    document.data_snapshot = snapshot

    await _queue_request_emails(
        session, lead=lead, company=company, contact=contact,
        executive=executive, document=document, idempotency_key=idempotency_key,
    )
    if executive is not None:
        await notify(
            session,
            user_id=executive.id,
            kind="stand_bloqueado",
            payload={"lead": lead.code, "stands": [s.code for s in blocked]},
            dedup_key=f"stand_bloqueado:{lead.id}",
        )

    response = await rebuild_response(session, lead, document)
    response["aviso"] = snapshot["aviso"]
    response["minutos"] = hold_minutes
    response["expira_en"] = valid_until.isoformat()
    webhooks = {
        "webhooks": True,
        "hold-created": {
            "lead_id": str(lead.id),
            "stand_ids": [str(s.id) for s in blocked],
            "expires_at": valid_until.isoformat(),
        },
        "outbound-ready": {"count": 2},
    }
    return response, webhooks


async def _queue_request_emails(
    session: AsyncSession,
    *,
    lead: Lead,
    company: Company,
    contact: Contact | None,
    executive: User | None,
    document: Document,
    idempotency_key: str,
) -> None:
    """Correo de confirmación con constancia + aviso al ejecutivo (AF-01 paso 9).

    La clave `solicitud:{Idempotency-Key}` es la marca de la solicitud: permite
    devolver la misma respuesta si el cliente repite el envío (AF-01 paso 1).
    """
    snapshot = dict(document.data_snapshot or {})
    evento = snapshot.get("evento", {})
    bloqueo = snapshot.get("bloqueo", {})
    remitente = snapshot.get("remitente", {})
    contacto = snapshot.get("contacto", {})
    ejecutivo = snapshot.get("ejecutivo", {})

    if contact is not None and contact.email:
        body = (
            f"Estimado/a {contacto.get('nombre', contact.full_name)}: registramos su "
            "solicitud para el/los stand(s) indicados en la constancia adjunta.\n"
            f"El bloqueo es válido por {bloqueo.get('minutos', 0)} minutos. Su ejecutivo "
            f"asignado es {ejecutivo.get('nombre', '')} ({ejecutivo.get('whatsapp', '')}, "
            f"{ejecutivo.get('correo', '')}) y se comunicará con usted.\n"
            "Esta solicitud está sujeta a validación y no constituye una venta confirmada.\n"
            f"{remitente.get('razon_social', '')}"
        )
        await queue_message(
            session,
            kind="constancia",
            company_id=company.id,
            contact_id=contact.id,
            lead_id=lead.id,
            document_id=document.id,
            to_address=contact.email,
            subject=f"Recibimos su solicitud {document.code} — {evento.get('nombre', '')}",
            body=body,
            idempotency_key=f"solicitud:{idempotency_key}",
        )


# --- AF-03 y AF-09: formulario corto (WhatsApp / chat) ------------------------

async def create_short_lead(
    session: AsyncSession,
    data: dict[str, Any],
    *,
    origin: str,
    ip: str,
    conversation: Any | None = None,
) -> dict[str, Any]:
    """Formulario corto (AF-03/AF-09): lead + asignación + enlace `wa.me`."""
    _check_request_limits(ip, str(data["contact_email"]))
    _check_honeypot(data)
    await _verify_turnstile(data, ip)

    company, contact, owner_id = await resolve_company(session, data, origin=origin)
    lead = await leads_service.create_lead(
        session,
        company_id=company.id,
        contact_id=contact.id if contact else None,
        executive_id=owner_id,
        origin=origin,
        stage="nuevo",
        message=data.get("message") or "",
    )
    executive: User | None = None
    if owner_id is not None:
        executive = await session.get(User, owner_id)
        await notify_admins(
            session,
            kind="solicitud_empresa_asignada",
            payload={"lead": lead.code, "empresa": company.legal_name},
            dedup_key=f"solicitud_propietario:{lead.id}",
        )
    else:
        executive = await assignment_service.assign_lead(session, lead)
    if executive is not None:
        await notify_new_lead(session, lead, company, executive)

    if conversation is not None:
        conversation.lead_id = lead.id
        conversation.intent = "interes"
        conversation.status = "derivada"

    executive_info = await _executive_info(session, executive)
    whatsapp_target = (executive_info or {}).get("whatsapp", "")
    link = ""
    if whatsapp_target:
        link = wa_link(
            whatsapp_target,
            f"Hola, soy {data['contact_name']} de {data['legal_name']}. "
            f"Referencia: {lead.code}. {data.get('message') or ''}".strip(),
        )
    return {"codigo": lead.code, "ejecutivo": executive_info, "enlace_whatsapp": link}
