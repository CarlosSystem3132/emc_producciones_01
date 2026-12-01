"""Fixtures de pruebas funcionales: base PostgreSQL real y cliente HTTP.

- Con `TEST_DATABASE_URL` (CI) se usa esa base directamente.
- Sin ella se arranca PostgreSQL embebido en `.pgdata-test/` (ver embedded_pg.py).
Las migraciones de Alembic se aplican antes de la primera prueba.
"""

import os
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import httpx
import pytest
from alembic import command
from alembic.config import Config as AlembicConfig

BACKEND_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    """URL de la base de pruebas; levanta/detiene el PostgreSQL embebido si hace falta."""
    url = os.environ.get("TEST_DATABASE_URL")
    if url:
        yield url
        return
    from tests.embedded_pg import EmbeddedPostgres

    pg = EmbeddedPostgres()
    pg.start()
    try:
        yield pg.url
    finally:
        pg.stop()


@pytest.fixture(scope="session")
def prepared_database(database_url: str) -> str:
    """Esquema limpio + migraciones antes de la primera prueba.

    La base de pruebas persiste entre ejecuciones (el PostgreSQL embebido se
    reutiliza); se vacía el esquema para que cada corrida sea determinista.
    """
    os.environ["DATABASE_URL"] = database_url
    from app.core.config import get_settings

    get_settings.cache_clear()
    _reset_schema(database_url)
    cfg = AlembicConfig(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    command.upgrade(cfg, "head")
    return database_url


def _reset_schema(url: str) -> None:
    """Vacía el esquema `public` (solo material de pruebas)."""
    import asyncio

    import asyncpg
    from sqlalchemy.engine import make_url

    parsed = make_url(url)

    async def _run() -> None:
        conn = await asyncpg.connect(
            host=parsed.host, port=parsed.port or 5432,
            user=parsed.username, database=parsed.database,
        )
        try:
            await conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
        finally:
            await conn.close()

    asyncio.run(_run())


@pytest.fixture(scope="session", autouse=True)
async def seeded_database(prepared_database: str) -> None:
    """Aplica las semillas una vez por sesión (las pruebas de auth usan usuarios sembrados)."""
    from app.seeds.seed import run_all

    await run_all()


@pytest.fixture()
async def client(prepared_database: str) -> AsyncIterator[httpx.AsyncClient]:
    """Cliente HTTP sobre la aplicación (sin red: transporte ASGI)."""
    from app.main import app

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client
