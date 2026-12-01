"""Empresas y contactos: alta, normalización, no-contactar y reasignación.

La normalización de razón social (minúsculas, sin tildes, sin sufijos
societarios) alimenta `companies.normalized_name`, que usa el índice `pg_trgm`
para la detección de duplicados (docs/04 §4).
"""

import re
import unicodedata
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import write_audit
from app.core.errors import not_found, validation_error
from app.models.commercial import Company, Contact
from app.modules.duplicates import service as duplicates_module
from app.modules.outbound import service as outbound_service

# Sufijos societarios que no distinguen una empresa (docs/04 §4).
_LEGAL_SUFFIXES = {
    "srl", "sa", "sas", "ltda", "eirl", "cia", "co", "inc", "sac", "gmbh", "plc",
}
_NOISE_CHARS = re.compile(r"[.,;:()\"']")


def _pop_legal_suffixes(tokens: list[str]) -> list[str]:
    """Quita los sufijos societarios del final, incluidos los con puntos.

    «S.R.L.» llega tokenizado como ["s", "r", "l"]; el grupo se compone y se
    elimina si forma un sufijo conocido («srl», «sa», «eirl»…).
    """
    while tokens:
        if tokens[-1] in _LEGAL_SUFFIXES:
            tokens.pop()
            continue
        if len(tokens[-1]) == 1 and tokens[-1].isalpha():
            index = len(tokens) - 1
            while index >= 0 and len(tokens[index]) == 1 and tokens[index].isalpha():
                index -= 1
            group = "".join(tokens[index + 1:]).lower()
            if group in _LEGAL_SUFFIXES:
                del tokens[index + 1:]
                continue
        break
    return tokens


def normalize_name(name: str) -> str:
    """Minúsculas, sin tildes, sin puntuación y sin sufijos societarios."""
    text = unicodedata.normalize("NFD", name.lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    text = _NOISE_CHARS.sub(" ", text)
    tokens = [t for t in text.split() if t]
    return " ".join(_pop_legal_suffixes(tokens))


def normalize_phone(raw: str | None, region: str = "BO") -> str | None:
    """Normaliza a E.164 con `phonenumbers`. None si no es un número válido."""
    if not raw or not raw.strip():
        return None
    import phonenumbers

    try:
        parsed = phonenumbers.parse(raw.strip(), region)
    except phonenumbers.NumberParseException:
        return None
    if not phonenumbers.is_valid_number(parsed):
        return None
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)


async def create_company(
    session: AsyncSession,
    data: dict[str, Any],
    *,
    origin: str,
    created_by: uuid.UUID | None = None,
    owner_executive_id: uuid.UUID | None = None,
    detect_duplicates: bool = True,
) -> tuple[Company, list]:
    """Crea la empresa (y su contacto principal si llega) con detección de duplicados.

    Los posibles duplicados NO se fusionan: quedan en `duplicate_candidates`
    para decisión del administrador (docs/04 §4).
    """
    legal_name = (data.get("legal_name") or "").strip()
    if not (2 <= len(legal_name) <= 150):
        raise validation_error({"legal_name": "La razón social debe tener 2 a 150 caracteres."})

    company = Company(
        legal_name=legal_name,
        normalized_name=normalize_name(legal_name),
        rubro_id=data.get("rubro_id"),
        country=data.get("country") or "Bolivia",
        department=data.get("department") or "",
        city=data.get("city") or "",
        tax_id=data.get("tax_id"),
        website=data.get("website") or "",
        social=data.get("social") or {},
        origin=origin,
        owner_executive_id=owner_executive_id,
        created_by=created_by,
    )
    session.add(company)
    await session.flush()

    contact = None
    contact_data = data.get("contact") or {}
    if contact_data.get("full_name"):
        contact = Contact(
            company_id=company.id,
            full_name=contact_data["full_name"].strip(),
            position=contact_data.get("position") or "",
            email=(contact_data.get("email") or "").strip().lower() or None,
            whatsapp_e164=normalize_phone(contact_data.get("whatsapp")),
            phone=contact_data.get("phone") or None,
            is_primary=True,
        )
        session.add(contact)
        await session.flush()

    channels = [
        c for c in (contact.email if contact else None,
                    contact.whatsapp_e164 if contact else None,
                    contact.phone if contact else None) if c
    ]
    if contact is not None and not channels:
        company.contact_status = "sin_contacto"

    candidates = []
    if detect_duplicates:
        candidates = await duplicates_module.register_for_company(session, company)
    await write_audit(
        session, action="empresa_creada", entity="companies", entity_id=company.id,
        actor_user_id=created_by, actor_kind="usuario" if created_by else "sistema",
        diff={"legal_name": legal_name, "origin": origin},
    )
    return company, candidates


