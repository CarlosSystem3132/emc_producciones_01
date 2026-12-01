"""Límite de tasa en memoria para los endpoints públicos (docs/04 §6.1, AF-09).

La API corre en una sola instancia (Render Free): una ventana deslizante en
memoria es suficiente. Si algún día hay varias instancias, esto pasa a la base
o a Cloudflare (decisión documentada en `backend/README.md`).
"""

import time

from app.core.errors import AppError

_buckets: dict[str, list[float]] = {}


def check_rate(key: str, *, limit: int, window_seconds: int) -> None:
    """429 si `key` supera `limit` eventos en la ventana (se limpia al pasar)."""
    now = time.monotonic()
    hits = [t for t in _buckets.get(key, []) if now - t < window_seconds]
    if len(hits) >= limit:
        _buckets[key] = hits
        raise AppError(
            429, "rate_limited", "Demasiadas solicitudes",
            "Demasiados intentos, vuelve a intentar en unos minutos.",
        )
    hits.append(now)
    _buckets[key] = hits


def reset() -> None:
    """Vacía las ventanas (solo pruebas)."""
    _buckets.clear()
