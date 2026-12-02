"""Agregaciones de los dashboards (docs/03 §3.1 «Inicio» y §5 «Presidencia»).

Una sola lógica para ambos paneles: ocupación, meta, ventas, embudo, leads
nuevos, carga por ejecutivo y gráficos. Solo lectura sobre la base.
"""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.commercial import Activity, Company, Lead, Reservation, Rubro
from app.models.communication import Notification
from app.models.identity import Event, ExecutiveProfile, User
from app.models.inventory import Package, Stand, Zone
from app.modules.assignment.service import OPEN_STAGES


async def occupancy(session: AsyncSession) -> dict[str, Any]:
    """Ocupación sobre el total de stands, por estado, zona y tipo (§3.1)."""
    total = int((await session.execute(
        select(func.count()).select_from(Stand)
    )).scalar() or 0)
    por_estado_rows = (await session.execute(
        select(Stand.status, func.count()).group_by(Stand.status)
    )).all()
    por_estado = {str(status): int(count) for status, count in por_estado_rows}

    zona_rows = (await session.execute(
        select(Zone.name, Stand.status, func.count())
        .join(Stand, Stand.zone_id == Zone.id)
        .group_by(Zone.name, Stand.status)
    )).all()
    por_zona_map: dict[str, dict[str, Any]] = {}
    for zone_name, status, count in zona_rows:
        entry = por_zona_map.setdefault(zone_name, {"zona": zone_name, "total": 0})
        entry["total"] += int(count)
        entry[str(status)] = int(count)

    tipo_rows = (await session.execute(
        select(Stand.type, Stand.status, func.count())
        .group_by(Stand.type, Stand.status)
    )).all()
    por_tipo_map: dict[str, dict[str, Any]] = {}
    for stand_type, status, count in tipo_rows:
        entry = por_tipo_map.setdefault(stand_type, {"tipo": stand_type, "total": 0})
        entry["total"] += int(count)
        entry[str(status)] = int(count)

    ocupados = por_estado.get("reservado", 0) + por_estado.get("vendido", 0)
    return {
        "total": total,
        "por_estado": por_estado,
        "porcentaje_ocupado": round(ocupados * 100 / total, 1) if total else 0.0,
        "avance_meta": round(ocupados * 100 / total, 1) if total else 0.0,
        "por_zona": sorted(por_zona_map.values(), key=lambda e: e["zona"]),
        "por_tipo": sorted(por_tipo_map.values(), key=lambda e: e["tipo"]),
    }


async def sales(session: AsyncSession) -> dict[str, Any]:
    """Ventas registradas y anticipos (§3.1 «Ventas»)."""
    row = (await session.execute(
        select(
            func.coalesce(func.sum(Reservation.total_amount), 0),
            func.coalesce(func.sum(Reservation.advance_amount), 0),
        ).where(Reservation.status == "vendido")
    )).one()
    return {
        "monto_vendido": float(Decimal(str(row[0]))),
        "anticipos": float(Decimal(str(row[1]))),
    }


async def sales_breakdown(session: AsyncSession) -> dict[str, Any]:
    """Ventas por paquete y por rubro + proyección lineal al evento (§5 «Ventas»).

    Los desgloses suman el mismo `monto_vendido` (cada fila de reserva aporta
    su `total_amount`). La proyección es lineal simple desde la primera venta
    registrada hasta la fecha del evento.
    """
    by_package_rows = (await session.execute(
        select(
            func.coalesce(Package.name, "Solo stand"),
            func.count(Reservation.id),
            func.coalesce(func.sum(Reservation.total_amount), 0),
        )
        .outerjoin(Package, Package.id == Reservation.package_id)
        .where(Reservation.status == "vendido")
        .group_by(Package.name)
        .order_by(func.sum(Reservation.total_amount).desc())
    )).all()
    por_paquete = [
        {"paquete": str(name), "ventas": int(count), "monto": float(Decimal(str(total)))}
        for name, count, total in by_package_rows
    ]

    by_rubro_rows = (await session.execute(
        select(
            Rubro.name,
            func.count(Reservation.id),
            func.coalesce(func.sum(Reservation.total_amount), 0),
        )
        .join(Lead, Lead.id == Reservation.lead_id)
        .join(Company, Company.id == Lead.company_id)
        .outerjoin(Rubro, Rubro.id == Company.rubro_id)
        .where(Reservation.status == "vendido")
        .group_by(Rubro.name)
        .order_by(func.sum(Reservation.total_amount).desc())
    )).all()
    por_rubro = [
        {"rubro": str(name) if name is not None else "Sin rubro",
         "ventas": int(count), "monto": float(Decimal(str(total)))}
        for name, count, total in by_rubro_rows
    ]

    # Proyección lineal simple hasta la fecha del evento.
    proyeccion: dict[str, Any] = {"monto_proyectado": None, "fecha_evento": None}
    event = (await session.execute(select(Event))).scalars().first()
    fecha_fin: date | None = None
    if event is not None:
        fecha_fin = event.goals.get("fecha_fin") or event.event_date
        if isinstance(fecha_fin, str):
            fecha_fin = date.fromisoformat(fecha_fin)
        proyeccion["fecha_evento"] = fecha_fin.isoformat() if fecha_fin else None
    first_sold = (await session.execute(
        select(func.min(Reservation.sold_at)).where(Reservation.status == "vendido")
    )).scalar()
    today = datetime.now(UTC).date()
    if fecha_fin and first_sold is not None and fecha_fin > today:
        elapsed = max(1, (today - first_sold.date()).days)
        remaining = (fecha_fin - today).days
        sold_total = float(Decimal(str((await session.execute(
            select(func.coalesce(func.sum(Reservation.total_amount), 0)).where(
                Reservation.status == "vendido"
            )
        )).scalar() or 0)))
        pace = sold_total / elapsed
        proyeccion["monto_proyectado"] = round(sold_total + pace * remaining, 2)
        proyeccion["ritmo_diario"] = round(pace, 2)

    return {"por_paquete": por_paquete, "por_rubro": por_rubro, "proyeccion": proyeccion}