async def update_company(
    session: AsyncSession,
    company: Company,
    data: dict[str, Any],
    *,
    by_user: uuid.UUID | None,
) -> Company:
    """Edita los datos administrativos de la empresa (docs/03 §3.3 «Formulario»)."""
    diff: dict[str, Any] = {}
    if "legal_name" in data and data["legal_name"]:
        legal_name = str(data["legal_name"]).strip()
        if not (2 <= len(legal_name) <= 150):
            raise validation_error(
                {"legal_name": "La razón social debe tener 2 a 150 caracteres."}
            )
        company.legal_name = legal_name
        company.normalized_name = normalize_name(legal_name)
        diff["legal_name"] = legal_name
    for field in ("rubro_id", "country", "department", "city", "tax_id", "website",
                  "status", "owner_executive_id"):
        if field in data and data[field] is not None and getattr(company, field) != data[field]:
            diff[field] = str(data[field])
            setattr(company, field, data[field])
    if "social" in data and data["social"] is not None:
        company.social = data["social"]
        diff["social"] = str(data["social"])
    if diff:
        await write_audit(
            session, action="empresa_actualizada", entity="companies", entity_id=company.id,
            actor_user_id=by_user, diff=diff,
        )
    await session.flush()
    return company


async def do_not_contact(
    session: AsyncSession,
    company: Company,
    *,
    reason: str,
    by_user: uuid.UUID | None,
) -> dict[str, int]:
    """Marca No contactar (AF-15): exclusión + cancelación de envíos pendientes."""
    if not reason.strip():
        raise validation_error({"reason": "Debes indicar el motivo."})
    company.do_not_contact = True
    added = 0
    result = await session.execute(select(Contact).where(Contact.company_id == company.id))
    contacts = list(result.scalars().all())
    for contact in contacts:
        if contact.email:
            added += int(await outbound_service.mark_suppressed(
                session, kind="email", value=contact.email, reason=reason,
                source="no_contactar", created_by=by_user,
            ))
            domain = contact.email.split("@", 1)[1]
            added += int(await outbound_service.mark_suppressed(
                session, kind="dominio", value=domain, reason=reason,
                source="no_contactar", created_by=by_user,
            ))
        for phone in (contact.whatsapp_e164, contact.phone):
            if phone:
                added += int(await outbound_service.mark_suppressed(
                    session, kind="telefono", value=phone, reason=reason,
                    source="no_contactar", created_by=by_user,
                ))
    cancelled = await outbound_service.cancel_pending(session, company_id=company.id)
    await write_audit(
        session, action="empresa_no_contactar", entity="companies", entity_id=company.id,
        actor_user_id=by_user, diff={"reason": reason, "supresiones": added,
                                     "envios_cancelados": cancelled},
    )
    return {"supresiones": added, "envios_cancelados": cancelled}


async def bulk_reassign(
    session: AsyncSession,
    company_ids: list[uuid.UUID],
    to_executive: uuid.UUID,
    *,
    by_user: uuid.UUID | None,
) -> int:
    """Reasigna empresas (y sus leads abiertos) a un ejecutivo (docs/03 §3.3)."""
    from app.models.commercial import Lead
    from app.modules.assignment.service import OPEN_STAGES, reassign

    count = 0
    for company_id in company_ids:
        company = await session.get(Company, company_id)
        if company is None:
            raise not_found(f"La empresa {company_id} no existe.")
        company.owner_executive_id = to_executive
        result = await session.execute(
            select(Lead).where(Lead.company_id == company_id, Lead.stage.in_(OPEN_STAGES))
        )
        for lead in result.scalars().all():
            await reassign(session, lead, to_executive, by_user=by_user,
                           reason="reasignacion_masiva")
        count += 1
    await write_audit(
        session, action="empresas_reasignadas", entity="companies",
        actor_user_id=by_user,
        diff={"empresas": [str(c) for c in company_ids], "a": str(to_executive)},
    )
    return count
