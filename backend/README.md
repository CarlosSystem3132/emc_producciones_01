# Backend — Plataforma Comercial EMC (Expo El Alto 2027)

API FastAPI + PostgreSQL (SQLAlchemy 2.0 async + Alembic). Stack definitivo: `docs/09`.
Arquitectura y estructura: `docs/02` §1.4. Modelo de datos: `docs/04`.

**Estado: Fase 0 (Fundamentos) implementada.** Sigue la **Fase 1 (núcleo comercial)**
sin adelantar otras fases (`docs/09` §1).

## Estructura

```
backend/
├── Dockerfile                 # imagen de producción (Render): Pango/Cairo + usuario sin privilegios
├── requirements.txt           # dependencias de ejecución
├── requirements-dev.txt       # pruebas y calidad
├── alembic.ini / migrations/  # migraciones (0001 = esquema inicial §1.1–§1.3 de docs/04)
├── pyproject.toml             # ruff, mypy, pytest
├── scripts/setup-dev-pg.sh    # PostgreSQL 16 real embebido para pruebas sin Docker
├── app/
│   ├── main.py                # app FastAPI, CORS, problem+json
│   ├── core/                  # config, db, security (Argon2id/JWT), errors, audit, deps, logging
│   ├── models/                # ORM por dominio: identity, inventory, commercial
│   ├── modules/               # router → service → repository + esquemas Pydantic
│   │   ├── auth/              # login, refresh rotativo, logout, /me, password/change
│   │   ├── users/             # repositorio de usuarios (Fase 1 agrega endpoints)
│   │   ├── health/            # /health (sin base) y /ready (con base)
│   │   └── internal/          # /v1/internal/* para n8n (X-Internal-Key)
│   └── seeds/seed.py          # semillas idempotentes
└── tests/                     # pruebas funcionales contra PostgreSQL real
```

Los modelos ORM viven en `app/models/` (una sola capa compartida) para no duplicar
definiciones entre módulos; los módulos mantienen router → service → repository.

## Puesta en marcha (local)

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
cp .env.example .env          # completar secretos
```

Base de datos: `docker compose up db` (raíz del repo) o PostgreSQL local.
Luego migraciones y semillas:

```bash
.venv/bin/python -m alembic upgrade head
.venv/bin/python -m app.seeds.seed
.venv/bin/uvicorn app.main:app --reload
```

API en <http://localhost:8000> (OpenAPI en `/docs`). Compose completo
(api + n8n + db + mailpit) en la raíz: `docker compose up`.

## Semillas (`python -m app.seeds.seed`)

Idempotentes: se pueden ejecutar N veces sin duplicar datos. Cargan:

- **52 stands** desde `docs/data/stands-52.json` (36 interiores, 16 exteriores).
- **Paquetes** Oro $us 2.500 (1 stand), Platino $us 4.500 (2) y Diamante $us 7.500 (4)
  con sus beneficios (datos del sitio publicado).
- **Rubros** del directorio público (25 + «Otro»), **zonas** (este, oeste, norte, sur),
  **ajustes** (`organization_settings`) y el **evento**.
- **Usuarios y 5 empresas de EJEMPLO** (datos ficticios de desarrollo).

### Credenciales de desarrollo

| Correo | Contraseña | Rol |
|---|---|---|
| `admin@emc.example` | `Admin#Emc2027` | admin |
| `ejecutivo1@emc.example` … `ejecutivo4@emc.example` | `Ejec#Emc2027` | ejecutivo |
| `presidencia@emc.example` | `Presi#Emc2027` | presidencia |

Todas obligan a cambio de contraseña en el primer ingreso. **Son credenciales de
desarrollo:** en producción (`ENVIRONMENT=produccion`) las semillas NO crean usuarios
ni empresas de ejemplo; el administrador los registra (docs/03 §3.1).

## Pruebas

Con Docker: definir `TEST_DATABASE_URL` hacia un PostgreSQL 16 con contrib. Sin Docker:

```bash
./scripts/setup-dev-pg.sh     # descarga PostgreSQL 16 real a .pg-build/ (una vez)
.venv/bin/pytest -q
```

Las pruebas levantan PostgreSQL embebido en `.pgdata-test/`, aplican las migraciones,
siembran datos y ejecutan los flujos completos por HTTP (sin red: transporte ASGI).

