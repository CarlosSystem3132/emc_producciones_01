"""Documentos (docs/04 §1.4, AF-07 y AF-08): la constancia automática (Fase
2) y el asistente «Nuevo documento» de la Fase 3.

La constancia se crea **Aprobada** con su `data_snapshot` (AF-01 paso 9); el
PDF se genera bajo demanda desde el snapshot + la versión de plantilla y el
layout EXPOINCO (`documents/render.py`). El enlace de descarga va firmado con
vencimiento (`signing_secret`).

Fase 3 (AF-07): documentos de cualquier tipo con bloques editados
(`edited_blocks`), reglas de `docs/07` §6 y estados
`borrador|en_revision|aprobado|enviado|anulado`. Los contratos nunca se
aprueban ni se envían sin acción humana.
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


# --- Fase 3: asistente «Nuevo documento» (AF-07) y envío (AF-08) -----------

SHARE_URL_TTL_SECONDS = 7 * 24 * 3600  # enlace firmado de WhatsApp (AF-08)

KIND_LAYOUT = {
    "constancia": "membrete",
    "propuesta": "membrete",
    "contrato": "membrete",
    "invitacion_comercial": "invitacion",
}
KIND_PREFIX = {
    "constancia": "CON",
    "propuesta": "PRO",
    "contrato": "CTR",
    "invitacion_comercial": "INV",
}
WIZARD_KINDS = set(KIND_LAYOUT)
# `documents.approval` (Configuración): cuáles tipos exigen revisión humana.
DEFAULT_APPROVAL = {
    "constancia": "no", "propuesta": "si",
    "invitacion_comercial": "no", "contrato": "siempre",
}


def load_invitacion_blocks() -> list[dict[str, Any]]:
    """Bloques iniciales de la invitación comercial (docs/07 §6.7)."""
    import json

    from app.modules.documents.render import LAYOUT_DIR

    data = json.loads((LAYOUT_DIR / "invitacion_blocks.json").read_text(encoding="utf-8"))
    return [dict(block) for block in data["blocks"]]


def render_body_html(body: list[dict[str, Any]], snapshot: dict[str, Any]) -> str:
    """Renderiza los bloques con las variables del snapshot (ya saneados)."""
    from jinja2.sandbox import SandboxedEnvironment

    env = SandboxedEnvironment(autoescape=True)
    parts: list[str] = []
    for block in body:
        content = str(block.get("contenido") or "")
        rendered = env.from_string(content).render(**snapshot)
        if rendered.lstrip().startswith(("<p", "<ul", "<ol")):
            parts.append(rendered)
        else:
            parts.append(f"<p>{rendered}</p>")
    return "\n".join(parts)


def _join(values: list[str]) -> str:
    """Une valores distintos en el orden dado (para las variables `stand.*`)."""
    seen: list[str] = []
    for value in values:
        if value and value not in seen:
            seen.append(value)
    return ", ".join(seen)


async def build_wizard_snapshot(
    session: AsyncSession,
    *,
    kind: str,
    company: Company,
    contact: Contact | None,
    executive: User | None,
    items: list[Any] | None,
    calc: Any | None,
    issued_at: datetime,
    code: str,
    valid_until: datetime | None = None,
) -> dict[str, Any]:
    """Snapshot del asistente con la lista blanca de `docs/07` §5.

    `stand.*` y `paquete.*` unen los valores distintos de la selección; los
    importes de `total.*` salen del cálculo de `docs/04` §1.8. La invitación
    comercial no lleva stands: usa los paquetes activos y el precio por m².
    """
    from decimal import Decimal as D

    from app.modules.documents.render import fecha_larga
    from app.modules.pricing.service import SolicitudItem, stand_price

    profile = await get_setting(session, "org.profile", {}) or {}
    currency = await get_setting(session, "pricing.currency", "USD")
    validity = await get_setting(session, "pricing.proposal_validity", "")
    payment = await get_setting(session, "pricing.payment_terms", "")
    basic_benefits = await get_setting(session, "stand.basic_benefits", []) or []
    event = (await session.execute(select(Event).limit(1))).scalar_one_or_none()
    event_start = event.event_date if event else None
    event_end_raw = (event.goals or {}).get("fecha_fin") if event else None
    event_end = datetime.strptime(event_end_raw, "%Y-%m-%d").date() if event_end_raw else None

    from app.models.commercial import Rubro
    from app.models.inventory import Zone

    rubro_name = ""
    if company.rubro_id is not None:
        rubro = await session.get(Rubro, company.rubro_id)
        rubro_name = rubro.name if rubro else ""
    zone_names = {
        zone.id: zone.name
        for zone in (await session.execute(select(Zone))).scalars().all()
    }

    executive_profile = None
    if executive is not None:
        from app.models.identity import ExecutiveProfile

        executive_profile = await session.get(ExecutiveProfile, executive.id)

    typed_items: list[SolicitudItem] = list(items or [])
    bases = [stand_price(item.stand) for item in typed_items]
    applied = [D(str(line.price_snapshot.get("applied_price") or 0)) for line in (calc.lineas if calc else [])]
    discounts = [a - line.total for a, line in zip(applied, calc.lineas, strict=False)] if calc else []
    package = typed_items[0].package if typed_items and typed_items[0].package else None

    return {
        "documento": {
            "codigo": code,
            "fecha_emision": issued_at.strftime("%d/%m/%Y %H:%M"),
            "fecha_emision_larga": fecha_larga(issued_at.date()),
            "validez_hasta": (valid_until.strftime("%d/%m/%Y %H:%M") if valid_until else ""),
        },
        "empresa": {
            "razon_social": company.legal_name,
            "nit": company.tax_id or "",
            "rubro": rubro_name,
            "ciudad": company.city,
            "pais": company.country,
        },
        "contacto": {
            "nombre": contact.full_name if contact else "",
            "cargo": contact.position if contact else "",
            "correo": (contact.email if contact and contact.email else ""),
            "whatsapp": (contact.whatsapp_e164 or contact.phone) if contact else "",
        },
        "stand": {
            "codigo": _join([item.stand.code for item in typed_items]),
            "zona": _join([zone_names.get(item.stand.zone_id, "") for item in typed_items]),
            "tipo": _join([item.stand.type for item in typed_items]),
            "area_m2": _join([str(item.stand.area_m2) for item in typed_items]),
            "precio_base": _fmt_money(sum(bases), currency),
            "precio_m2": _join([
                _fmt_money(item.stand.price_per_m2, "") for item in typed_items
            ]),
            "beneficios_estandar": " · ".join(str(b) for b in basic_benefits),
        },
        "paquete": {
            "nombre": package.name if package else "",
            "precio": _fmt_money(package.price if package else None, currency),
            "beneficios": " · ".join(str(b) for b in (package.benefits if package else [])),
        },
        "total": {
            "precio_stand": _fmt_money(sum(bases), currency),
            "precio_paquete": _fmt_money(package.price if package else None, currency),
            "precio_aplicado": _fmt_money(sum(applied) if calc else D("0"), currency),
            "descuento": _fmt_money(sum(discounts) if calc else D("0"), currency),
            "final": _fmt_money(calc.total if calc else D("0"), currency),
        },
        "moneda": currency,
        "ejecutivo": {
            "nombre": executive.full_name if executive else "",
            "cargo": (executive_profile.job_title if executive_profile else "") or "",
            "whatsapp": executive_profile.whatsapp_e164 if executive_profile else "",
            "correo": executive.email if executive else "",
        },
        "evento": {
            "nombre": event.name if event else "",
            "fecha": (event_start.strftime("%d/%m/%Y") if event_start else ""),
            "fecha_larga": (fecha_larga(event_start, event_end) if event_start else ""),
            "anio": str(event_start.year) if event_start else "",
            "lugar": event.venue if event else "",
        },
        "bloqueo": {"minutos": ""},
        "remitente": {
            "razon_social": profile.get("razon_social", ""),
            "nit": profile.get("nit", ""),
            "datos_legales": profile.get("datos_legales", ""),
            "correo": profile.get("correo_envio", ""),
            "direccion": profile.get("direccion", ""),
            "contacto": profile.get("contacto", ""),
            "area": profile.get("area", ""),
            "ciudad": profile.get("ciudad", ""),
            "whatsapp": profile.get("whatsapp", ""),
            "telefono_fijo": profile.get("telefono", ""),
        },
        "sitio": {"url": profile.get("sitio_url", "")},
        "condiciones": {"vigencia": validity, "pago": payment},
    }


async def sample_snapshot() -> dict[str, Any]:
    """Contexto de MUESTRA para «Vista previa» de plantillas (docs/03 §3.13)."""
    from datetime import date as date_type

    from app.modules.documents.render import fecha_larga

    return {
        "documento": {
            "codigo": "EJE-00000",
            "fecha_emision": "01/01/2027 09:00",
            "fecha_emision_larga": fecha_larga(date_type(2027, 1, 1)),
            "validez_hasta": "01/01/2027 09:30",
        },
        "empresa": {"razon_social": "Empresa de ejemplo S.R.L.", "nit": "0000000001",
                     "rubro": "Rubro de ejemplo", "ciudad": "Ciudad", "pais": "Bolivia"},
        "contacto": {"nombre": "Contacto de ejemplo", "cargo": "Cargo",
                      "correo": "contacto@ejemplo.com", "whatsapp": "+591 00000000"},
        "stand": {"codigo": "A-01", "zona": "este", "tipo": "interior", "area_m2": "9",
                   "precio_base": "USD 882.00", "precio_m2": "USD 98.00",
                   "beneficios_estandar": "Beneficio estándar de ejemplo"},
        "paquete": {"nombre": "Oro", "precio": "USD 2500.00", "beneficios": "Beneficio de ejemplo"},
        "total": {"precio_stand": "USD 882.00", "precio_paquete": "USD 2500.00",
                   "precio_aplicado": "USD 2500.00", "descuento": "USD 0.00", "final": "USD 2500.00"},
        "moneda": "USD",
        "ejecutivo": {"nombre": "Ejecutivo de ejemplo", "cargo": "Ejecutivo de cuentas",
                       "whatsapp": "+591 00000000", "correo": "ejecutivo@ejemplo.com"},
        "evento": {"nombre": "Evento de ejemplo", "fecha": "21/04/2027",
                    "fecha_larga": fecha_larga(date_type(2027, 4, 21), date_type(2027, 4, 23)),
                    "anio": "2027", "lugar": "Lugar de ejemplo"},
        "bloqueo": {"minutos": "30"},
        "remitente": {"razon_social": "EMC Producciones", "nit": "0000000000",
                       "datos_legales": "Datos legales de ejemplo", "correo": "contacto@ejemplo.com",
                       "direccion": "Dirección de ejemplo", "contacto": "Contacto",
                       "area": "Dirección Comercial", "ciudad": "Ciudad", "whatsapp": "+591 00000000",
                       "telefono_fijo": "+591 00000000"},
        "sitio": {"url": "https://ejemplo.com"},
        "condiciones": {"vigencia": "Vigencia de ejemplo", "pago": "Forma de pago de ejemplo"},
    }


async def get_template_version_or_404(
    session: AsyncSession, version_id: uuid.UUID
) -> TemplateVersion:
    version = await session.get(TemplateVersion, version_id)
    if version is None:
        raise not_found("La versión de plantilla no existe.")
    return version


async def create_document(
    session: AsyncSession,
    *,
    user: User,
    company: Company,
    contact: Contact | None,
    template: Template,
    lead: Lead | None,
    executive: User | None,
    items: list[Any] | None,
    calc: Any | None,
    edits: dict[str, str] | None,
    valid_until: datetime | None,
    by_agent: bool = False,
) -> Document:
    """Crea un documento del asistente (AF-07 pasos 1–6).

    - Aplica y valida los bloques editados (`docs/07` §6).
    - Un contrato con cláusulas vacías se rechaza.
    - Estado inicial según `documents.approval`; lo creado por el administrador
      queda **Aprobado** al confirmar (el contrato siempre en Borrador).
    """
    from app.core.audit import write_audit
    from app.core.errors import validation_error
    from app.modules.documents.blocks import (
        apply_edits,
        check_contract_clauses,
        validate_body,
    )

    if template.current_version_id is None:
        raise validation_error({"template": "La plantilla no tiene versión publicada."})
    if template.kind not in WIZARD_KINDS:
        raise validation_error({"kind": f"Tipo de documento no permitido: {template.kind}."})
    if template.channel == "pdf" and not items and template.kind != "invitacion_comercial":
        raise validation_error({"items": "Elige al menos un stand o una oportunidad."})

    version = await get_template_version_or_404(session, template.current_version_id)
    body = apply_edits(list(version.body or []), edits)
    validate_body(body, kind=template.kind)
    check_contract_clauses(body, kind=template.kind)

    code = await next_code_kind(session, template.kind)
    issued_at = datetime.now(tz=None).astimezone()
    snapshot = await build_wizard_snapshot(
        session, kind=template.kind, company=company, contact=contact,
        executive=executive, items=items, calc=calc,
        issued_at=issued_at, code=code, valid_until=valid_until,
    )
    snapshot["edited_body"] = body
    if contact is not None:
        snapshot["contacto_id"] = str(contact.id)

    approval_mode = (await get_setting(session, "documents.approval", DEFAULT_APPROVAL)) or {}
    mode = str(approval_mode.get(template.kind, DEFAULT_APPROVAL.get(template.kind, "si")))
    is_admin = user.role == "admin"
    # AF-07 paso 6: el contrato siempre nace en Borrador; lo demás nace
    # Aprobado salvo que el tipo exija revisión y lo cree un ejecutivo.
    if template.kind == "contrato" or (not is_admin and mode in ("si", "siempre")):
        status = "borrador"
    else:
        status = "aprobado"

    document = Document(
        kind=template.kind,
        lead_id=lead.id if lead else None,
        company_id=company.id,
        template_version_id=version.id,
        data_snapshot=snapshot,
        edited_blocks=edits or {},
        status=status,
        created_by_kind="agente" if by_agent else "usuario",
        created_by=user.id,
        approved_at=issued_at if status == "aprobado" else None,
        code=code,
        valid_until=valid_until,
    )
    session.add(document)
    await write_audit(
        session, action="documento_creado", entity="documents", entity_id=code,
        actor_user_id=user.id, diff={"kind": template.kind, "company": company.legal_name},
    )
    await session.flush()
    return document


async def next_code_kind(session: AsyncSession, kind: str) -> str:
    prefix = KIND_PREFIX.get(kind, "DOC")
    value = (await session.execute(text("SELECT nextval('document_code_seq')"))).scalar()
    return f"{prefix}-{int(value or 0):05d}"


async def load_wizard_targets(
    session: AsyncSession,
    *,
    user: User,
    company_id: uuid.UUID,
    contact_id: uuid.UUID | None,
    lead_id: uuid.UUID | None,
) -> tuple[Company, Contact | None, Lead | None, User | None]:
    """Empresa, contacto, oportunidad y ejecutivo del asistente (AF-07 paso 1).

    El ejecutivo solo opera su cartera (§3.14.1); el contacto por defecto es el
    principal de la empresa.
    """
    from app.core.errors import forbidden

    company = await session.get(Company, company_id)
    if company is None:
        raise not_found("La empresa no existe.")
    if user.role == "ejecutivo" and company.owner_executive_id != user.id:
        raise forbidden("La empresa no está en tu cartera.")

    contact: Contact | None = None
    if contact_id is not None:
        contact = await session.get(Contact, contact_id)
        if contact is None or contact.company_id != company.id:
            raise not_found("El contacto no existe en esa empresa.")
    else:
        contacts = (await session.execute(
            select(Contact).where(Contact.company_id == company.id)
            .order_by(Contact.is_primary.desc())
        )).scalars().all()
        contact = contacts[0] if contacts else None

    lead: Lead | None = None
    if lead_id is not None:
        lead = await session.get(Lead, lead_id)
        if lead is None or lead.company_id != company.id:
            raise not_found("La oportunidad no existe en esa empresa.")
        if user.role == "ejecutivo" and lead.executive_id != user.id:
            raise forbidden("La oportunidad no está en tu cartera.")

    executive: User | None = None
    if lead is not None and lead.executive_id is not None:
        executive = await session.get(User, lead.executive_id)
    elif company.owner_executive_id is not None:
        executive = await session.get(User, company.owner_executive_id)
    return company, contact, lead, executive


async def resolve_items(
    session: AsyncSession, *, user: User, items_data: list[dict[str, Any]]
) -> tuple[list[Any], Any]:
    """Stands del asistente con su opción de compra (AF-07 paso 3).

    Reglas (docs/03 §3.14.1): stands disponibles y habilitados, máximo 4, sin
    bloquearlos ni reservarlos; precio con `docs/04` §1.8; el descuento del
    ejecutivo respeta `discount.exec_max_pct` (sobre el tope se gestiona con
    el administrador).
    """
    from decimal import Decimal as D

    from app.core.errors import validation_error
    from app.models.inventory import Package, Stand
    from app.modules.pricing.service import SolicitudItem, calcular

    if not items_data:
        raise validation_error({"items": "Elige al menos un stand."})
    if len(items_data) > 4:
        raise validation_error({"items": "Máximo 4 stands por documento."})
    max_discount = D(str(await get_setting(session, "discount.exec_max_pct", 0) or 0))
    currency = await get_setting(session, "pricing.currency", "USD")
    typed: list[SolicitudItem] = []
    for item in items_data:
        stand = await session.get(Stand, uuid.UUID(str(item["stand_id"])))
        if stand is None:
            raise not_found("El stand no existe.")
        if stand.status != "disponible" or not stand.enabled:
            raise validation_error(
                {"items": f"El stand {stand.code} no está disponible y habilitado."}
            )
        package = None
        if item.get("package_id"):
            package = await session.get(Package, uuid.UUID(str(item["package_id"])))
            if package is None or not package.active:
                raise validation_error({"package": "El paquete no existe o está inactivo."})
        discount = D(str(item.get("discount_pct") or 0))
        if discount < 0 or discount > 100:
            raise validation_error({"discount_pct": "El descuento va de 0 a 100."})
        if user.role != "admin" and discount > max_discount:
            raise validation_error({
                "discount_pct": (
                    f"El descuento supera tu tope ({max_discount}%). "
                    "Solicita la aprobación del administrador."
                )
            })
        typed.append(SolicitudItem(
            stand=stand, package=package, discount_pct=discount,
            discount_reason=str(item.get("discount_reason") or ""),
        ))
    return typed, calcular(typed, currency)


async def edit_document(
    session: AsyncSession, document: Document, edits: dict[str, str], *, by_user: uuid.UUID | None
) -> Document:
    """Edita bloques; un documento En revisión o Aprobado vuelve a Borrador."""
    from app.core.audit import write_audit
    from app.core.errors import conflict
    from app.modules.documents.blocks import apply_edits, check_contract_clauses, validate_body

    if document.status in ("enviado", "anulado"):
        raise conflict("document_locked", "Un documento enviado o anulado no se edita.")
    version = await get_template_version_or_404(session, document.template_version_id)
    body = apply_edits(list(version.body or []), edits)
    validate_body(body, kind=document.kind)
    check_contract_clauses(body, kind=document.kind)
    snapshot = dict(document.data_snapshot or {})
    snapshot["edited_body"] = body
    document.data_snapshot = snapshot
    document.edited_blocks = edits
    if document.status in ("en_revision", "aprobado"):
        document.status = "borrador"
        document.approved_at = None
        document.approved_by = None
    await write_audit(
        session, action="documento_editado", entity="documents", entity_id=document.code,
        actor_user_id=by_user, diff={"status": document.status},
    )
    await session.flush()
    return document


async def submit_document(
    session: AsyncSession, document: Document, *, by_user: uuid.UUID
) -> Document:
    """«Enviar a revisión»: En revisión + `approvals` pendiente + aviso (AF-07 paso 7)."""
    from app.core.audit import write_audit
    from app.core.errors import conflict
    from app.models.automation import Approval
    from app.modules.notifications.service import notify_admins

    if document.status != "borrador":
        raise conflict("document_state", "Solo un documento en Borrador se envía a revisión.")
    document.status = "en_revision"
    session.add(Approval(
        entity_type="documents", entity_id=document.code,
        requested_by_kind="usuario", status="pendiente",
    ))
    await write_audit(
        session, action="documento_en_revision", entity="documents", entity_id=document.code,
        actor_user_id=by_user, diff={"status": document.status},
    )
    await notify_admins(
        session, kind="documento_en_revision",
        payload={"document": document.code},
        dedup_key=f"documento_en_revision:{document.code}",
    )
    await session.flush()
    return document


async def decide_document(
    session: AsyncSession,
    document: Document,
    *,
    approve: bool,
    by_user: uuid.UUID,
    comment: str = "",
) -> Document:
    """Aprueba (→ Aprobado) o rechaza con comentario (→ Borrador)."""
    from datetime import datetime as dt

    from sqlalchemy import update

    from app.core.audit import write_audit
    from app.core.errors import conflict
    from app.models.automation import Approval

    if document.status not in ("en_revision", "borrador"):
        raise conflict("document_state", "Solo se revisan documentos en Borrador o En revisión.")
    if document.kind == "contrato" and not approve:
        pass
    document.status = "aprobado" if approve else "borrador"
    document.approved_by = by_user if approve else None
    document.approved_at = dt.now(tz=None).astimezone() if approve else None
    await session.execute(
        update(Approval)
        .where(Approval.entity_type == "documents", Approval.entity_id == document.code,
               Approval.status == "pendiente")
        .values(status="aprobado" if approve else "rechazado", decided_by=by_user,
                decided_at=dt.now(tz=None).astimezone(), notes=comment)
    )
    await write_audit(
        session, action="documento_aprobado" if approve else "documento_rechazado",
        entity="documents", entity_id=document.code, actor_user_id=by_user,
        diff={"status": document.status, "comment": comment},
    )
    await session.flush()
    return document


async def void_document(
    session: AsyncSession, document: Document, *, by_user: uuid.UUID, reason: str = ""
) -> Document:
    from app.core.audit import write_audit
    from app.core.errors import conflict

    if document.status == "enviado":
        raise conflict("document_state", "Un documento enviado no se anula desde el panel.")
    document.status = "anulado"
    await write_audit(
        session, action="documento_anulado", entity="documents", entity_id=document.code,
        actor_user_id=by_user, diff={"reason": reason},
    )
    await session.flush()
    return document


def _plain_text(body: list[dict[str, Any]], snapshot: dict[str, Any]) -> str:
    """Versión texto plano de los bloques (cuerpo del correo de envío)."""
    import re

    from jinja2.sandbox import SandboxedEnvironment

    env = SandboxedEnvironment(autoescape=False)
    parts: list[str] = []
    for block in body:
        rendered = env.from_string(str(block.get("contenido") or "")).render(**snapshot)
        text = re.sub(r"<[^>]+>", " ", rendered)
        parts.append(" ".join(text.split()))
    return "\n\n".join(p for p in parts if p)


async def send_document_email(
    session: AsyncSession,
    document: Document,
    *,
    to_address: str,
    subject: str,
    body: str | None,
    sender_account_id: uuid.UUID | None,
    by_user: User,
) -> Any:
    """Encola el envío del documento por correo (AF-08).

    Solo documentos **Aprobados**; la exclusión y `do_not_contact` los vuelve a
    comprobar el despacho. `Reply-To` del ejecutivo; el PDF viaja como adjunto
    descargado por n8n con `claim_token`.
    """
    from app.core.audit import write_audit
    from app.core.errors import conflict
    from app.modules.outbound.service import queue_message

    if document.status != "aprobado":
        raise conflict("document_not_approved", "Solo se envían documentos Aprobados.")
    version = await get_template_version_or_404(session, document.template_version_id)
    snapshot = dict(document.data_snapshot or {})
    blocks = snapshot.get("edited_body") or list(version.body or [])
    kind_map = {"invitacion_comercial": "invitacion"}
    message = await queue_message(
        session,
        channel="correo",
        kind=kind_map.get(document.kind, document.kind),
        company_id=document.company_id,
        contact_id=(snapshot.get("contacto_id") and uuid.UUID(str(snapshot["contacto_id"]))) or None,
        lead_id=document.lead_id,
        document_id=document.id,
        to_address=to_address,
        subject=subject or str(version.subject or document.code),
        body=body if body is not None else _plain_text(blocks, snapshot),
        reply_to=snapshot.get("ejecutivo", {}).get("correo") or None,
        sender_account_id=sender_account_id,
        idempotency_key=f"documento:{document.id}:{to_address}",
        scheduled_at=datetime.now(tz=None).astimezone(),
    )
    await write_audit(
        session, action="documento_enviado", entity="documents", entity_id=document.code,
        actor_user_id=by_user.id, diff={"to": to_address},
    )
    await session.flush()
    return message


def sign_share_token(document_id: uuid.UUID) -> str:
    """Enlace firmado de 7 días para compartir por WhatsApp (AF-08)."""
    return sign_document_token(document_id, ttl_seconds=SHARE_URL_TTL_SECONDS)


# --- Render genérico (Fase 3) ----------------------------------------------


async def _theme_and_page(session: AsyncSession) -> tuple[dict[str, Any], str]:
    from app.models.documents import Layout

    layout = (await session.execute(
        select(Layout).where(Layout.name == "expoinco")
    )).scalar_one_or_none()
    theme = dict(layout.theme) if layout else {}
    return theme, str(theme.get("pagina", "letter"))


async def _packages_context(session: AsyncSession) -> tuple[list[dict[str, Any]], str]:
    """Paquetes activos y precio por m² para la invitación comercial (§6.7)."""
    from app.models.inventory import Package

    currency = await get_setting(session, "pricing.currency", "USD")
    base_per_m2 = await get_setting(session, "pricing.base_per_m2", 0)
    packages = (await session.execute(
        select(Package).where(Package.active.is_(True)).order_by(Package.sort_order)
    )).scalars().all()
    rows = [
        {
            "clave": package.name.strip().lower(),
            "nombre": package.name,
            "precio_fmt": _fmt_money(package.price, currency),
            "beneficios": [str(b) for b in (package.benefits or [])],
        }
        for package in packages
    ]
    return rows, _fmt_money(base_per_m2, "")


def _base_pdf_context(
    snapshot: dict[str, Any], *, code: str, subject: str, theme: dict[str, Any]
) -> dict[str, Any]:
    from app.modules.documents.render import qr_svg

    remitente = dict(snapshot.get("remitente", {}))
    remitente.setdefault("whatsapp_url", f"https://wa.me/{str(remitente.get('whatsapp', '')).lstrip('+')}")
    remitente.setdefault(
        "telefono_fijo_tel",
        "".join(c for c in str(remitente.get("telefono_fijo", "")) if c.isdigit() or c == "+"),
    )
    remitente.setdefault("mapa_url", "")
    sitio_url = snapshot.get("sitio", {}).get("url", "")
    marca = {
        key: theme[theme_key]
        for key, theme_key in (
            ("nombre", "marca_nombre"),
            ("subtitulo", "marca_subtitulo"),
            ("firma_pie", "marca_firma_pie"),
        )
        if theme.get(theme_key)
    }
    return {
        "titulo": f"EXPOINCO · {code}",
        "marca": marca,
        "moneda": snapshot.get("moneda", "USD"),
        "evento": snapshot.get("evento", {"fecha_larga": "", "anio": "", "lugar": ""}),
        "remitente": remitente,
        "sitio": {"url": sitio_url},
        "empresa": snapshot.get("empresa", {"razon_social": ""}),
        "contacto": snapshot.get("contacto", {"nombre": "", "cargo": ""}),
        "ejecutivo": {"nombre": snapshot.get("ejecutivo", {}).get("nombre", "")},
        "documento": {
            "codigo": code,
            "fecha_emision_larga": snapshot.get("documento", {}).get("fecha_emision_larga", ""),
        },
        "asunto": subject,
        "condiciones": snapshot.get("condiciones", {"vigencia": "", "pago": ""}),
        "qr_svg": qr_svg(sitio_url + "#plano" if sitio_url else "https://example.invalid"),
    }


async def render_wizard_pdf(
    session: AsyncSession,
    document: Document,
    *,
    body: list[dict[str, Any]] | None = None,
    snapshot: dict[str, Any] | None = None,
) -> bytes:
    """PDF del documento del asistente (una hoja, EXPOINCO).

    Los contratos no aprobados salen con marca de agua BORRADOR (§3.14).
    """
    from app.modules.documents.render import render_document

    version = await get_template_version_or_404(session, document.template_version_id)
    snap = snapshot if snapshot is not None else dict(document.data_snapshot or {})
    blocks = body if body is not None else (snap.get("edited_body") or list(version.body or []))
    theme, page = await _theme_and_page(session)
    subject = str(version.subject or document.code)
    context = _base_pdf_context(snap, code=document.code, subject=subject, theme=theme)

    if document.kind == "invitacion_comercial":
        paquetes, precio_m2_fmt = await _packages_context(session)
        context.update({
            "bloques": {str(b.get("id")): render_body_html([b], snap) for b in blocks},
            "paquetes": paquetes,
            "stand": {"precio_m2_fmt": precio_m2_fmt},
        })
        template_name = "invitacion.html.j2"
    else:
        context["cuerpo_html"] = render_body_html(blocks, snap)
        template_name = "membrete.html.j2"

    watermark = "BORRADOR" if document.kind == "contrato" and document.status != "aprobado" else None
    return render_document(template_name, context, page, watermark=watermark)


async def preview_template_pdf(
    session: AsyncSession, version: TemplateVersion, kind: str
) -> bytes:
    """«Vista previa» de una plantilla con datos de muestra (§3.13)."""
    from app.core.errors import validation_error
    from app.modules.documents.render import render_document

    if kind not in KIND_LAYOUT:
        raise validation_error({"kind": f"Tipo no renderizable: {kind}."})
    snap = await sample_snapshot()
    blocks = list(version.body or [])
    theme, page = await _theme_and_page(session)
    context = _base_pdf_context(
        snap, code="EJE-00000", subject=str(version.subject or "Vista previa"), theme=theme
    )
    if kind == "invitacion_comercial":
        paquetes, precio_m2_fmt = await _packages_context(session)
        context.update({
            "bloques": {str(b.get("id")): render_body_html([b], snap) for b in blocks},
            "paquetes": paquetes,
            "stand": {"precio_m2_fmt": precio_m2_fmt},
        })
        return render_document("invitacion.html.j2", context, page)
    context["cuerpo_html"] = render_body_html(blocks, snap)
    return render_document("membrete.html.j2", context, page)


async def preview_template_text(version: TemplateVersion) -> dict[str, str]:
    """«Vista previa» de plantilla de correo: variables resueltas con datos de muestra."""
    from jinja2.sandbox import SandboxedEnvironment

    snap = await sample_snapshot()
    env = SandboxedEnvironment(autoescape=False)
    subject = env.from_string(str(version.subject or "")).render(**snap)
    body = "\n".join(
        " ".join(env.from_string(str(b.get("contenido") or "")).render(**snap).split())
        for b in (version.body or [])
    )
    return {"subject": subject, "body": body}
