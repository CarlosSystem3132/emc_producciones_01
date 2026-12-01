"""Verificación de Cloudflare Turnstile para los formularios públicos (docs/04 §8).

Sin `TURNSTILE_SECRET` (desarrollo y pruebas) la verificación se omite; en
producción es obligatoria (`docs/08`).
"""

import httpx

from app.core.config import get_settings

SITEVERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


async def verify_turnstile(token: str | None, remote_ip: str | None = None) -> bool:
    """True si el control es válido (o si Turnstile no está configurado)."""
    secret = get_settings().turnstile_secret
    if not secret:
        return True
    if not token:
        return False
    data = {"secret": secret, "response": token}
    if remote_ip:
        data["remoteip"] = remote_ip
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.post(SITEVERIFY_URL, data=data)
            body = response.json()
    except (httpx.HTTPError, ValueError):
        return False
    return bool(body.get("success"))
