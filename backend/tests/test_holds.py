"""Bloqueo atómico y liberación de bloqueos — criterio de salida de la Fase 1:
«10 intentos simultáneos sobre un stand dan 1 éxito» (docs/09 §1).

Cubre docs/02 §3: UPDATE condicional, toma de bloqueo vencido con expiración
persistida, y liberación sin depender de n8n.
"""

import asyncio
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update

from app.core.db import session_scope
from app.core.errors import AppError
from app.models.communication import OutboundMessage
from app.models.identity import User
from app.models.inventory import Stand, StandEvent
from app.modules.stands.service import hold_stands, release_expired_holds
from tests.helpers import (
    create_company,
    create_executive,
    create_lead,
    free_stand,
    stand_status,
)


async def _try_hold(stand_id: uuid.UUID, lead_id: uuid.UUID) -> list:
    async with session_scope() as session:
        return await hold_stands(session, [stand_id], lead_id)


async def _expire(stand_id: uuid.UUID) -> None:
    """Fuerza el vencimiento del bloqueo (escenario «n8n detenido»)."""
    async with session_scope() as session:
        await session.execute(
            update(Stand)
            .where(Stand.id == stand_id)
            .values(hold_expires_at=datetime.now(UTC) - timedelta(minutes=1))
        )


async def test_diez_intentos_simultaneos_un_solo_exito(prepared_database):
    """Criterio de salida Fase 1: 10 intentos concurrentes → exactamente 1 éxito."""
    stand_id, _code, _price = await free_stand()
    lead_ids = []
    for _ in range(10):
        company_id = await create_company()
        lead_ids.append(await create_lead(company_id))

    results = await asyncio.gather(
        *[_try_hold(stand_id, lead_id) for lead_id in lead_ids],
        return_exceptions=True,
    )
    successes = [r for r in results if not isinstance(r, Exception)]
    failures = [r for r in results if isinstance(r, Exception)]

    assert len(successes) == 1
    assert len(failures) == 9
    for failure in failures:
        assert isinstance(failure, AppError)
        assert failure.status == 409
        assert failure.code == "stand_conflict"

    status, held_by, expires = await stand_status(stand_id)
    assert status == "bloqueado_temporal"
    assert held_by in lead_ids
    assert expires is not None


async def test_bloqueo_duplicado_secuencial_rechaza(prepared_database):
    stand_id, _code, _price = await free_stand()
    lead_a = await create_lead(await create_company())
    lead_b = await create_lead(await create_company())

    await _try_hold(stand_id, lead_a)
    try:
        await _try_hold(stand_id, lead_b)
    except AppError as exc:
        assert exc.status == 409
        assert exc.code == "stand_conflict"
    else:
        raise AssertionError("El segundo bloqueo debió fallar.")

    status, held_by, _expires = await stand_status(stand_id)
    assert status == "bloqueado_temporal"
    assert held_by == lead_a


async def test_liberacion_persistida_sin_n8n(prepared_database):
    """La corrección NO depende de n8n: el vencimiento se libera y se avisa (AF-02)."""
    stand_id, _code, _price = await free_stand()
    company_id = await create_company(
        contact={"full_name": "Cliente N1", "email": "n1@ejemplo.com"}
    )
    lead_id = await create_lead(company_id)
    await _try_hold(stand_id, lead_id)
    await _expire(stand_id)

    async with session_scope() as session:
        released = await release_expired_holds(session)
    assert released == 1

    status, held_by, expires = await stand_status(stand_id)
    assert status == "disponible"
    assert held_by is None
    assert expires is None

    async with session_scope() as session:
        message = (await session.execute(
            select(OutboundMessage).where(
                OutboundMessage.idempotency_key == f"N1:{lead_id}:{stand_id}"
            )
        )).scalar_one_or_none()
        assert message is not None
        assert message.status == "en_cola"

        # El evento de expiración queda en la historia del stand.
        events = (await session.execute(
            select(StandEvent).where(
                StandEvent.stand_id == stand_id, StandEvent.reason == "expiracion"
            )
        )).scalars().all()
        assert len(events) == 1


async def test_toma_de_bloqueo_vencido_registra_expiracion(prepared_database):
    """Al tomar un bloqueo vencido se expira al titular anterior y se encola su N1."""
    stand_id, _code, _price = await free_stand()
    company_a = await create_company(
        contact={"full_name": "Cliente previo", "email": "previo@ejemplo.com"}
    )
    lead_a = await create_lead(company_a)
    lead_b = await create_lead(await create_company())

    await _try_hold(stand_id, lead_a)
    await _expire(stand_id)
    await _try_hold(stand_id, lead_b)

    status, held_by, _expires = await stand_status(stand_id)
    assert status == "bloqueado_temporal"
    assert held_by == lead_b

    async with session_scope() as session:
        events = (await session.execute(
            select(StandEvent).where(
                StandEvent.stand_id == stand_id, StandEvent.reason == "expiracion"
            )
        )).scalars().all()
        assert any(e.lead_id == lead_a for e in events)
        message = (await session.execute(
            select(OutboundMessage).where(
                OutboundMessage.idempotency_key == f"N1:{lead_a}:{stand_id}"
            )
        )).scalar_one_or_none()
        assert message is not None


async def test_reserva_detiene_el_conteo(prepared_database):
    """Al reservar se pone `hold_expires_at = NULL` (docs/02 §3)."""
    from app.modules.reservations.service import reserve_stand

    email = await create_executive()
    async with session_scope() as session:
        executive = (await session.execute(
            select(User).where(User.email == email)
        )).scalar_one()

    stand_id, _code, _price = await free_stand()
    company_id = await create_company(owner_id=executive.id)
    lead_id = await create_lead(company_id, executive_id=executive.id)
    await _try_hold(stand_id, lead_id)

    async with session_scope() as session:
        user = await session.get(User, executive.id)
        assert user is not None
        reservation = await reserve_stand(
            session, stand_id=stand_id, lead_id=lead_id, user=user
        )
        assert reservation.status == "reservado"

    status, held_by, expires = await stand_status(stand_id)
    assert status == "reservado"
    assert held_by is None
    assert expires is None
