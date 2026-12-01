"""Documentos (docs/04 §1.4, AF-07): la constancia automática de la Fase 2.

La constancia se crea **Aprobada** con su `data_snapshot` (AF-01 paso 9); el PDF
se genera bajo demanda desde el snapshot + la versión de plantilla y el layout
EXPOINCO (`documents/render.py`). El enlace de descarga va firmado con
vencimiento (`signing_secret`).
"""

import hashlib
import hmac
import time
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import not_found
from app.models.commercial import Company, Contact, Lead
from app.models.documents import Document, Template, TemplateVersion
from app.models.identity import Event, User
from app.modules.settings.service import get_setting

CODE_PREFIX = "CON"
URL_TTL_SECONDS = 24 * 3600


async def next_code(session: AsyncSession) -> str:
    """Código correlativo del documento (CON-00001)."""
    value = (await session.execute(text("SELECT nextval('document_code_seq')"))).scalar()
    return f"{CODE_PREFIX}-{int(value or 0):05d}"


async def get_constancia_version(session: AsyncSession) -> TemplateVersion:
    """Versión vigente de la plantilla de constancia (sembrada, docs/03 §6.2)."""
    template = (await session.execute(
        select(Template).where(
            Template.kind == "constancia", Template.status == "activa"
        )
    )).scalars().first()
    if template is None or template.current_version_id is None:
        raise not_found("La plantilla de constancia no está configurada.")
    version = await session.get(TemplateVersion, template.current_version_id)
    if version is None:
        raise not_found("La versión de la plantilla de constancia no existe.")
    return version


def _fmt_money(amount: Decimal | float | int | None, currency: str) -> str:
    return f"{currency} {Decimal(str(amount or 0)).quantize(Decimal('0.01'))}"


async def build_snapshot(
    session: AsyncSession,
    *,
    lead: Lead,
    company: Company,
    contact: Contact | None,
    executive: User | None,
    lines: list[dict[str, Any]],
    hold_minutes: int,
    valid_until: datetime,
    issued_at: datetime,
    code: str,
) -> dict[str, Any]:
    """Snapshot formateado del documento (variables de `docs/07` §5)."""
    from app.modules.documents.render import fecha_larga

    profile = await get_setting(session, "org.profile", {}) or {}
    currency = await get_setting(session, "pricing.currency", "USD")
    event = (await session.execute(select(Event).limit(1))).scalar_one_or_none()
    event_start = event.event_date if event else None
    event_end_raw = (event.goals or {}).get("fecha_fin") if event else None
    event_end = datetime.strptime(event_end_raw, "%Y-%m-%d").date() if event_end_raw else None
    site_url = profile.get("sitio_url", "")

    executive_profile = None
    if executive is not None:
        from app.models.identity import ExecutiveProfile

        executive_profile = await session.get(ExecutiveProfile, executive.id)

    return {
        "documento": {
            "codigo": code,
            "fecha_emision": issued_at.strftime("%d/%m/%Y %H:%M"),
            "fecha_emision_larga": fecha_larga(issued_at.date()),
            "validez_hasta": valid_until.strftime("%d/%m/%Y %H:%M"),
        },
        "empresa": {
            "razon_social": company.legal_name,
            "nit": company.tax_id or "",
            "rubro": "",
            "ciudad": company.city,
            "pais": company.country,
        },
        "contacto": {
            "nombre": contact.full_name if contact else "",
            "cargo": contact.position if contact else "",
            "correo": contact.email if contact and contact.email else "",
            "whatsapp": (contact.whatsapp_e164 or contact.phone) if contact else "",
        },
        "stands": [
            {
                "codigo": line["stand"].code,
                "zona": line["zone_name"],
                "tipo": line["stand"].type,
                "area_m2": str(line["stand"].area_m2),
                "paquete": line.get("package_name") or "Sin paquete",
                "valor_referencial": _fmt_money(line.get("total"), currency),
            }
            for line in lines
        ],
        "bloqueo": {
            "minutos": hold_minutes,
            "validez_hasta": valid_until.strftime("%d/%m/%Y %H:%M"),
        },
        "ejecutivo": {
            "nombre": executive.full_name if executive else "",
            "cargo": (executive_profile.job_title if executive_profile else "") or "",
            "whatsapp": executive_profile.whatsapp_e164 if executive_profile else "",
            "correo": executive.email if executive else "",
        },
        "evento": {
            "nombre": event.name if event else "",
            "fecha_larga": (
                fecha_larga(event_start, event_end) if event_start else ""
            ),
            "anio": str(event_start.year) if event_start else "",
            "lugar": event.venue if event else "",
        },
        "remitente": {
            "razon_social": profile.get("razon_social", ""),
            "area": profile.get("area", ""),
            "ciudad": profile.get("ciudad", ""),
            "correo": profile.get("correo_envio", ""),
            "whatsapp": profile.get("whatsapp", ""),
            "whatsapp_url": f"https://wa.me/{str(profile.get('whatsapp', '')).lstrip('+')}",
            "telefono_fijo": profile.get("telefono", ""),
            "telefono_fijo_tel": "".join(
                c for c in str(profile.get("telefono", "")) if c.isdigit() or c == "+"
            ),
            "direccion": profile.get("direccion", ""),
            "mapa_url": profile.get("mapa_url", ""),
        },
        "sitio": {"url": site_url},
        "moneda": currency,
        "total_referencial": _fmt_money(
            sum((line.get("total") or Decimal("0")) for line in lines), currency
        ),
    }


