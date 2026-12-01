"""Detección y resolución de duplicados (docs/04 §4).

Señales: correo exacto; teléfono/WhatsApp normalizado igual; razón social
normalizada (exacta o por similitud `pg_trgm` > umbral); NIT. El resultado va a
`duplicate_candidates`; decide el administrador y NUNCA se fusiona automáticamente.
"""

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, cast

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import write_audit
from app.core.errors import conflict, not_found, validation_error
from app.models.commercial import Company, Contact, DuplicateCandidate, Lead
from app.modules.settings.service import get_setting

DEFAULT_THRESHOLD = 0.85

SCORE_EXACT_NAME = Decimal("1.000")
SCORE_NIT = Decimal("0.950")
SCORE_EMAIL = Decimal("0.950")
SCORE_PHONE = Decimal("0.900")


async def find_matches(
    session: AsyncSession,
    *,
    normalized_name: str,
    legal_name: str,
    email: str | None = None,
    phone: str | None = None,
    tax_id: str | None = None,
    exclude_id: uuid.UUID | None = None,
) -> list[tuple[Company, Decimal, dict]]:
    """Busca empresas que podrían ser la misma. Devuelve (empresa, puntaje, señales)."""
    threshold = float(await get_setting(session, "duplicates.threshold", DEFAULT_THRESHOLD))
    matches: dict[uuid.UUID, tuple[Company, Decimal, dict]] = {}

    def add(company: Company, score: Decimal, signal: str) -> None:
        if exclude_id is not None and company.id == exclude_id:
            return
        current = matches.get(company.id)
        if current is None or score > current[1]:
            signals = dict(current[2]) if current else {}
            signals[signal] = True
            matches[company.id] = (company, score, signals)
        else:
            current[2][signal] = True

    # Nombre normalizado exacto.
    result = await session.execute(
        select(Company).where(Company.normalized_name == normalized_name)
    )
    for company in result.scalars().all():
        add(company, SCORE_EXACT_NAME, "nombre_exacto")

    # Similitud de trigramas sobre el nombre normalizado.
    result = await session.execute(
        select(Company, func.similarity(Company.normalized_name, normalized_name))
        .where(func.similarity(Company.normalized_name, normalized_name) > threshold)
    )
    # `Row` se comporta como tupla; el cast es solo de tipado estático.
    for company, sim in cast(list[tuple[Company, Any]], result.all()):
        add(company, Decimal(str(round(float(sim), 3))), "nombre_similar")

    if tax_id:
        result = await session.execute(select(Company).where(Company.tax_id == tax_id))
        for company in result.scalars().all():
            add(company, SCORE_NIT, "nit")

    if email:
        result = await session.execute(
            select(Company).join(Contact, Contact.company_id == Company.id)
            .where(func.lower(Contact.email) == email.lower())
        )
        for company in result.scalars().all():
            add(company, SCORE_EMAIL, "correo")

    if phone:
        result = await session.execute(
            select(Company).join(Contact, Contact.company_id == Company.id)
            .where((Contact.whatsapp_e164 == phone) | (Contact.phone == phone))
        )
        for company in result.scalars().all():
            add(company, SCORE_PHONE, "telefono")

    return sorted(matches.values(), key=lambda m: m[1], reverse=True)


async def register_for_company(
    session: AsyncSession, company: Company, *, against: list[Company] | None = None
) -> list[DuplicateCandidate]:
    """Registra candidatos de duplicado para una empresa recién creada."""
    contact = (await session.execute(
        select(Contact).where(Contact.company_id == company.id).limit(1)
    )).scalar_one_or_none()
    email = contact.email if contact else None
    phone = (contact.whatsapp_e164 or contact.phone) if contact else None

    if against is None:
        matches = await find_matches(
            session,
            normalized_name=company.normalized_name,
            legal_name=company.legal_name,
            email=email,
            phone=phone,
            tax_id=company.tax_id,
            exclude_id=company.id,
        )
    else:
        matches = []
        for existing in against:
            score = SCORE_EXACT_NAME if existing.normalized_name == company.normalized_name else Decimal("0.860")
            matches.append((existing, score, {"nombre_exacto": True}))

    candidates = []
    for existing, score, signals in matches:
        candidate = DuplicateCandidate(
            company_a=existing.id,
            company_b=company.id,
            score=score,
            signals=signals,
            status="pendiente",
        )
        session.add(candidate)
        candidates.append(candidate)
    if candidates:
        await session.flush()
    return candidates


async def resolve(
    session: AsyncSession,
    candidate: DuplicateCandidate,
    action: str,
    *,
    by_user: uuid.UUID,
    link_to_loader: uuid.UUID | None = None,
) -> str:
    """Resuelve un par: `vincular`, `distinto`, `fusionar` o `revision`."""
    if candidate.status != "pendiente":
        raise conflict("duplicate_resolved", "Este duplicado ya fue resuelto.")
    company_a = await session.get(Company, candidate.company_a)
    company_b = await session.get(Company, candidate.company_b)
    if company_a is None or company_b is None:
        raise not_found("Una de las empresas del par ya no existe.")

    if action == "vincular":
        candidate.status = "vinculado"
        if link_to_loader is not None:
            company_b.owner_executive_id = link_to_loader
    elif action == "distinto":
        candidate.status = "distinto"
    elif action == "fusionar":
        # Traslado de contactos y oportunidades a la empresa sobreviviente (A).
        for contact in (await session.execute(
            select(Contact).where(Contact.company_id == company_b.id)
        )).scalars().all():
            contact.company_id = company_a.id
        for lead in (await session.execute(
            select(Lead).where(Lead.company_id == company_b.id)
        )).scalars().all():
            lead.company_id = company_a.id
        company_b.status = "descartada"
        candidate.status = "fusionado"
    elif action == "revision":
        return "pendiente"
    else:
        raise validation_error({"action": "Acción no válida."})

    candidate.resolved_by = by_user
    candidate.resolved_at = datetime.now(UTC)
    await write_audit(
        session, action="duplicado_resuelto", entity="duplicate_candidates",
        entity_id=candidate.id, actor_user_id=by_user,
        diff={"action": action, "company_a": str(company_a.id), "company_b": str(company_b.id)},
    )
    await session.flush()
    return candidate.status
