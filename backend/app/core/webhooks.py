"""Webhooks mínimos de la API hacia n8n (docs/02 §1.2, docs/04 §6.6).

Solo identificadores, con la cabecera `X-Webhook-Secret`. Son atajos de baja
latencia, nunca la fuente de verdad: si un webhook se pierde, la siguiente
ejecución programada de n8n recoge el trabajo desde la base.

Regla dura (AGENTS.md regla 4): la API no corre trabajos en segundo plano;
estos avisos son «fire-and-forget» de una sola llamada HTTP sin reintentos.
"""

import asyncio
import logging
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

WEBHOOK_TIMEOUT_SECONDS = 3.0


async def send_webhook(event: str, payload: dict[str, Any]) -> None:
    """Envía un evento a n8n. No-op si `N8N_WEBHOOK_BASE_URL` no está configurada."""
    settings = get_settings()
    if not settings.n8n_webhook_base_url:
        return
    url = f"{settings.n8n_webhook_base_url.rstrip('/')}/{event}"
    headers = {"X-Webhook-Secret": settings.n8n_webhook_secret}
    try:
        async with httpx.AsyncClient(timeout=WEBHOOK_TIMEOUT_SECONDS) as client:
            await client.post(url, json=payload, headers=headers)
    except httpx.HTTPError as exc:  # mejor esfuerzo: el barrido programado cubre la pérdida
        logger.warning("webhook %s no entregado: %s", event, exc)


def fire_webhook(event: str, payload: dict[str, Any]) -> None:
    """Dispara el webhook sin esperar la respuesta (fire-and-forget)."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:  # fuera de un loop (scripts): no se envía
        return
    task = loop.create_task(send_webhook(event, payload))
    # Consumir la excepción del task para no dejar warnings en el event loop.
    task.add_done_callback(lambda t: t.exception() if not t.cancelled() else None)
