"""Semillas idempotentes del entorno de desarrollo (AGENTS.md: Fase 0).

Uso:  python -m app.seeds.seed

Carga datos VERIFICABLES del repositorio:
- 52 stands desde docs/data/stands-52.json (derivado del plano del frontend).
- Paquetes, tarifas y datos del evento desde el frontend publicado y los docs.
- Rubros desde frontend/src/components/RubrosDirectory.tsx.
Los usuarios y las 5 empresas son de EJEMPLO (datos ficticios de desarrollo).
Antes de producción el administrador registra los datos reales en Configuración.
"""

import asyncio
import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import Result, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.core.config import get_settings
from app.core.db import session_scope
from app.models.commercial import Company, Contact, Rubro
from app.models.communication import FaqItem
from app.models.documents import Layout, Template, TemplateVersion
from app.models.identity import Event, ExecutiveProfile, OrganizationSetting, SenderAccount, User
from app.models.inventory import Package, Stand, Zone

REPO_ROOT = Path(__file__).resolve().parents[3]
STANDS_JSON = REPO_ROOT / "docs" / "data" / "stands-52.json"

# Credenciales de DESARROLLO (documentadas en backend/README.md; el usuario las cambia).
DEV_PASSWORDS = {
    "admin": "Admin#Emc2027",
    "ejecutivo": "Ejec#Emc2027",
    "presidencia": "Presi#Emc2027",
}

RUBROS: list[str] = [
    "Maquinaria pesada", "Pintura", "Materiales eléctricos", "Cerámica",
    "Estantería industrial", "Tableros melamínicos", "Carpintería", "Cerrajería",
    "Aluminio", "Decoración de interior", "Paisajismo", "Domótica", "Seguridad",
    "Cemento", "Ladrillo", "Estuco", "Fierro", "Pegamentos", "Vidrio",
    "Techos / Calaminas", "Pisos", "Equipamiento de cocina",
    "Baños / Sanitarios / Grifería", "Marcos de ventana",
    "Urbanizaciones e Inmobiliarias", "Otro",
]

PACKAGES: list[dict[str, Any]] = [
    {
        "name": "Oro", "price": "2500", "stands_count": 1, "sort_order": 1,
        "desc": "Para empresas que buscan una presencia destacada en pabellón.",
        "benefits": [
            "Stand de 9 m² en ubicación preferencial",
            "Logo en material gráfico y redes oficiales",
            "Menciones durante el evento",
            "3 credenciales para expositores",
        ],
    },
    {
        "name": "Platino", "price": "4500", "stands_count": 2, "sort_order": 2,
        "desc": "Máxima visibilidad y ubicación estratégica en accesos principales.",
        "benefits": [
            "Stand de 18 m² en esquina o acceso norte",
            "Logo destacado en pórtico principal",
            "Entrevista y cobertura en medios aliados",
            "6 credenciales + pases VIP para clientes",
            "Espacio en el ciclo de conferencias",
        ],
    },
    {
        "name": "Diamante", "price": "7500", "stands_count": 4, "sort_order": 3,
        "desc": "Copatrocinio oficial con presencia en todas las plataformas y sedes.",
        "benefits": [
            "Isla central de 36 m² con diseño libre",
            "Presencia en medios nacionales e internacionales",
            "Participación en la Rueda de Negocios VIP",
            "10 credenciales + pases ilimitados",
            "Presencia en las ediciones de Santa Cruz y Miami",
        ],
    },
]

