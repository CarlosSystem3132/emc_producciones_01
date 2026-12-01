"""Utilidades comunes de las pruebas funcionales."""

import uuid
from decimal import Decimal

from sqlalchemy import select

from app.core import security
from app.core.config import get_settings
from app.core.db import session_scope
from app.models.identity import User
from app.models.inventory import Stand

DEFAULT_PASSWORD = "Prueba#Emc2027"


def refresh_cookie_from(response) -> str | None:
    """Extrae el valor de la cookie de refresco de la respuesta (None si se borró)."""
    name = get_settings().refresh_cookie_name
    for header in response.headers.get_list("set-cookie"):
        if header.startswith(f"{name}="):
            value = header.split(";", 1)[0].split("=", 1)[1]
            return value or None
    return None


async def create_user(
    email: str | None = None,
    *,
    password: str = DEFAULT_PASSWORD,
    role: str = "ejecutivo",
    status: str = "activo",
    must_change_password: bool = False,
) -> str:
    """Crea un usuario de prueba directamente en la base. Devuelve su correo."""
    email = email or f"test-{uuid.uuid4().hex[:12]}@emc.example"
    async with session_scope() as session:
        session.add(User(
            email=email,
            password_hash=security.hash_password(password),
            full_name="Usuario de prueba",
            role=role,
            status=status,
            must_change_password=must_change_password,
        ))
    return email


async def login(client, email: str, password: str = DEFAULT_PASSWORD):
    return await client.post("/v1/auth/login", json={"email": email, "password": password})


# --- Datos comerciales de prueba ------------------------------------------

async def create_executive(email: str | None = None, *, whatsapp: str = "+59170000001") -> str:
    """Crea un ejecutivo con perfil (WhatsApp válido). Devuelve su correo."""
    from app.modules.users import service as users_service

    email = email or f"ejec-{uuid.uuid4().hex[:10]}@emc.example"
    async with session_scope() as session:
        await users_service.create_user(
            session,
            email=email,
            full_name="Ejecutivo de prueba",
            role="ejecutivo",
            password=DEFAULT_PASSWORD,
            profile={"whatsapp_e164": whatsapp},
        )
    return email


async def create_company(*, owner_id: uuid.UUID | None = None,
                         legal_name: str | None = None,
                         contact: dict | None = None,
                         detect_duplicates: bool = False) -> uuid.UUID:
    """Crea una empresa de prueba directamente por servicio."""
    from app.modules.companies import service as companies_service

    async with session_scope() as session:
        company, _candidates = await companies_service.create_company(
            session,
            {
                "legal_name": legal_name or f"Empresa prueba {uuid.uuid4().hex[:10]}",
                "country": "Bolivia",
                "contact": contact or {},
            },
            origin="carga_admin",
            owner_executive_id=owner_id,
            detect_duplicates=detect_duplicates,
        )
        return company.id


async def create_lead(company_id: uuid.UUID, *, executive_id: uuid.UUID | None = None,
                      stage: str = "nuevo", with_contact: bool = True) -> uuid.UUID:
    """Crea una oportunidad de prueba (con el contacto principal si existe)."""
    from app.models.commercial import Contact
    from app.modules.leads import service as leads_service

    async with session_scope() as session:
        contact_id = None
        if with_contact:
            contact = (await session.execute(
                select(Contact).where(
                    Contact.company_id == company_id, Contact.is_primary.is_(True)
                )
            )).scalars().first()
            contact_id = contact.id if contact else None
        lead = await leads_service.create_lead(
            session, company_id=company_id, contact_id=contact_id,
            origin="carga_admin", executive_id=executive_id, stage=stage,
        )
        return lead.id


async def free_stand() -> tuple[uuid.UUID, str, Decimal]:
    """Devuelve (id, código, precio por m²) de un stand disponible sin reserva."""
    async with session_scope() as session:
        stand = (await session.execute(
            select(Stand)
            .where(Stand.status == "disponible", Stand.enabled.is_(True))
            .order_by(Stand.code)
        )).scalars().first()
        assert stand is not None, "No hay stands disponibles en las semillas."
        return stand.id, stand.code, stand.price_per_m2


async def stand_status(stand_id: uuid.UUID) -> tuple[str, uuid.UUID | None, object]:
    """(estado, lead del bloqueo, expiración) del stand."""
    async with session_scope() as session:
        stand = await session.get(Stand, stand_id)
        assert stand is not None
        return stand.status, stand.held_by_lead_id, stand.hold_expires_at
