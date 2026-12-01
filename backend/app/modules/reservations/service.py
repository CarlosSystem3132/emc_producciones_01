"""Reservas y ventas: máquina de estados aplicada + venta directa (AF-13).

Un stand no puede tener dos reservas activas (índice único parcial). La venta
directa es solo para el administrador y procesa los stands en orden ascendente
de id con operación condicional; si uno no está disponible, no se registra nada.
"""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import write_audit
from app.core.errors import conflict, forbidden, not_found, validation_error
from app.models.commercial import Company, DuplicateCandidate, Lead, LeadItem, Reservation
from app.models.identity import User
from app.models.inventory import Package, Stand
from app.modules.companies import service as companies_service
from app.modules.leads import service as leads_service
from app.modules.pricing import service as pricing_service
from app.modules.pricing.service import SolicitudItem
from app.modules.stands.service import Actor, record_transition, transition_stand


def _require_owns_lead(user: User, lead: Lead) -> None:
    """El ejecutivo solo opera sobre su cartera (docs/04 §5)."""
    if user.role != "admin" and lead.executive_id != user.id:
        raise forbidden("Esta oportunidad pertenece a otro ejecutivo.")


async def reserve_stand(
    session: AsyncSession,
    *,
    stand_id: uuid.UUID,
    lead_id: uuid.UUID,
    user: User,
) -> Reservation:
    """Reserva un stand para una oportunidad propia (AF-13 «Reservar»)."""
    lead = await session.get(Lead, lead_id)
    if lead is None:
        raise not_found("La oportunidad no existe.")
    _require_owns_lead(user, lead)
    stand = await session.get(Stand, stand_id, with_for_update=True)
    if stand is None:
        raise not_found("El stand no existe.")

    actor = Actor.from_user(user)
    if stand.status == "bloqueado_temporal":
        if stand.held_by_lead_id != lead_id:
            raise conflict("stand_held_by_other",
                           "El stand está bloqueado por otra solicitud.")
    elif stand.status != "disponible":
        raise conflict("stand_unavailable", f"El stand {stand.code} no está disponible.")

    await transition_stand(session, stand, "reservado", actor,
                           reason="reserva_ejecutivo", lead_id=lead_id)

    item = (await session.execute(
        select(LeadItem).where(LeadItem.lead_id == lead_id, LeadItem.stand_id == stand_id)
    )).scalars().first()
    snapshot = dict(item.price_snapshot) if item else {}
    expected_total = None
    if item is not None:
        applied = Decimal(snapshot.get("applied_price") or "0")
        expected_total = applied - (applied * item.discount_pct / Decimal("100"))

    reservation = Reservation(
        lead_id=lead_id,
        stand_id=stand_id,
        package_id=item.package_id if item else None,
        executive_id=lead.executive_id or user.id,
        status="reservado",
        total_amount=expected_total,
        currency=snapshot.get("currency", "USD"),
        price_snapshot=snapshot,
    )
    session.add(reservation)
    if lead.stage not in ("vendido", "descartado"):
        await leads_service.set_stage(session, lead, "reservado", actor_user_id=user.id)
    await leads_service.add_activity(
        session, lead, type="nota", summary=f"Stand {stand.code} reservado.",
        user_id=user.id,
    )
    await session.flush()
    return reservation


async def sell(
    session: AsyncSession,
    *,
    reservation_id: uuid.UUID,
    user: User,
    total_amount: Decimal | None = None,
    manual_reason: str = "",
    advance_amount: Decimal | None = None,
    proof_key: str | None = None,
    contract_key: str | None = None,
    notes: str = "",
) -> Reservation:
    """Confirma la venta de una reserva (AF-13 «Vender»)."""
    reservation = await session.get(Reservation, reservation_id, with_for_update=True)
    if reservation is None or reservation.status != "reservado":
        raise conflict("reservation_not_active", "La reserva no está activa.")
    lead = await session.get(Lead, reservation.lead_id)
    if lead is None:
        raise not_found("La oportunidad no existe.")
    _require_owns_lead(user, lead)
    stand = await session.get(Stand, reservation.stand_id, with_for_update=True)
    if stand is None:
        raise not_found("El stand no existe.")

    expected = reservation.total_amount or Decimal("0")
    if total_amount is None:
        total_amount = expected
    elif total_amount != expected and not manual_reason.strip():
        raise validation_error({
            "total_amount": "El monto difiere del calculado; indica el motivo."
        })
    if advance_amount and advance_amount > 0 and not proof_key:
        raise validation_error({
            "proof_key": "Con anticipo pagado se requiere el comprobante de pago."
        })

    await transition_stand(
        session, stand, "vendido", Actor.from_user(user),
        reason="venta", lead_id=reservation.lead_id,
    )
    reservation.status = "vendido"
    reservation.sold_at = datetime.now(UTC)
    reservation.total_amount = total_amount
    reservation.advance_amount = advance_amount
    reservation.proof_key = proof_key
    reservation.contract_key = contract_key
    reservation.notes = notes

    # Etapa Vendido solo cuando TODOS los stands de la oportunidad están vendidos.
    pendientes = (await session.execute(
        select(Reservation).where(
            Reservation.lead_id == reservation.lead_id, Reservation.status != "vendido"
        )
    )).scalars().all()
    if not pendientes:
        await leads_service.set_stage(session, lead, "vendido", actor_user_id=user.id)
    await leads_service.add_activity(
        session, lead, type="nota",
        summary=f"Venta registrada del stand {stand.code} por {total_amount}.",
        user_id=user.id,
    )
    await write_audit(
        session, action="venta_registrada", entity="reservations", entity_id=reservation.id,
        actor_user_id=user.id,
        diff={"stand": stand.code, "total": str(total_amount),
              "anticipo": str(advance_amount or 0)},
    )
    await session.flush()
    return reservation


