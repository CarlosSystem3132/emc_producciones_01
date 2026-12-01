"""Máquina de estados del stand, bloqueo atómico y liberación de bloqueos.

Reglas duras:
- Toda transición escribe `stand_events` y `audit_log` en la MISMA transacción
  (AGENTS.md regla 8).
- El bloqueo atómico es un `UPDATE` condicional (docs/02 §3): cero filas = 409.
- La corrección NO depende de n8n: un bloqueo vencido se lee como disponible
  aunque nadie lo haya liberado; el servicio de liberación solo persiste y avisa.
- Múltiples stands se procesan en orden ascendente de id (anti-interbloqueo).
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import write_audit
from app.core.errors import AppError, conflict, forbidden, validation_error
from app.models.commercial import Lead
from app.models.identity import User
from app.models.inventory import Stand, StandEvent, Zone
from app.modules.notifications.service import notify
from app.modules.outbound.service import queue_message
from app.modules.settings.service import get_setting


@dataclass
class Actor:
    """Quién ejecuta la transición (usuario con rol o sistema)."""

    kind: str = "usuario"            # usuario | sistema | agente
    user_id: uuid.UUID | None = None
    role: str | None = None          # admin | ejecutivo | presidencia

    @classmethod
    def sistema(cls) -> "Actor":
        return cls(kind="sistema")

    @classmethod
    def from_user(cls, user: User) -> "Actor":
        return cls(kind="usuario", user_id=user.id, role=user.role)


# De → A → roles permitidos (docs/04 §2). El "sistema" cubre expiraciones.
TRANSITION_RULES: dict[tuple[str, str], set[str]] = {
    ("bloqueado_temporal", "disponible"): {"sistema", "admin", "ejecutivo"},
    ("bloqueado_temporal", "reservado"): {"admin", "ejecutivo"},
    ("disponible", "reservado"): {"admin", "ejecutivo"},
    ("reservado", "vendido"): {"admin", "ejecutivo"},
    ("disponible", "vendido"): {"admin"},          # venta directa
    ("reservado", "disponible"): {"admin", "ejecutivo"},
    ("vendido", "disponible"): {"admin"},          # cancelación auditada
}
REASON_REQUIRED = {("reservado", "disponible"), ("vendido", "disponible")}

AUDIT_ACTION = {
    "bloqueado_temporal": "stand_bloqueado",
    "disponible": "stand_liberado",
    "reservado": "stand_reservado",
    "vendido": "stand_vendido",
}


async def record_transition(
    session: AsyncSession,
    stand: Stand,
    from_status: str | None,
    to_status: str,
    actor: Actor,
    *,
    reason: str = "",
    lead_id: uuid.UUID | None = None,
) -> StandEvent:
    """Aplica el nuevo estado y registra `stand_events` + `audit_log` (una transacción)."""
    stand.status = to_status
    if to_status != "bloqueado_temporal":
        # Al reservar se detiene el conteo; al liberar/vender no queda bloqueo.
        stand.hold_expires_at = None
        stand.held_by_lead_id = None
    event = StandEvent(
        stand_id=stand.id,
        from_status=from_status,
        to_status=to_status,
        actor_kind=actor.kind,
        actor_id=actor.user_id,
        lead_id=lead_id,
        reason=reason,
    )
    session.add(event)
    await write_audit(
        session,
        action=AUDIT_ACTION.get(to_status, "stand_transicion"),
        entity="stands",
        entity_id=stand.id,
        actor_user_id=actor.user_id,
        actor_kind=actor.kind,
        diff={"from": from_status, "to": to_status, "reason": reason,
              "lead_id": str(lead_id) if lead_id else None},
    )
    await session.flush()
    return event


async def transition_stand(
    session: AsyncSession,
    stand: Stand,
    to_status: str,
    actor: Actor,
    *,
    reason: str = "",
    lead_id: uuid.UUID | None = None,
) -> StandEvent:
    """Transición validada según la tabla de estados (docs/04 §2)."""
    from_status = stand.status
    allowed_roles = TRANSITION_RULES.get((from_status, to_status))
    if allowed_roles is None:
        raise conflict(
            "transition_not_allowed",
            f"No se puede pasar un stand de «{from_status}» a «{to_status}».",
        )
    actor_role = "sistema" if actor.kind == "sistema" else (actor.role or "")
    if actor_role not in allowed_roles:
        raise forbidden("Tu rol no permite esta transición de estado.")
    if (from_status, to_status) in REASON_REQUIRED and not reason.strip():
        raise validation_error({"reason": "Debes indicar el motivo."})
    return await record_transition(
        session, stand, from_status, to_status, actor, reason=reason, lead_id=lead_id
    )


async def hold_stands(
    session: AsyncSession,
    stand_ids: list[uuid.UUID],
    lead_id: uuid.UUID,
    actor: Actor | None = None,
    hold_minutes: int | None = None,
) -> list[Stand]:
    """Bloqueo temporal atómico de 1..N stands (docs/02 §3). Todo o nada.

    Si toma un bloqueo vencido, registra la expiración del titular anterior y
    deja en cola su correo N1 (una sola vez, con clave `N1:{lead}:{stand}`).
    """
    actor = actor or Actor.sistema()
    ids = sorted(set(stand_ids))
    if not ids:
        raise validation_error({"stands": "Debe elegir al menos un stand."})
    max_stands = int(await get_setting(session, "hold.max_stands", 4))
    if len(ids) > max_stands:
        raise validation_error({
            "stands": f"Máximo {max_stands} stands por solicitud."
        }, code="too_many_stands")
    if hold_minutes is None:
        hold_minutes = int(await get_setting(session, "hold.minutes", 30))

    lead = await session.get(Lead, lead_id)
    if lead is None:
        raise validation_error({"lead": "La oportunidad no existe."})

    blocked: list[Stand] = []
    for stand_id in ids:  # orden ascendente: anti-interbloqueo
        stand = await session.get(Stand, stand_id, with_for_update=True)
        if stand is None:
            raise conflict("stand_not_found", "El stand solicitado no existe.")
        if not stand.enabled:
            raise conflict("stand_disabled", f"El stand {stand.code} está inhabilitado.")

        now = datetime.now(UTC)
        prior_status = stand.status
        if stand.status == "bloqueado_temporal" and stand.hold_expires_at is not None \
                and stand.hold_expires_at <= now:
            # Toma de bloqueo vencido (docs/02 §3): expiración del titular anterior.
            previous_lead_id = stand.held_by_lead_id
            await record_transition(
                session, stand, "bloqueado_temporal", "disponible",
                Actor.sistema(), reason="expiracion", lead_id=previous_lead_id,
            )
            prior_status = "disponible"
            await _queue_n1(session, stand, previous_lead_id)

        result = await session.execute(
            update(Stand)
            .where(
                Stand.id == stand_id,
                Stand.enabled.is_(True),
                (
                    (Stand.status == "disponible")
                    | ((Stand.status == "bloqueado_temporal")
                       & (Stand.hold_expires_at <= now))
                ),
            )
            .values(
                status="bloqueado_temporal",
                hold_expires_at=now + timedelta(minutes=hold_minutes),
                held_by_lead_id=lead_id,
                updated_at=now,
            )
            .returning(Stand.id)
        )
        if result.scalar_one_or_none() is None:
            raise conflict(
                "stand_conflict",
                f"El stand {stand.code} ya no está disponible.",
                errors={"stands": stand.code},
            )
        await session.refresh(stand)
        await record_transition(
            session, stand, prior_status, "bloqueado_temporal", actor,
            reason="solicitud_web", lead_id=lead_id,
        )
        blocked.append(stand)
    return blocked


async def release_expired_holds(session: AsyncSession) -> int:
    """Persiste la liberación de los bloqueos vencidos (AF-02, sin depender de n8n).

    Por cada uno: estado → Disponible, evento de expiración, correo N1 en cola
    (idempotente) y notificación al ejecutivo. Devuelve la cantidad liberada.
    """
    now = datetime.now(UTC)
    result = await session.execute(
        select(Stand)
        .where(Stand.status == "bloqueado_temporal", Stand.hold_expires_at <= now)
        .with_for_update(skip_locked=True)
    )
    stands = list(result.scalars().all())
    for stand in stands:
        previous_lead_id = stand.held_by_lead_id
        await record_transition(
            session, stand, "bloqueado_temporal", "disponible",
            Actor.sistema(), reason="expiracion", lead_id=previous_lead_id,
        )
        await _queue_n1(session, stand, previous_lead_id)
        if previous_lead_id is not None:
            lead = await session.get(Lead, previous_lead_id)
            if lead is not None and lead.executive_id is not None:
                await notify(
                    session,
                    user_id=lead.executive_id,
                    kind="bloqueo_expirado",
                    payload={"stand": stand.code, "lead_id": str(previous_lead_id)},
                    dedup_key=f"bloqueo_expirado:{previous_lead_id}:{stand.id}",
                )
    return len(stands)


async def alert_expiring_holds(
    session: AsyncSession, lead_id: uuid.UUID, stand_ids: list[uuid.UUID]
) -> int:
    """Alerta «Stand por expirar» al ejecutivo (AF-02, `holds_timer`).

    Solo si el bloqueo sigue vigente; deduplicada por `dedup_key` para que dos
    ejecuciones concurrentes creen una sola alerta por stand.
    """
    lead = await session.get(Lead, lead_id)
    if lead is None or lead.executive_id is None:
        return 0
    now = datetime.now(UTC)
    created = 0
    for stand_id in stand_ids:
        stand = await session.get(Stand, stand_id)
        if (
            stand is None
            or stand.status != "bloqueado_temporal"
            or stand.held_by_lead_id != lead.id
            or stand.hold_expires_at is None
            or stand.hold_expires_at <= now
        ):
            continue
        notification = await notify(
            session,
            user_id=lead.executive_id,
            kind="bloqueo_por_expirar",
            payload={"stand": stand.code, "lead_id": str(lead.id)},
            dedup_key=f"por_expirar:{lead.id}:{stand.id}",
        )
        if notification is not None:
            created += 1
    return created


async def _queue_n1(
    session: AsyncSession, stand: Stand, lead_id: uuid.UUID | None
) -> None:
    """Correo de nutrición N1 al contacto del lead anterior (idempotente, AF-02)."""
    if lead_id is None:
        return
    lead = await session.get(Lead, lead_id)
    if lead is None or lead.contact_id is None:
        return
    from app.models.commercial import Contact

    contact = await session.get(Contact, lead.contact_id)
    if contact is None or not contact.email:
        return
    executive_name = ""
    if lead.executive_id is not None:
        user = await session.get(User, lead.executive_id)
        executive_name = user.full_name if user else ""
    site_url = await get_setting(session, "org.profile", {})
    url = (site_url or {}).get("sitio_url", "")
    body = (
        f"Estimado/a {contact.full_name}:\n\n"
        f"El bloqueo temporal del stand {stand.code} venció y el espacio volvió a estar "
        f"disponible. Si todavía le interesa, puede volver a seleccionarlo en {url} "
        f"o escribir a {executive_name}.\n"
    )
    await queue_message(
        session,
        kind="nutricion",
        company_id=lead.company_id,
        contact_id=contact.id,
        lead_id=lead.id,
        to_address=contact.email,
        subject="Su stand fue liberado, ¿desea retomarlo?",
        body=body,
        idempotency_key=f"N1:{lead.id}:{stand.id}",
    )


async def create_stand(
    session: AsyncSession,
    *,
    data: dict,
    actor: Actor,
) -> Stand:
    """Crea un stand (docs/03 §3.10 «Crear stand»). El precio nunca se inventa: llega del formulario."""
    code = (data.get("code") or "").strip()
    if not code:
        raise validation_error({"code": "El código es obligatorio."})
    if data["price_per_m2"] <= 0 or (data.get("area_m2") or 9) <= 0:
        raise validation_error({"price_per_m2": "El precio y el área deben ser mayores que cero."})
    zone = await session.get(Zone, data["zone_id"])
    if zone is None:
        raise validation_error({"zone_id": "La zona no existe."})
    existing = (await session.execute(
        select(Stand).where(Stand.code == code)
    )).scalar_one_or_none()
    if existing is not None:
        raise conflict("stand_exists", f"Ya existe un stand con el código {code}.")
    stand = Stand(
        code=code,
        zone_id=data["zone_id"],
        type=data["type"],
        area_m2=data.get("area_m2") or 9,
        price_per_m2=data["price_per_m2"],
        currency=data.get("currency") or "USD",
        map_ref=data.get("map_ref") or {},
        notes=data.get("notes") or "",
        status="disponible",
        enabled=True,
    )
    session.add(stand)
    await session.flush()
    await write_audit(
        session, action="stand_creado", entity="stands", entity_id=stand.id,
        actor_user_id=actor.user_id, actor_kind=actor.kind,
        diff={"code": stand.code, "price_per_m2": str(stand.price_per_m2)},
    )
    return stand


async def update_stand(
    session: AsyncSession,
    stand: Stand,
    *,
    data: dict,
    actor: Actor,
) -> Stand:
    """Edita un stand. El precio nuevo no altera lo ya ofrecido (`price_snapshot`)."""
    allowed = ("code", "zone_id", "type", "area_m2", "price_per_m2", "map_ref", "notes")
    for numeric in ("area_m2", "price_per_m2"):
        if data.get(numeric) is not None and data[numeric] <= 0:
            raise validation_error({numeric: "Debe ser mayor que cero."})
    diff: dict = {}
    for field in allowed:
        if field in data and data[field] is not None:
            previous = getattr(stand, field)
            if previous != data[field]:
                setattr(stand, field, data[field])
                diff[field] = str(data[field])
    if diff:
        await write_audit(
            session, action="stand_actualizado", entity="stands", entity_id=stand.id,
            actor_user_id=actor.user_id, actor_kind=actor.kind, diff=diff,
        )
    await session.flush()
    return stand


async def set_enabled(
    session: AsyncSession,
    stand: Stand,
    *,
    enabled: bool,
    actor: Actor,
) -> Stand:
    """Inhabilita/habilita el stand para la venta (no con reserva activa)."""
    from app.models.commercial import Reservation

    if not enabled:
        active = (await session.execute(
            select(Reservation.id).where(
                Reservation.stand_id == stand.id,
                Reservation.status.in_(("reservado", "vendido")),
            ).limit(1)
        )).scalar_one_or_none()
        if active is not None or stand.status in ("reservado", "vendido"):
            raise conflict(
                "stand_has_reservation",
                f"El stand {stand.code} tiene una reserva o venta activa.",
            )
    stand.enabled = enabled
    await write_audit(
        session, action="stand_inhabilitado" if not enabled else "stand_habilitado",
        entity="stands", entity_id=stand.id,
        actor_user_id=actor.user_id, actor_kind=actor.kind,
    )
    await session.flush()
    return stand


async def bulk_price(
    session: AsyncSession,
    stand_ids: list[uuid.UUID],
    *,
    price_per_m2: Decimal,
    actor: Actor,
    dry_run: bool = False,
) -> list[Stand]:
    """Ajuste masivo del precio por m² (con vista previa si `dry_run`)."""
    if price_per_m2 <= 0:
        raise validation_error({"price_per_m2": "El precio debe ser mayor que cero."})
    stands: list[Stand] = []
    for stand_id in sorted(set(stand_ids), key=str):
        stand = await session.get(Stand, stand_id)
        if stand is None:
            raise conflict("stand_not_found", "Uno de los stands no existe.")
        stands.append(stand)
    if dry_run:
        return stands
    for stand in stands:
        stand.price_per_m2 = price_per_m2
    await write_audit(
        session, action="stand_precio_masivo", entity="stands",
        actor_user_id=actor.user_id, actor_kind=actor.kind,
        diff={"stands": [s.code for s in stands], "price_per_m2": str(price_per_m2)},
    )
    await session.flush()
    return stands


async def assert_transition_possible(from_status: str, to_status: str) -> None:
    """Valida una transición sin ejecutarla (para previews y formularios)."""
    if (from_status, to_status) not in TRANSITION_RULES:
        raise AppError(
            409, "transition_not_allowed",
            "Transición no permitida",
            f"No se puede pasar un stand de «{from_status}» a «{to_status}».",
        )