async def funnel(session: AsyncSession) -> dict[str, int]:
    """Oportunidades por etapa (embudo)."""
    rows = (await session.execute(
        select(Lead.stage, func.count()).group_by(Lead.stage)
    )).all()
    return {str(stage): int(count) for stage, count in rows}


async def new_leads(session: AsyncSession) -> dict[str, int]:
    """Leads nuevos hoy y en la semana; sin primer contacto (§3.1)."""
    now = datetime.now(UTC)
    start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    start_of_week = start_of_day - timedelta(days=start_of_day.weekday())

    async def count(*conditions: Any) -> int:
        stmt = select(func.count()).select_from(Lead).where(*conditions)
        return int((await session.execute(stmt)).scalar() or 0)

    return {
        "hoy": await count(Lead.created_at >= start_of_day),
        "semana": await count(Lead.created_at >= start_of_week),
        "sin_primer_contacto": await count(
            Lead.first_contact_at.is_(None), Lead.stage != "descartado"
        ),
    }


async def load_by_executive(session: AsyncSession) -> list[dict[str, Any]]:
    """Carga abierta, ventas y monto por ejecutivo (carga y ranking)."""
    result = await session.execute(
        select(User, ExecutiveProfile)
        .join(ExecutiveProfile, ExecutiveProfile.user_id == User.id)
        .where(User.role == "ejecutivo")
        .order_by(User.full_name)
    )
    rows: list[dict[str, Any]] = []
    for user, profile in result.all():
        abiertas = int((await session.execute(
            select(func.count()).select_from(Lead).where(
                Lead.executive_id == user.id, Lead.stage.in_(OPEN_STAGES)
            )
        )).scalar() or 0)
        sold_row = (await session.execute(
            select(func.count(), func.coalesce(func.sum(Reservation.total_amount), 0))
            .where(Reservation.executive_id == user.id, Reservation.status == "vendido")
        )).one()
        ultima = (await session.execute(
            select(func.max(Lead.last_activity_at)).where(Lead.executive_id == user.id)
        )).scalar()
        rows.append({
            "user_id": str(user.id),
            "full_name": user.full_name,
            "abiertas": abiertas,
            "ventas": int(sold_row[0]),
            "monto_vendido": float(Decimal(str(sold_row[1]))),
            "meta": float(profile.sales_goal) if profile.sales_goal is not None else None,
            "ultima_actividad": ultima.isoformat() if ultima else None,
            "accepts_assignments": profile.accepts_assignments,
        })
    return rows


async def leads_by_rubro(session: AsyncSession) -> list[dict[str, Any]]:
    """Leads por rubro de la empresa (para el gráfico de §3.1)."""
    rows = (await session.execute(
        select(Rubro.name, func.count())
        .join(Company, Company.rubro_id == Rubro.id)
        .join(Lead, Lead.company_id == Company.id)
        .group_by(Rubro.name)
        .order_by(func.count().desc())
        .limit(8)
    )).all()
    return [{"rubro": str(name), "leads": int(count)} for name, count in rows]


