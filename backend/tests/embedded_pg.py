"""PostgreSQL 16 real embebido para pruebas locales (sin Docker).

Usa los binarios de `backend/.pg-build` (incluyen las extensiones contrib
`citext`, `pg_trgm` y `unaccent`). Ver backend/README.md → «Pruebas».

En CI se define `TEST_DATABASE_URL` (servicio postgres:16) y este módulo no se usa.
"""

import shutil
import socket
import subprocess
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
PG_BIN = BACKEND_DIR / ".pg-build" / "bin"
PGDATA = BACKEND_DIR / ".pgdata-test"
LOG_FILE = PGDATA / "server.log"
DATABASE_NAME = "emc_test"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class EmbeddedPostgres:
    """Gestiona un postgreSQL local de pruebas (initdb + pg_ctl)."""

    def __init__(self) -> None:
        if not (PG_BIN / "initdb").exists():
            raise RuntimeError(
                f"No se encontró PostgreSQL embebido en {PG_BIN}. "
                "Ejecuta backend/scripts/setup-dev-pg.sh (ver backend/README.md → Pruebas)."
            )
        self.port = _free_port()
        self.host = "127.0.0.1"

    @property
    def url(self) -> str:
        return f"postgresql+asyncpg://postgres@{self.host}:{self.port}/{DATABASE_NAME}"

    def start(self) -> None:
        if not (PGDATA / "PG_VERSION").exists():
            PGDATA.mkdir(parents=True, exist_ok=True)
            self._run("initdb", "-U", "postgres", "-A", "trust", "-E", "UTF8", "-D", str(PGDATA))
        if (PGDATA / "postmaster.pid").exists():
            # Instancia huérfana de una ejecución interrumpida: se detiene antes de arrancar.
            self.stop()
        self._run(
            "pg_ctl", "start", "-D", str(PGDATA), "-w", "-t", "60",
            "-l", str(LOG_FILE),
            "-o", f"-p {self.port} -k {PGDATA} -c listen_addresses={self.host}",
        )
        self._create_database()

    def _create_database(self) -> None:
        """Crea la base de pruebas (el bundle no incluye clientes como psql/createdb)."""
        import asyncio

        import asyncpg

        async def _ensure() -> None:
            conn = await asyncpg.connect(
                host=self.host, port=self.port, user="postgres", database="postgres"
            )
            try:
                exists = await conn.fetchval(
                    "SELECT 1 FROM pg_database WHERE datname = $1", DATABASE_NAME
                )
                if not exists:
                    await conn.execute(f'CREATE DATABASE "{DATABASE_NAME}"')
            finally:
                await conn.close()

        asyncio.run(_ensure())

    def stop(self) -> None:
        if not (PGDATA / "postmaster.pid").exists():
            return
        result = subprocess.run(
            [str(PG_BIN / "pg_ctl"), "stop", "-D", str(PGDATA), "-m", "fast"],
            capture_output=True, text=True,
        )
        if result.returncode == 0:
            return
        # Si no hay servidor vivo, el pid es huérfano de una ejecución
        # interrumpida: se retira y se continúa sin error.
        status = subprocess.run(
            [str(PG_BIN / "pg_ctl"), "status", "-D", str(PGDATA)],
            capture_output=True, text=True,
        )
        status_output = f"{status.stdout}{status.stderr}".lower()
        if status.returncode == 3 or "no server running" in status_output:
            (PGDATA / "postmaster.pid").unlink(missing_ok=True)
            return
        raise subprocess.CalledProcessError(
            result.returncode, result.args, output=result.stdout, stderr=result.stderr
        )

    def destroy(self) -> None:
        """Elimina el directorio de datos (solo material de pruebas)."""
        self.stop()
        shutil.rmtree(PGDATA, ignore_errors=True)

    def _run(self, *args: str) -> None:
        subprocess.run([str(PG_BIN / args[0]), *args[1:]], check=True,
                       capture_output=True, text=True)