SETTINGS_SEED: dict[str, Any] = {
    "org.profile": {
        "razon_social": "EMC Producciones",
        "nit": "",  # el administrador registra el NIT en Configuración (docs/01 §5)
        "correo_envio": "expoinmobiliariayconstruccion@gmail.com",
        "contacto": "",
        "direccion": "C. Carlos Winner #1058, Zona Villa Copacabana, La Paz, Bolivia",
        "telefono": "+591 2 2101468",
        "whatsapp": "+59168166068",
        "sitio_url": "https://www.expoinmobiliariayconstruccion.com/",
        "datos_legales": [
            {"campo": "Florida LLC ID", "valor": "L25000035460"},
            {"campo": "Sede Cono Sur", "valor": "Asunción, Paraguay"},
        ],
    },
    "org.legal_fields": [],
    "hold.minutes": 30,
    "hold.max_stands": 4,
    "alerts.reserved_inactive_days": 7,
    "alerts.new_lead_hours": 4,
    "business.hours": {"dias": "lun-sab", "inicio": "08:00", "fin": "20:00"},
    "business.timezone": "America/La_Paz",
    "automation.window": {"dias": "lun-sab", "inicio": "08:00", "fin": "20:00"},
    "chat.limits": {"ip_mensajes": 20, "ip_minutos": 10, "conversacion_mensajes": None},
    "discount.exec_max_pct": 0,
    "outreach.defaults": {
        "lote_min": 8, "lote_max": 12,
        "intervalo_min": 20, "intervalo_max": 40,
        "ventana": {"dias": "lun-sab", "inicio": "08:30", "fin": "18:00"},
        "followup_dias": [5, 7],
    },
    "legal.texts": {
        "leyenda_constancia": (
            "Esta solicitud está sujeta a validación y confirmación por parte del "
            "ejecutivo asignado; no constituye una venta confirmada."
        ),
        "frase_baja": "Si no desea recibir más información, responda con la palabra NO ENVIAR.",
        "aviso_datos": "",  # el administrador carga el texto legal de tratamiento de datos
    },
    "pricing.currency": "USD",
    "pricing.base_per_m2": 98,
    "pricing.payment_terms": "",       # el administrador completa la forma de pago
    "pricing.proposal_validity": "",   # el administrador completa la vigencia
    "stand.basic_benefits": [],        # lista estándar editable por el administrador
    "documents.approval": {
        "constancia": "no", "propuesta": "si",
        "invitacion_comercial": "no", "contrato": "siempre",
    },
}

EVENT_SEED: dict[str, Any] = {
    "name": "Expo Inmobiliaria y Construcción EMC El Alto 2027",
    "venue": "Polideportivo Héroes de Octubre, El Alto, La Paz - Bolivia",
    "goals": {"ocupacion_stands": 52, "fecha_fin": "2027-04-23"},
}

# Preguntas frecuentes del chat (AF-09). Respuestas derivadas de los datos
# verificables del evento y del sitio; el administrador las edita y amplía.
FAQ_SEED: list[dict[str, Any]] = [
    {
        "question": "¿Cuáles son los paquetes y sus precios?",
        "answer": (
            "Tenemos tres paquetes: Oro a $us 2.500 (1 stand de 9 m²), Platino a "
            "$us 4.500 (2 stands) y Diamante a $us 7.500 (4 stands). Cada paquete "
            "incluye sus stands y beneficios de visibilidad."
        ),
        "keywords": ["paquete", "precio", "precios", "oro", "platino", "diamante", "costo", "cuánto"],
    },
    {
        "question": "¿Cuándo y dónde es la expo?",
        "answer": (
            "La Expo Inmobiliaria y Construcción EMC El Alto 2027 se realiza del 21 al "
            "23 de abril de 2027 en el Polideportivo Héroes de Octubre, El Alto, La Paz - Bolivia."
        ),
        "keywords": ["fecha", "cuándo", "dónde", "lugar", "evento", "abril"],
    },
    {
        "question": "¿Cómo reservo un stand?",
        "answer": (
            "Elige tus stands en el plano y completa el formulario de solicitud. Recibirás "
            "una constancia con tu código y un ejecutivo se comunicará contigo. El bloqueo "
            "temporal dura 30 minutos mientras confirmas tu participación."
        ),
        "keywords": ["reservar", "reserva", "solicitud", "bloqueo", "formulario", "constancia"],
    },
    {
        "question": "¿Cuáles son las dimensiones del stand?",
        "answer": "Cada stand mide 3×3 metros (9 m²). Hay stands interiores en el Pabellón Central y exteriores para maquinaria pesada.",
        "keywords": ["dimensión", "tamaño", "metros", "área", "medida", "m2"],
    },
    {
        "question": "¿Puedo elegir más de un stand?",
        "answer": "Sí, puedes solicitar hasta 4 stands en una misma solicitud; el paquete Diamante incluye 4 stands.",
        "keywords": ["varios", "más de un", "cuatro", "4 stands", "cantidad"],
    },
    {
        "question": "¿Cómo hablo con un ejecutivo?",
        "answer": (
            "Puedes usar el botón de WhatsApp de esta página o dejar tus datos en el chat; "
            "te asignaremos un ejecutivo que te contactará."
        ),
        "keywords": ["whatsapp", "contacto", "ejecutivo", "hablar", "teléfono", "comunicarme"],
    },
]

