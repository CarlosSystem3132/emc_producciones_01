#!/usr/bin/env bash
# Instala PostgreSQL 16 real (con contrib: citext, pg_trgm, unaccent) en backend/.pg-build
# para poder ejecutar las pruebas sin Docker. Ver backend/README.md → «Pruebas».
set -euo pipefail

DIR="$(cd "$(dirname "$0")/.." && pwd)"
BUILD="$DIR/.pg-build"
BINARIES_URL="https://repo1.maven.org/maven2/io/zonky/test/postgres/embedded-postgres-binaries-linux-amd64/16.2.0/embedded-postgres-binaries-linux-amd64-16.2.0.jar"

if [ -x "$BUILD/bin/initdb" ]; then
  echo "PostgreSQL embebido ya instalado en $BUILD"
  exit 0
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "Descargando binarios de PostgreSQL 16.2 ..."
curl -sSL -o "$TMP/pg.jar" "$BINARIES_URL"

python3 - "$TMP" "$BUILD" <<'PY'
import pathlib, sys, tarfile, zipfile

tmp, build = sys.argv[1], pathlib.Path(sys.argv[2])
with zipfile.ZipFile(f"{tmp}/pg.jar") as archive:
    archive.extract("postgres-linux-x86_64.txz", tmp)
build.mkdir(parents=True, exist_ok=True)
with tarfile.open(f"{tmp}/postgres-linux-x86_64.txz", "r:xz") as tar:
    tar.extractall(build)
PY

echo "Listo: $BUILD (initdb, pg_ctl, postgres + extensiones contrib)"
