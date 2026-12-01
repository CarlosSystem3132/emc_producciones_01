"""Preguntas frecuentes del chat público (AF-09, capa 1).

Búsqueda de texto completo en español sobre `faq_items` más palabras clave;
sin LLM. El agente con IA llega en la Fase 4 y solo podrá usar esta misma
información aprobada (AGENTS.md regla 3).
"""

import uuid
from typing import Any, cast

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import not_found
from app.models.communication import FaqItem


async def search(session: AsyncSession, message: str) -> FaqItem | None:
    """Mejor coincidencia activa para el mensaje (None si no hay respuesta)."""
    text = (message or "").strip()
    if not text:
        return None

    query = func.plainto_tsquery("spanish", text)
    result = await session.execute(
        select(FaqItem, func.ts_rank(FaqItem.search, query).label("rank"))
        .where(FaqItem.active.is_(True), FaqItem.search.op("@@")(query))
        .order_by(func.ts_rank(FaqItem.search, query).desc())
        .limit(1)
    )
    row = result.first()
    if row is not None:
        return cast(FaqItem, row[0])

    lowered = text.lower()
    result = await session.execute(select(FaqItem).where(FaqItem.active.is_(True)))
    best: FaqItem | None = None
    best_score = 0
    for item in result.scalars().all():
        # Gana la coincidencia con más palabras clave (no la primera fila).
        score = sum(1 for k in (item.keywords or []) if k and k.lower() in lowered)
        if score > best_score:
            best, best_score = item, score
    return best


async def get_or_404(session: AsyncSession, item_id: uuid.UUID) -> FaqItem:
    item = await session.get(FaqItem, item_id)
    if item is None:
        raise not_found("La pregunta frecuente no existe.")
    return item


async def create_item(session: AsyncSession, data: dict[str, Any]) -> FaqItem:
    item = FaqItem(
        question=data["question"].strip(),
        answer=data["answer"].strip(),
        keywords=[k.strip() for k in data.get("keywords") or [] if k.strip()],
        language=data.get("language") or "es",
        active=bool(data.get("active", True)),
    )
    session.add(item)
    await session.flush()
    return item


async def update_item(session: AsyncSession, item: FaqItem, data: dict[str, Any]) -> FaqItem:
    if "question" in data and data["question"] is not None:
        item.question = data["question"].strip()
    if "answer" in data and data["answer"] is not None:
        item.answer = data["answer"].strip()
    if "keywords" in data and data["keywords"] is not None:
        item.keywords = [k.strip() for k in data["keywords"] if k.strip()]
    if "language" in data and data["language"] is not None:
        item.language = data["language"]
    if "active" in data and data["active"] is not None:
        item.active = bool(data["active"])
    await session.flush()
    return item