async def leads_by_country(session: AsyncSession) -> list[dict[str, Any]]:
    """Leads por país de la empresa (para el gráfico de §3.1)."""
    rows = (await session.execute(
        select(Company.country, func.count())
        .join(Lead, Lead.company_id == Company.id)
        .group_by(Company.country)
        .order_by(func.count().desc())
        .limit(8)
    )).all()
    return [{"pais": str(country), "leads": int(count)} for country, count in rows]


async def admin_dashboard(
    session: AsyncSession, *, user: User
) -> dict[str, Any]:
    """Contenido de «Inicio» del administrador (docs/03 §3.1)."""
    unread = int((await session.execute(
        select(func.count()).select_from(Notification).where(
            Notification.user_id == user.id, Notification.read_at.is_(None)
        )
    )).scalar() or 0)
    return {
        "ocupacion": await occupancy(session),
        "ventas": await sales(session),
        "embudo": await funnel(session),
        "leads_nuevos": await new_leads(session),
        "carga_por_ejecutivo": await load_by_executive(session),
        "alertas": {"sin_leer": unread},
        "graficos": {
            "leads_por_rubro": await leads_by_rubro(session),
            "leads_por_pais": await leads_by_country(session),
        },
    }


async def presidencia_dashboard(session: AsyncSession) -> dict[str, Any]:
    """«Inicio» de Presidencia: solo lectura (docs/03 §5)."""
    ranking = sorted(
        await load_by_executive(session),
        key=lambda e: (e["monto_vendido"], e["ventas"]),
        reverse=True,
    )
    return {
        "ocupacion": await occupancy(session),
        "ventas": await sales(session),
        "ventas_detalle": await sales_breakdown(session),
        "embudo": await funnel(session),
        "leads_nuevos": await new_leads(session),
        "ranking_ejecutivos": ranking,
    }


async def exec_reports(
    session: AsyncSession,
    *,
    user: User,
    desde: datetime | None = None,
    hasta: datetime | None = None,
) -> dict[str, Any]:
    """«Mis reportes» (docs/03 §4.10): solo la cartera propia, con filtros de fecha.

    `desde`/`hasta` se aplican sobre la marca propia de cada métrica (creación
    del lead, actividad, venta). La ocupación general es solo lectura y no se
    filtra por fecha.
    """

    def in_range(column: Any) -> list[Any]:
        conditions: list[Any] = []
        if desde is not None:
            conditions.append(column >= desde)
        if hasta is not None:
            conditions.append(column <= hasta)
        return conditions

    # Oportunidades propias por etapa.
    stage_rows = (await session.execute(
        select(Lead.stage, func.count())
        .where(Lead.executive_id == user.id, *in_range(Lead.created_at))
        .group_by(Lead.stage)
    )).all()
    oportunidades_por_etapa = {str(stage): int(count) for stage, count in stage_rows}

    # Actividad propia: total y por día.
    activity_rows = (await session.execute(
        select(func.date(Activity.occurred_at), func.count())
        .where(Activity.user_id == user.id, *in_range(Activity.occurred_at))
        .group_by(func.date(Activity.occurred_at))
        .order_by(func.date(Activity.occurred_at))
    )).all()
    por_dia: list[dict[str, Any]] = [
        {"dia": str(day), "total": int(count)} for day, count in activity_rows
    ]
    actividad = {
        "total": sum(row["total"] for row in por_dia),
        "por_dia": por_dia,
    }

    # Ventas propias del rango (por fecha de venta).
    sold = (await session.execute(
        select(
            func.count(),
            func.coalesce(func.sum(Reservation.total_amount), 0),
            func.coalesce(func.sum(Reservation.advance_amount), 0),
        ).where(
            Reservation.executive_id == user.id,
            Reservation.status == "vendido",
            *in_range(Reservation.sold_at),
        )
    )).one()
    ventas = {
        "cantidad": int(sold[0]),
        "monto": float(Decimal(str(sold[1]))),
        "anticipos": float(Decimal(str(sold[2]))),
    }

    # Progreso frente a la meta (acumulado, sin filtro de fecha).
    profile = await session.get(ExecutiveProfile, user.id)
    meta = float(profile.sales_goal) if profile and profile.sales_goal is not None else None
    total_vendido = float(Decimal(str((await session.execute(
        select(func.coalesce(func.sum(Reservation.total_amount), 0)).where(
            Reservation.executive_id == user.id, Reservation.status == "vendido"
        )
    )).scalar() or 0)))
    progreso = {
        "meta": meta,
        "vendido": total_vendido,
        "porcentaje": round(total_vendido * 100 / meta, 1) if meta else None,
    }

    return {
        "ocupacion": await occupancy(session),
        "oportunidades_por_etapa": oportunidades_por_etapa,
        "actividad": actividad,
        "ventas": ventas,
        "progreso": progreso,
    }