# Cuenta de envío de desarrollo (la SMTP vive SOLO en n8n, AGENTS.md regla 4).
SENDER_SEED: dict[str, Any] = {
    "email": "expoinmobiliariayconstruccion@gmail.com",
    "status": "activa",
    "daily_cap": 200,
    "n8n_credential": "smtp-emc",
}

CONSTANCIA_BODY: list[dict[str, Any]] = [
    {
        "id": "aviso",
        "tipo": "texto",
        "contenido": (
            "Esta solicitud está sujeta a validación y confirmación por parte del "
            "ejecutivo asignado; no constituye una venta confirmada."
        ),
        "locked": True,
    },
]

CONSTANCIA_VARIABLES: list[str] = [
    "documento.codigo", "documento.fecha_emision", "documento.validez_hasta",
    "empresa.razon_social", "empresa.nit", "contacto.nombre", "contacto.cargo",
    "contacto.correo", "contacto.whatsapp", "bloqueo.minutos", "bloqueo.validez_hasta",
    "ejecutivo.nombre", "ejecutivo.cargo", "ejecutivo.whatsapp", "ejecutivo.correo",
    "evento.nombre", "evento.fecha_larga", "remitente.razon_social",
]

USERS_SEED: list[dict[str, Any]] = [
    {"email": "admin@emc.example", "full_name": "Administrador EMC", "role": "admin"},
    {"email": "ejecutivo1@emc.example", "full_name": "Ejecutivo de Ventas 1", "role": "ejecutivo",
     "whatsapp": "+59170000001"},
    {"email": "ejecutivo2@emc.example", "full_name": "Ejecutivo de Ventas 2", "role": "ejecutivo",
     "whatsapp": "+59170000002"},
    {"email": "ejecutivo3@emc.example", "full_name": "Ejecutivo de Ventas 3", "role": "ejecutivo",
     "whatsapp": "+59170000003"},
    {"email": "ejecutivo4@emc.example", "full_name": "Ejecutivo de Ventas 4", "role": "ejecutivo",
     "whatsapp": "+59170000004"},
    {"email": "presidencia@emc.example", "full_name": "Presidencia", "role": "presidencia"},
]

# Empresas de EJEMPLO (ficticias, dominio .example): sirven para probar el flujo comercial.
COMPANIES_SEED: list[dict[str, Any]] = [
    {
        "legal_name": "Constructora Andes Verde S.R.L.", "rubro": "Cemento",
        "country": "Bolivia", "department": "La Paz", "city": "La Paz",
        "contact": {"full_name": "Marco Quispe", "position": "Gerente Comercial",
                    "email": "marco.quispe@andesverde.example", "whatsapp": "+59171000001"},
    },
    {
        "legal_name": "Urbanizaciones Valle Sereno S.A.", "rubro": "Urbanizaciones e Inmobiliarias",
        "country": "Bolivia", "department": "Santa Cruz", "city": "Santa Cruz de la Sierra",
        "contact": {"full_name": "Lucía Peña", "position": "Directora de Proyectos",
                    "email": "lucia.pena@vallesereno.example", "whatsapp": "+59171000002"},
    },
    {
        "legal_name": "Distribuidora Ferro Sur Ltda.", "rubro": "Fierro",
        "country": "Bolivia", "department": "Cochabamba", "city": "Cochabamba",
        "contact": {"full_name": "Jorge Villarroel", "position": "Jefe de Ventas",
                    "email": "jorge.villarroel@ferrosur.example", "whatsapp": "+59171000003"},
    },
    {
        "legal_name": "Tecnología Domótica Inti S.R.L.", "rubro": "Domótica",
        "country": "Bolivia", "department": "La Paz", "city": "El Alto",
        "contact": {"full_name": "Ana Laura Mamani", "position": "CEO",
                    "email": "ana.mamani@intidomotica.example", "whatsapp": "+59171000004"},
    },
    {
        "legal_name": "Marmolería Imperial S.A.", "rubro": "Pisos",
        "country": "Bolivia", "department": "La Paz", "city": "La Paz",
        "contact": {"full_name": "Rodrigo Salazar", "position": "Gerente General",
                    "email": "rodrigo.salazar@imperialmarmol.example", "whatsapp": "+59171000005"},
    },
]


# --- Utilidades idempotentes -------------------------------------------------