async def create_constancia(
    session: AsyncSession,
    *,
    lead: Lead,
    company: Company,
    contact: Contact | None,
    executive: User | None,
    lines: list[dict[str, Any]],
    hold_minutes: int,
    valid_until: datetime,
    issued_at: datetime,
) -> Document:
    """Crea la constancia Aprobada con su snapshot (AF-01 paso 9, AF-07 paso 6)."""
    version = await get_constancia_version(session)
    code = await next_code(session)
    snapshot = await build_snapshot(
        session, lead=lead, company=company, contact=contact, executive=executive,
        lines=lines, hold_minutes=hold_minutes, valid_until=valid_until,
        issued_at=issued_at, code=code,
    )
    document = Document(
        kind="constancia",
        lead_id=lead.id,
        company_id=company.id,
        template_version_id=version.id,
        data_snapshot=snapshot,
        status="aprobado",
        created_by_kind="sistema",
        approved_at=issued_at,
        code=code,
        valid_until=valid_until,
    )
    session.add(document)
    await session.flush()
    return document


def _render_blocks(body: list[dict[str, Any]], snapshot: dict[str, Any]) -> str:
    """Renderiza los bloques editables con las variables de la lista blanca."""
    from jinja2.sandbox import SandboxedEnvironment

    env = SandboxedEnvironment(autoescape=True)
    parts: list[str] = []
    for block in body:
        content = str(block.get("contenido") or "")
        parts.append(f"<p>{env.from_string(content).render(**snapshot)}</p>")
    return "\n".join(parts)


def build_constancia_html(document: Document, version: TemplateVersion) -> str:
    """Cuerpo de la constancia según `docs/03` §6.2 (secciones 1–4 + aviso)."""
    snapshot = dict(document.data_snapshot or {})
    rows = "".join(
        "<tr>"
        f"<td>{s['codigo']}</td><td>{s['zona']}</td><td>{s['tipo']}</td>"
        f"<td>{s['area_m2']}</td><td>{s['paquete']}</td><td>{s['valor_referencial']}</td>"
        "</tr>"
        for s in snapshot.get("stands", [])
    )
    blocks_html = _render_blocks(list(version.body or []), snapshot)
    return (
        "<p><b>CONSTANCIA DE SOLICITUD DE RESERVA</b></p>"
        f"<p><b>1. Datos de la empresa</b><br>"
        f"Razón social: {snapshot['empresa']['razon_social']} · NIT: {snapshot['empresa']['nit']}<br>"
        f"Contacto: {snapshot['contacto']['nombre']} ({snapshot['contacto']['cargo']})<br>"
        f"Correo: {snapshot['contacto']['correo']} · WhatsApp: {snapshot['contacto']['whatsapp']}</p>"
        "<p><b>2. Stand(s) solicitado(s)</b></p>"
        "<table><thead><tr><th>Código</th><th>Zona</th><th>Tipo</th>"
        "<th>Área m²</th><th>Paquete</th><th>Valor referencial</th></tr></thead>"
        f"<tbody>{rows}</tbody></table>"
        f"<p><b>3. Plazo de validez del bloqueo</b><br>"
        f"{snapshot['bloqueo']['minutos']} minutos, hasta {snapshot['bloqueo']['validez_hasta']}.</p>"
        f"<p><b>4. Ejecutivo asignado</b><br>"
        f"{snapshot['ejecutivo']['nombre']} · {snapshot['ejecutivo']['cargo']} · "
        f"{snapshot['ejecutivo']['whatsapp']} · {snapshot['ejecutivo']['correo']}</p>"
        f"{blocks_html}"
    )


