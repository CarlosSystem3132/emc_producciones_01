# Backend — Plataforma Comercial EMC (Expo El Alto 2027)

API FastAPI + PostgreSQL (SQLAlchemy 2.0 async + Alembic). Stack definitivo: `docs/09`.
Arquitectura y estructura: `docs/02` §1.4. Modelo de datos: `docs/04`.

**Estado: Fase 0 (Fundamentos) y Fase 1 (núcleo comercial) implementadas.**
Sigue la **Fase 2 (flujo público, panel del ejecutivo y n8n base)** sin adelantar
otras fases (`docs/09` §1).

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
│   │   ├── users/             # usuarios y ejecutivos (CRUD, perfiles, desempeño)
│   │   ├── assignment/        # asignación equitativa, carga e historial
│   │   ├── settings/          # ajustes, rubros y evento
│   │   ├── stands/            # máquina de estados, bloqueo atómico, inventario
│   │   ├── packages/          # paquetes (CRUD con baja lógica)
│   │   ├── pricing/           # regla de precio stand/paquete (§1.8)
│   │   ├── companies/         # empresas y contactos, normalización, no-contactar
│   │   ├── leads/             # oportunidades, actividades, etapas, descuentos
│   │   ├── reservations/      # reservas, ventas y venta directa
│   │   ├── imports/           # importación Excel/CSV con duplicados (AF-05)
│   │   ├── duplicates/        # cola de duplicados (decide el administrador)
│   │   ├── outbound/          # cola de envíos y lista de exclusión (AF-15)
│   │   ├── notifications/     # notificaciones de panel con deduplicación
│   │   ├── audit/             # auditoría (solo lectura para el administrador)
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

Las pruebas levantan PostgreSQL embebido en `.pgdata-test/`, vacían el esquema,
aplican las migraciones, siembran datos y ejecutan los flujos completos por HTTP
(sin red: transporte ASGI). 68 pruebas funcionales: Fase 0 (autenticación, salud,
interna, semillas) y Fase 1 (bloqueo atómico, permisos entre ejecutivos,
importación, inventario, ventas, precios y auditoría).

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

## Endpoints de la Fase 1 (núcleo comercial)

| Grupo | Rutas |
|---|---|
| Usuarios | `/v1/admin/users` (CRUD, `block`, `unblock`, `deactivate`, `reset-password`) |
| Ejecutivos | `/v1/admin/executives` (carga y métricas, `profile`, `performance`) |
| Asignación | `/v1/admin/assignment`, `POST /assignment/redistribute` |
| Ajustes | `/v1/admin/settings/{key}`, `/rubros`, `/event` |
| Inventario | `/v1/admin/stands` (CRUD, `transition`, `events`, `bulk-price`, `enable`/`disable`), `/zones`; `/v1/exec/stands` |
| Paquetes | `/v1/admin/packages` (CRUD con baja lógica) |
| Empresas | `/v1/admin/companies` (CRUD, `do-not-contact`, `bulk-reassign`); `/v1/exec/companies` (cartera propia, contactos) |
| Oportunidades | `/v1/admin/leads` (lista, `reassign`); ficha en `/v1/admin/leads/{id}/*` y `/v1/exec/leads/{id}/*` (`activities`, `first-contact`, `stage`, `discard`, `items/{item}` descuentos) |
| Reservas y ventas | `/v1/admin/reservations` (`sell`, `release`, `cancel`, `direct-sale`); `/v1/exec/stands/{id}/reserve`, `/v1/exec/reservations/{id}/*` |
| Importación | `/v1/admin/imports` (carga, vista previa, `confirm`, `template/xlsx`, `errors`); `/v1/exec/imports` (cartera propia) |
| Duplicados | `/v1/admin/duplicates` (`resolve`: `vincular`, `distinto`, `fusionar`, `revision`) |
| Auditoría | `/v1/admin/audit` (filtros por entidad, acción y actor) |

Las listas usan paginación por cursor (`items` + `next_cursor`, `core/pagination.py`).
Las acciones de la ficha de la oportunidad se montan en ambos prefijos con un único
código: el ejecutivo solo opera su cartera (validación en el servicio); el administrador,
toda.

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

## Decisiones de la Fase 1

1. **Roles (corrección):** `require_roles` acepta al rol requerido y a `admin` (autoridad
   máxima); antes el guardián estaba invertido y cualquier rol pasaba las rutas de
   administración. Cubierto por pruebas negativas.
2. **Importación (AF-05):** las filas posibles duplicadas crean la empresa en estado
   `sugerida` y su par en `duplicate_candidates` (la tabla exige ambas empresas);
   el administrador resuelve (`vincular`/`distinto`/`fusionar`/`revision`) y nunca se
   fusiona solo. La clasificación de rubros con IA queda para la Fase 4 (`import_classify`)
   y las filas sin rubro reconocido no crean rubros nuevos.
3. **Normalización de razón social (corrección):** «S.R.L.», «S.A.»… se eliminan también
   con puntos intermedios (antes «S.R.L.» quedaba como «s r l» y no coincidía).
4. **Venta directa (corrección):** cada línea de precio se empareja con su stand por id
   (antes se zipeaban listas con ordenes distintos y los precios podían cruzarse).
5. **Descuentos:** el ejecutivo aplica hasta su tope (`discount.exec_max_pct`, por
   defecto 0); sobre el tope lo aplica solo el administrador (el flujo de «solicitud de
   aprobación» llega con la entidad `approvals` de `docs/04` §1.5, fase posterior).
6. **Cambios de estado manuales:** exigen motivo (`docs/03` §3.10); las transiciones del
   sistema (reserva, expiración) llevan su motivo interno.
7. **Pruebas:** el esquema de la base de pruebas se vacía en cada ejecución para que la
   corrida sea determinista (el PostgreSQL embebido se reutiliza).
8. **`python-multipart`:** nueva dependencia de ejecución (carga de archivos de importación).

## Próxima fase (Fase 2 — flujo público, panel del ejecutivo y n8n base)

Plano conectado, formulario y bloqueo (`/v1/public/*` con Turnstile y límite de tasa),
constancia PDF, flujo WhatsApp, avisos, panel del ejecutivo, panel administrador básico,
chat con preguntas frecuentes; endpoints internos restantes y workflows `holds_timer`,
`holds_sweep`, `dispatch_outbound`, `health_check`, `error_notify`. Criterio de salida:
salida a producción; un cliente de prueba completa el flujo y recibe el correo enviado
por n8n; bloqueo liberado sin intervención aunque n8n estuviera detenido.