async def upsert_by(
    session: AsyncSession, model: type, key_field: str, key_value: Any, values: dict[str, Any],
    *, create_only: dict[str, Any] | None = None,
) -> Any:
    """Busca por clave natural; si no existe crea la fila. Devuelve la instancia.

    `create_only` se aplica solo al crear (por ejemplo el estado de un stand:
    las transiciones las gobierna la máquina de estados y su auditoría, nunca
    una re-ejecución de semillas).
    """
    result: Result[Any] = await session.execute(select(model).where(getattr(model, key_field) == key_value))
    row = result.scalar_one_or_none()
    if row is None:
        row = model(**{key_field: key_value}, **values, **(create_only or {}))
        session.add(row)
    else:
        for field, value in values.items():
            setattr(row, field, value)
    await session.flush()
    return row


def normalize_name(name: str) -> str:
    """Normalización básica de razón social (la completa llega en la Fase 1 con `unaccent`)."""
    return " ".join(name.lower().split())


# --- Semillas por dominio ----------------------------------------------------

async def seed_zones(session: AsyncSession) -> dict[str, Zone]:
    zones = {}
    for name in ("este", "oeste", "norte", "sur"):
        zones[name] = await upsert_by(session, Zone, "name", name, {})
    return zones


async def seed_stands(session: AsyncSession, zones: dict[str, Zone]) -> int:
    data = json.loads(STANDS_JSON.read_text(encoding="utf-8"))
    count = 0
    for item in data["stands"]:
        await upsert_by(
            session, Stand, "code", item["code"],
            {
                "zone_id": zones[item["zone"]].id,
                "type": item["type"],
                "area_m2": Decimal(str(item["area_m2"])),
                "price_per_m2": Decimal(str(item["price_per_m2"])),
                "currency": "USD",
                "map_ref": item.get("map_ref", {}),
                "notes": item.get("notes", ""),
            },
            # El estado es de la máquina de estados (reserva, venta, bloqueo con
            # stand_events + audit_log): las semillas NO lo tocan. Solo se fija
            # al crear el stand. Los stands «site_reserved» del plano se
            # registran con venta directa (Fase 1).
            create_only={"status": "disponible", "enabled": True},
        )
        count += 1
    return count


async def seed_packages(session: AsyncSession) -> int:
    for pkg in PACKAGES:
        await upsert_by(
            session, Package, "name", pkg["name"],
            {
                "price": Decimal(pkg["price"]),
                "currency": "USD",
                "benefits": [f"{pkg['desc']}"] + pkg["benefits"],
                "applies_to": "ambos",
                "active": True,
                "sort_order": pkg["sort_order"],
                "stands_count": pkg["stands_count"],
            },
        )
    return len(PACKAGES)


async def seed_rubros(session: AsyncSession) -> int:
    for priority, name in enumerate(RUBROS, start=1):
        await upsert_by(session, Rubro, "name", name, {"priority": priority, "active": True})
    return len(RUBROS)


async def seed_settings(session: AsyncSession) -> int:
    for key, value in SETTINGS_SEED.items():
        await upsert_by(session, OrganizationSetting, "key", key, {"value": value})
    return len(SETTINGS_SEED)


async def seed_event(session: AsyncSession) -> None:
    result = await session.execute(select(Event))
    event = result.scalars().first()
    if event is None:
        event = Event(
            name=EVENT_SEED["name"],
            event_date=date(2027, 4, 21),
            venue=EVENT_SEED["venue"],
            goals=EVENT_SEED["goals"],
        )
        session.add(event)
    else:
        event.name = EVENT_SEED["name"]
        event.event_date = date(2027, 4, 21)
        event.venue = EVENT_SEED["venue"]
        event.goals = EVENT_SEED["goals"]
    await session.flush()


async def seed_users(session: AsyncSession) -> int:
    settings = get_settings()
    if settings.is_production:
        # En producción los usuarios los crea el administrador (docs/03 §3.1).
        return 0
    count = 0
    for spec in USERS_SEED:
        role = spec["role"]
        result = await session.execute(select(User).where(User.email == spec["email"]))
        user = result.scalar_one_or_none()
        if user is None:
            user = User(
                email=spec["email"],
                password_hash=security.hash_password(DEV_PASSWORDS[role]),
                full_name=spec["full_name"],
                role=role,
                status="activo",
                must_change_password=True,
            )
            session.add(user)
            await session.flush()
        else:
            user.full_name = spec["full_name"]
            user.role = role
        if role == "ejecutivo":
            profile = await session.get(ExecutiveProfile, user.id)
            if profile is None:
                session.add(ExecutiveProfile(
                    user_id=user.id,
                    display_name=spec["full_name"],
                    job_title="Ejecutivo de Ventas",
                    whatsapp_e164=spec["whatsapp"],
                    accepts_assignments=True,
                ))
        count += 1
    return count


