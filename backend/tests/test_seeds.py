"""Pruebas de las semillas idempotentes (AGENTS.md: semillas de la Fase 0)."""

from decimal import Decimal

from sqlalchemy import func, select

from app.core.db import session_scope
from app.models.commercial import Company, Rubro
from app.models.identity import Event, OrganizationSetting, User
from app.models.inventory import Package, Stand, Zone
from app.seeds.seed import run_all

# Empresas de ejemplo de las semillas (las demás las crean las pruebas).
SEEDED_COMPANIES = [
    "Constructora Andes Verde S.R.L.",
    "Urbanizaciones Valle Sereno S.A.",
    "Distribuidora Ferro Sur Ltda.",
    "Tecnología Domótica Inti S.R.L.",
    "Marmolería Imperial S.A.",
]


async def test_seeds_idempotentes():
    primera = await run_all()
    segunda = await run_all()
    assert segunda == primera, "Una segunda ejecución no debe duplicar ni alterar datos"

    async with session_scope() as session:
        seeded_emails = [
            "admin@emc.example", "presidencia@emc.example",
            *[f"ejecutivo{i}@emc.example" for i in range(1, 5)],
        ]
        counts = {
            "zonas": (await session.execute(select(func.count()).select_from(Zone))).scalar(),
            "stands": (await session.execute(select(func.count()).select_from(Stand))).scalar(),
            "paquetes": (await session.execute(select(func.count()).select_from(Package))).scalar(),
            "rubros": (await session.execute(select(func.count()).select_from(Rubro))).scalar(),
            # Solo los usuarios sembrados (otras pruebas crean usuarios de prueba).
            "usuarios": (await session.execute(
                select(func.count()).select_from(User).where(User.email.in_(seeded_emails))
            )).scalar(),
            # Solo las empresas de ejemplo (otras pruebas crean empresas).
            "empresas": (await session.execute(
                select(func.count()).select_from(Company)
                .where(Company.legal_name.in_(SEEDED_COMPANIES))
            )).scalar(),
        }
    assert counts == {"zonas": 4, "stands": 52, "paquetes": 3,
                      "rubros": 26, "usuarios": 6, "empresas": 5}


async def test_las_semillas_no_pisan_el_estado_de_los_stands():
    """Re-ejecutar las semillas sincroniza el catálogo, no la máquina de estados."""
    await run_all()
    async with session_scope() as session:
        stand = (await session.execute(
            select(Stand).where(Stand.code == "01")
        )).scalar_one()
        stand.status = "vendido"
        stand.enabled = False
    await run_all()
    async with session_scope() as session:
        stand = (await session.execute(
            select(Stand).where(Stand.code == "01")
        )).scalar_one()
        assert stand.status == "vendido"
        assert stand.enabled is False


async def test_distribucion_de_stands():
    """docs/01 §5: 36 interiores y 16 exteriores; zonas Este, Oeste, Norte, Sur."""
    async with session_scope() as session:
        result = await session.execute(
            select(Stand.type, func.count()).group_by(Stand.type)
        )
        por_tipo = dict(result.all())
        result = await session.execute(
            select(Zone.name, func.count()).join(Stand, Stand.zone_id == Zone.id).group_by(Zone.name)
        )
        por_zona = dict(result.all())
        codes = (await session.execute(select(Stand.code).order_by(Stand.code))).scalars().all()
    assert por_tipo == {"interior": 36, "exterior": 16}
    assert sum(por_zona.values()) == 52
    assert set(por_zona) == {"este", "oeste", "norte", "sur"}
    assert codes[0] == "01" and codes[-1] == "52" and len(codes) == 52


async def test_paquetes_regla_de_precio():
    """docs/04 §1.8: el paquete incluye sus stands (stands_count) y reemplaza su precio."""
    async with session_scope() as session:
        result = await session.execute(select(Package).order_by(Package.sort_order))
        packages = result.scalars().all()
    assert [(p.name, p.stands_count, p.price) for p in packages] == [
        ("Oro", 1, Decimal("2500.00")),
        ("Platino", 2, Decimal("4500.00")),
        ("Diamante", 4, Decimal("7500.00")),
    ]
    assert all(p.applies_to == "ambos" and p.active for p in packages)
    assert all(isinstance(p.benefits, list) and p.benefits for p in packages)


async def test_ajustes_y_evento():
    """Claves de organization_settings (docs/04 §1.1) y evento configurado."""
    async with session_scope() as session:
        keys = (await session.execute(select(OrganizationSetting.key))).scalars().all()
        hold = await session.get(OrganizationSetting, "hold.minutes")
        approval = await session.get(OrganizationSetting, "documents.approval")
        event = (await session.execute(select(Event))).scalars().first()
        price = await session.get(OrganizationSetting, "pricing.base_per_m2")
    for expected in ("org.profile", "hold.minutes", "hold.max_stands",
                     "alerts.new_lead_hours", "pricing.currency", "pricing.base_per_m2",
                     "documents.approval", "legal.texts", "discount.exec_max_pct"):
        assert expected in keys
    assert hold.value == 30
    assert approval.value["contrato"] == "siempre"
    assert price.value == 98
    assert event is not None and event.event_date is not None