async def release(
    session: AsyncSession,
    *,
    reservation_id: uuid.UUID,
    user: User,
    reason: str,
    lead_target_stage: str = "descartado",
) -> None:
    """Libera un stand reservado: reserva cancelada y lead a etapa elegida (AF-13)."""
    if not reason.strip():
        raise validation_error({"reason": "Debes indicar el motivo."})
    reservation = await session.get(Reservation, reservation_id, with_for_update=True)
    if reservation is None or reservation.status != "reservado":
        raise conflict("reservation_not_active", "La reserva no está activa.")
    lead = await session.get(Lead, reservation.lead_id)
    if lead is None:
        raise not_found("La oportunidad no existe.")
    _require_owns_lead(user, lead)
    stand = await session.get(Stand, reservation.stand_id, with_for_update=True)
    if stand is None:
        raise not_found("El stand no existe.")

    await transition_stand(
        session, stand, "disponible", Actor.from_user(user),
        reason=reason, lead_id=reservation.lead_id,
    )
    reservation.status = "cancelado"
    await leads_service.set_stage(
        session, lead, lead_target_stage, actor_user_id=user.id, reason=reason,
    )
    await leads_service.add_activity(
        session, lead, type="nota", summary=f"Stand {stand.code} liberado: {reason}",
        user_id=user.id,
    )


async def release_lead_reservations(
    session: AsyncSession, lead: Lead, *, actor: Actor, reason: str
) -> int:
    """Cancela las reservas activas de un lead (al descartar la oportunidad)."""
    result = await session.execute(
        select(Reservation).where(
            Reservation.lead_id == lead.id, Reservation.status == "reservado"
        ).with_for_update()
    )
    count = 0
    for reservation in result.scalars().all():
        stand = await session.get(Stand, reservation.stand_id, with_for_update=True)
        if stand is None:
            continue
        await record_transition(
            session, stand, stand.status, "disponible", actor,
            reason=reason, lead_id=lead.id,
        )
        reservation.status = "cancelado"
        count += 1
    return count


async def cancel_sale(
    session: AsyncSession,
    *,
    reservation_id: uuid.UUID,
    user: User,
    reason: str,
    lead_target_stage: str = "negociacion",
) -> None:
    """Cancela una venta (solo administrador, con motivo; docs/04 §2)."""
    if user.role != "admin":
        raise forbidden("Solo el administrador puede cancelar una venta.")
    if not reason.strip():
        raise validation_error({"reason": "Debes indicar el motivo."})
    reservation = await session.get(Reservation, reservation_id, with_for_update=True)
    if reservation is None or reservation.status != "vendido":
        raise conflict("reservation_not_sold", "La reserva no está vendida.")
    lead = await session.get(Lead, reservation.lead_id)
    if lead is None:
        raise not_found("La oportunidad no existe.")
    stand = await session.get(Stand, reservation.stand_id, with_for_update=True)
    if stand is None:
        raise not_found("El stand no existe.")

    await transition_stand(
        session, stand, "disponible", Actor.from_user(user),
        reason=reason, lead_id=reservation.lead_id,
    )
    reservation.status = "cancelado"
    await leads_service.set_stage(
        session, lead, lead_target_stage, actor_user_id=user.id, reason=reason,
    )
    await leads_service.add_activity(
        session, lead, type="nota", summary=f"Venta cancelada del stand {stand.code}: {reason}",
        user_id=user.id,
    )