## Endpoints de la Fase 0

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/health` | Salud sin tocar la base |
| GET | `/ready` | Salud con base |
| POST | `/v1/auth/login` | Login (bloqueo 15 min tras 5 intentos fallidos) |
| POST | `/v1/auth/refresh` | Rotación del refresh token (cookie httpOnly) |
| POST | `/v1/auth/logout` | Cierre de sesión |
| GET | `/v1/auth/me` | Usuario autenticado |
| POST | `/v1/auth/password/change` | Cambio de contraseña (revoca sesiones) |
| GET | `/v1/internal/health` | Latido interno (exige `X-Internal-Key`) |

Errores: `application/problem+json` con `code` estable
(`invalid_credentials`, `account_locked`, `account_inactive`, `token_invalid`,
`token_reused`, `forbidden`, `not_found`, `validation_error`, `internal_key_invalid`).

## Variables de entorno

Listado completo y valores por defecto: `.env.example` y `docs/08` §5.
Los secretos viven SOLO en variables de entorno (AGENTS.md regla 9).

## Decisiones de la Fase 0

1. **Alcance del esquema:** la migración 0001 cubre §1.1–§1.3 de `docs/04` (identidad,
   inventario y comercial base) con las columnas de la versión vigente del modelo
   (`sender_accounts.n8n_credential`, `packages.stands_count`, `lead_items.package_group_id`
   incluidas desde el inicio). Las tablas de §1.4–§1.5 (comunicación, automatización e IA)
   se crean con sus fases (2–4), junto con los ajustes restantes
   (`automation_runs`, `outbound_messages.claim_token`, `notifications.dedup_key`).
2. **`docs/data/stands-52.json`** se derivó del plano del frontend
   (`InteractivePlano.tsx`): zona = primer segmento del sector y tipo = Pabellón Central
   interior (36) / Lateral-Acceso exterior (16), coincidente con `docs/01` §5.
   **Pendiente de confirmación del dueño.** Los 6 stands que el sitio muestra como
   reservados (`site_reserved` en el JSON) se registran con venta directa en la Fase 1.
3. **Nombre del evento:** sembrado como «Expo Inmobiliaria y Construcción EMC El Alto 2027»
   (docs/01); el sitio publicado muestra «Expo Inmobiliaria & Construcción Internacional».
   Es editable en Configuración. **Confirmar con el dueño.**
4. **`leads.executive_id`:** `docs/04` §1.7 dice «un lead siempre tiene ejecutivo», pero
   §3.9 permite leads sin asignar cuando no hay candidatos. La columna admite NULL para
   no bloquear las solicitudes web; el servicio de asignación siempre asigna si hay
   candidatos (Fase 1). **Confirmar con el dueño.**
5. **Política de contraseñas:** mínimo 10 caracteres con mayúscula, minúscula y número
   (los documentos no fijan reglas; ajustable en Fase 1 si el dueño define otras).
6. **Refresh token:** rotativo con hash SHA-256 en base; el reuso de un token revocado
   revoca todas las sesiones del usuario (detección de robo). Cambiar la contraseña
   revoca las sesiones abiertas.
7. **Cookie de refresco:** `REFRESH_COOKIE_*` configurable (por defecto `Path=/`,
   `SameSite=Lax`, `Secure` según entorno) para que funcione igual en local (proxy Caddy
   de `docs/08` §6) y en producción (`panel.dominio` + `api.dominio`).
8. **Auditoría:** `core/audit.py` escribe `audit_log` en la misma transacción que la
   operación (Fase 1 lo amplía a las transiciones de stand con `stand_events`).

## Próxima fase (Fase 1 — núcleo comercial)

Migración de ajuste restante; usuarios y ejecutivos (CRUD); ajustes; zonas, stands y
paquetes (CRUD); regla de precio stand/paquete (§1.8); máquina de estados con bloqueo
atómico y servicio de liberación de bloqueos; venta directa; empresas y contactos;
importación Excel con duplicados; asignación equitativa; auditoría completa.
Criterio de salida: 10 intentos simultáneos sobre un stand dan 1 éxito; pruebas de
permisos entre ejecutivos pasan; 5 empresas importadas.