async def seed_companies(session: AsyncSession) -> int:
    settings = get_settings()
    if settings.is_production:
        return 0
    count = 0
    for spec in COMPANIES_SEED:
        company = await upsert_by(
            session, Company, "normalized_name", normalize_name(spec["legal_name"]),
            {
                "legal_name": spec["legal_name"],
                "country": spec["country"],
                "department": spec["department"],
                "city": spec["city"],
                "origin": "carga_admin",
                "status": "prospecto",
                "contact_status": "con_contacto",
            },
        )
        rubro_result = await session.execute(select(Rubro).where(Rubro.name == spec["rubro"]))
        rubro = rubro_result.scalar_one_or_none()
        if rubro is not None and company.rubro_id is None:
            company.rubro_id = rubro.id
        contact_spec = spec["contact"]
        existing = await session.execute(
            select(Contact).where(
                Contact.company_id == company.id, Contact.email == contact_spec["email"]
            )
        )
        if existing.scalar_one_or_none() is None:
            session.add(Contact(
                company_id=company.id,
                full_name=contact_spec["full_name"],
                position=contact_spec["position"],
                email=contact_spec["email"],
                whatsapp_e164=contact_spec["whatsapp"],
                is_primary=True,
            ))
        count += 1
    await session.flush()
    return count


async def seed_documents(session: AsyncSession) -> dict[str, int]:
    """Layout EXPOINCO y plantilla de la constancia (docs/03 §6.2, Fase 2)."""
    await upsert_by(session, Layout, "name", "expoinco", {"theme": {"pagina": "letter"}, "version": 1})

    template = (await session.execute(
        select(Template).where(Template.kind == "constancia", Template.is_default.is_(True))
    )).scalars().first()
    if template is None:
        template = Template(
            kind="constancia",
            name="Constancia de solicitud de reserva",
            channel="pdf",
            layout_ref="expoinco",
            is_default=True,
            status="activa",
        )
        session.add(template)
        await session.flush()
    if template.current_version_id is None:
        version = TemplateVersion(
            template_id=template.id,
            version=1,
            subject="Recibimos su solicitud {{ documento.codigo }} — {{ evento.nombre }}",
            body=CONSTANCIA_BODY,
            variables_used=CONSTANCIA_VARIABLES,
        )
        session.add(version)
        await session.flush()
        template.current_version_id = version.id
        template.status = "activa"
    return {"layouts": 1, "plantillas": 1}


async def seed_faq(session: AsyncSession) -> int:
    """Preguntas frecuentes del chat (AF-09); idempotente por pregunta."""
    count = 0
    for spec in FAQ_SEED:
        await upsert_by(
            session, FaqItem, "question", spec["question"],
            {"answer": spec["answer"], "keywords": spec["keywords"],
             "language": "es", "active": True},
        )
        count += 1
    return count


async def seed_senders(session: AsyncSession) -> int:
    """Cuenta de envío (la credencial SMTP vive solo en n8n)."""
    await upsert_by(
        session, SenderAccount, "email", SENDER_SEED["email"],
        {"status": SENDER_SEED["status"], "daily_cap": SENDER_SEED["daily_cap"],
         "n8n_credential": SENDER_SEED["n8n_credential"]},
    )
    return 1


async def run_all() -> dict[str, int]:
    """Ejecuta todas las semillas en una sola transacción. Idempotente."""
    async with session_scope() as session:
        zones = await seed_zones(session)
        summary = {
            "zonas": len(zones),
            "stands": await seed_stands(session, zones),
            "paquetes": await seed_packages(session),
            "rubros": await seed_rubros(session),
            "ajustes": await seed_settings(session),
            "usuarios": await seed_users(session),
            "empresas_ejemplo": await seed_companies(session),
            "preguntas_frecuentes": await seed_faq(session),
            "cuentas_envio": await seed_senders(session),
        }
        await seed_event(session)
        summary["eventos"] = 1
        summary.update(await seed_documents(session))
    return summary


def main() -> None:
    summary = asyncio.run(run_all())
    print("Semillas aplicadas (idempotentes):")
    for key, value in summary.items():
        print(f"  {key}: {value}")


if __name__ == "__main__":
    main()