async def render_constancia_pdf(session: AsyncSession, document: Document) -> bytes:
    """Genera el PDF de la constancia (una hoja, layout EXPOINCO)."""
    from app.models.documents import Layout
    from app.modules.documents.render import qr_svg, render_document

    version = await session.get(TemplateVersion, document.template_version_id)
    if version is None:
        raise not_found("La plantilla del documento no existe.")
    layout = (await session.execute(
        select(Layout).where(Layout.name == "expoinco")
    )).scalar_one_or_none()
    theme = dict(layout.theme) if layout else {}

    snapshot = dict(document.data_snapshot or {})
    remitente = snapshot.get("remitente", {})
    sitio_url = snapshot.get("sitio", {}).get("url", "")
    executive = snapshot.get("ejecutivo", {})
    # El tema solo aporta sus claves definidas: los valores por defecto del
    # layout (nombre de marca, subtítulo, firma) se aplican cuando faltan.
    marca = {
        key: theme[theme_key]
        for key, theme_key in (
            ("nombre", "marca_nombre"),
            ("subtitulo", "marca_subtitulo"),
            ("firma_pie", "marca_firma_pie"),
        )
        if theme.get(theme_key)
    }
    context = {
        "titulo": f"EXPOINCO · {document.code}",
        "marca": marca,
        "moneda": snapshot.get("moneda", "USD"),
        "evento": snapshot.get("evento", {"fecha_larga": "", "anio": "", "lugar": ""}),
        "remitente": remitente,
        "sitio": {"url": sitio_url},
        "empresa": snapshot.get("empresa", {"razon_social": ""}),
        "contacto": snapshot.get("contacto", {"nombre": "", "cargo": ""}),
        "ejecutivo": {"nombre": executive.get("nombre", "")},
        "documento": {
            "codigo": document.code,
            "fecha_emision_larga": snapshot.get("documento", {}).get("fecha_emision_larga", ""),
        },
        "asunto": "Constancia de solicitud de reserva de stands",
        "condiciones": {"vigencia": "", "pago": ""},
        "stand": {"precio_m2_fmt": ""},
        "paquetes": [],
        "qr_svg": qr_svg(sitio_url + "#plano" if sitio_url else "https://example.invalid"),
        "cuerpo_html": build_constancia_html(document, version),
    }
    page = theme.get("pagina", "letter")
    return render_document("membrete.html.j2", context, page)


# --- URL firmada (descarga de la constancia, docs/04 §6.1) ------------------

def sign_document_token(document_id: uuid.UUID, ttl_seconds: int = URL_TTL_SECONDS) -> str:
    """Token firmado `{id}.{expira}.{firma}` para la descarga pública."""
    expires = int(time.time()) + ttl_seconds
    payload = f"{document_id}:{expires}"
    signature = hmac.new(
        get_settings().signing_secret.encode(), payload.encode(), hashlib.sha256
    ).hexdigest()
    return f"{document_id}.{expires}.{signature}"


def verify_document_token(token: str) -> uuid.UUID:
    """Verifica firma y vencimiento; devuelve el id del documento (404 si no)."""
    try:
        id_part, expires_part, signature = token.split(".")
        document_id = uuid.UUID(id_part)
        expires = int(expires_part)
    except (ValueError, AttributeError):
        raise not_found("El enlace no es válido.") from None
    payload = f"{document_id}:{expires}"
    expected = hmac.new(
        get_settings().signing_secret.encode(), payload.encode(), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(signature, expected) or expires < int(time.time()):
        raise not_found("El enlace no es válido o ha vencido.")
    return document_id