async def direct_sale(
    session: AsyncSession,
    *,
    user: User,
    payload: dict,
) -> dict:
    """Venta directa del administrador (AF-13): todo o nada, auditado.

    `payload`: company (existente o datos nuevos), contact opcional, stands
    [{stand_id, package_id?}], executive_id, total_amount opcional + motivo,
    advance_amount, sale_date, proof_key, contract_key, notes.
    """
    if user.role != "admin":
        raise forbidden("Solo el administrador registra ventas directas.")

    company_data = payload["company"]
    if company_data.get("id"):
        company = await session.get(Company, uuid.UUID(str(company_data["id"])))
        if company is None:
            raise not_found("La empresa no existe.")
        duplicates: list[DuplicateCandidate] = []
    else:
        company, duplicates = await companies_service.create_company(
            session,
            {
                "legal_name": company_data.get("legal_name"),
                "rubro_id": company_data.get("rubro_id"),
                "country": company_data.get("country"),
                "department": company_data.get("department"),
                "city": company_data.get("city"),
                "tax_id": company_data.get("tax_id"),
                "contact": payload.get("contact") or {},
            },
            origin="carga_admin",
            created_by=user.id,
        )

    executive_id = uuid.UUID(str(payload["executive_id"]))
    executive = await session.get(User, executive_id)
    if executive is None or executive.role != "ejecutivo":
        raise validation_error({"executive_id": "El ejecutivo no es válido."})

    stand_specs = sorted(payload["stands"], key=lambda s: str(s["stand_id"]))
    items: list[SolicitudItem] = []
    stands: list[Stand] = []
    for spec in stand_specs:
        stand = await session.get(Stand, uuid.UUID(str(spec["stand_id"])), with_for_update=True)
        if stand is None:
            raise not_found(f"El stand {spec['stand_id']} no existe.")
        if not stand.enabled or stand.status != "disponible":
            raise conflict("stand_unavailable",
                           f"El stand {stand.code} no está disponible.",
                           errors={"stands": stand.code})
        package = None
        if spec.get("package_id"):
            package = await session.get(Package, uuid.UUID(str(spec["package_id"])))
            if package is None or not package.active:
                raise validation_error({"package_id": "El paquete no está activo."})
        items.append(SolicitudItem(stand=stand, package=package))
        stands.append(stand)

    calculo = pricing_service.calcular(items)
    expected_total = calculo.total
    total_amount = payload.get("total_amount")
    if total_amount is not None:
        total_amount = Decimal(str(total_amount))
        if total_amount != expected_total and not (payload.get("manual_reason") or "").strip():
            raise validation_error({
                "total_amount": "El monto difiere del calculado; indica el motivo."
            })
    else:
        total_amount = expected_total

    lead = await leads_service.create_lead(
        session,
        company_id=company.id,
        contact_id=None,
        executive_id=executive_id,
        origin="carga_admin",
        stage="vendido",
        message="Venta directa registrada por el administrador.",
    )
    now = datetime.now(UTC)
    # Cada stand se empareja con SU línea de precio por id (no por posición):
    # `calculo.lineas` viene ordenado por código y `stands` por id.
    lineas_por_stand = {linea.stand.id: linea for linea in calculo.lineas}
    for stand in stands:
        linea = lineas_por_stand[stand.id]
        # Toma condicional del stand (patrón atómico de docs/02 §3): sin este
        # UPDATE, dos ventas directas simultáneas podrían vender el mismo stand.
        result = await session.execute(
            update(Stand)
            .where(Stand.id == stand.id, Stand.status == "disponible", Stand.enabled.is_(True))
            .values(status="vendido", hold_expires_at=None, held_by_lead_id=None,
                    updated_at=now)
            .returning(Stand.id)
        )
        if result.scalar_one_or_none() is None:
            raise conflict("stand_unavailable",
                           f"El stand {stand.code} dejó de estar disponible.",
                           errors={"stands": stand.code})
        await session.refresh(stand)
        await record_transition(
            session, stand, "disponible", "vendido", Actor.from_user(user),
            reason="venta_directa", lead_id=lead.id,
        )
        session.add(LeadItem(
            lead_id=lead.id,
            stand_id=stand.id,
            package_id=linea.package_id,
            package_group_id=linea.package_group_id,
            price_snapshot=linea.price_snapshot,
            discount_pct=linea.discount_pct,
            discount_reason=linea.discount_reason,
        ))
        session.add(Reservation(
            lead_id=lead.id,
            stand_id=stand.id,
            package_id=linea.package_id,
            executive_id=executive_id,
            status="vendido",
            reserved_at=now,
            sold_at=payload.get("sale_date") or now,
            total_amount=linea.total,
            advance_amount=Decimal(str(payload["advance_amount"]))
            if payload.get("advance_amount") is not None else None,
            currency=linea.price_snapshot.get("currency", "USD"),
            proof_key=payload.get("proof_key"),
            contract_key=payload.get("contract_key"),
            price_snapshot=linea.price_snapshot,
            notes=payload.get("notes") or "",
        ))

    await leads_service.add_activity(
        session, lead, type="nota", summary="Venta directa registrada.",
        user_id=user.id, system=True,
    )
    await write_audit(
        session, action="venta_directa_registrada", entity="reservations", entity_id=lead.id,
        actor_user_id=user.id,
        diff={"stands": [s.code for s in stands], "total": str(total_amount),
              "empresa": company.legal_name, "ejecutivo": str(executive_id)},
    )
    await session.flush()
    return {
        "lead_id": str(lead.id),
        "lead_code": lead.code,
        "company_id": str(company.id),
        "total": str(total_amount),
        "stands": [s.code for s in stands],
        "duplicates": [str(c.id) for c in duplicates],
    }
