# Informe de la Fase 2 y guía de despliegue con Docker

## Plataforma Comercial EMC Expo El Alto 2027

02-dic-2026 · Complementa `docs/09` (plan), `docs/10` (bitácora) y `docs/08`
(entornos y despliegue). Convención: los comandos se ejecutan desde la raíz del
repositorio salvo que se indique otra cosa. **Nunca se escriben secretos reales
en este documento ni en el código**: todo secreto vive en variables de entorno
(AGENTS.md regla 9).

---

## 1. Trabajo realizado (verificación y completado de la Fase 2)

El último commit heredado decía «Correcciones al backend y frontend, pendiente
de comprobación». Esta entrega verifica ese trabajo contra los documentos de
instrucciones (`AGENTS.md`, `docs/09` §1 y `docs/03`) y completa lo que la
bitácora marcaba como pendiente de la Fase 2.

### 1.1 Verificación del estado heredado

| Verificación | Resultado |
|---|---|
| Pruebas funcionales (PostgreSQL 16 real, sin Docker) | **104 en verde** antes de los cambios de esta entrega |
| `ruff` (app + tests) | limpio |
| `mypy` estricto sobre `app/` | limpio (102 archivos) |
| `astro build` (Node 24; el Node 22 del entorno no cumple el mínimo de Astro 7) | sin errores |

### 1.2 Correcciones

1. **Pruebas con PostgreSQL embebido** (`backend/tests/embedded_pg.py`): un
   `postmaster.pid` huérfano de una ejecución interrumpida impedía arrancar el
   servidor de pruebas (`pg_ctl stop/status` fallaban y toda la suite quedaba en
   error). Ahora `stop()` detecta el pid muerto, lo retira y continúa; el resto
   de errores sigue siendo fatal. Causa raíz del fallo al clonar el repo y
   correr la suite por primera vez.
2. **Sincronización de stands** (`backend/app/seeds/seed.py`): `seed_stands`
   reescribía `status = disponible` y `enabled = true` en cada ejecución, lo que
   habría borrado ventas y reservas reales pisando la máquina de estados (sin
   `stand_events` ni `audit_log`, contra la regla 8). Ahora el estado se fija
   **solo al crear** el stand (`upsert_by(..., create_only=...)`); la
   re-ejecución sincroniza únicamente el catálogo. Cubierto por la prueba
   `test_las_semillas_no_pisan_el_estado_de_los_stands`.

### 1.3 Completado de huecos de la Fase 2

1. **«Mis reportes» (docs/03 §4.10):** nueva API
   `GET /v1/exec/reports?desde&hasta` (ocupación general de solo lectura,
   oportunidades propias por etapa, actividad por día, ventas del período y
   progreso frente a la meta; solo cartera propia, Presidencia excluida) y
   pantalla `/panel/reportes` con filtros de fecha y exportación CSV. Antes la
   API no exponía `/v1/exec/reports`, como señalaba la bitácora.
2. **Menú lateral por rol** (docs/03 §0.2): cada rol ve su módulo —
   administrador (§3), ejecutivo (§4) y Presidencia (§5) — en lugar de un menú
   único compartido.
3. **Pantallas de Presidencia (docs/03 §5, solo lectura):** Inicio, Ocupación
   (plano del sitio + tablas por estado, zona y tipo), Ventas, Embudo
   (conversión por etapa), Ejecutivos y Comunicados. Para «Ventas» la API
   amplió el dashboard con `ventas_detalle`: desglose **por paquete** y **por
   rubro** (ambos suman el monto vendido) y **proyección lineal simple** al
   evento (ritmo diario desde la primera venta registrada).
4. **Pantallas del administrador (panel básico, docs/03 §3):** Empresas,
   Importar, Duplicados, Oportunidades, Ejecutivos, Asignación, Plano e
   inventario, Paquetes, Reservas y ventas, Chat y FAQ, Comunicados,
   Configuración y Auditoría, sobre los endpoints que las fases 0–2 ya
   exponen. Las pantallas de alcance de fases posteriores (Plantillas y
   Documentos = Fase 3, Prospección y Agentes = Fase 4, Reportes y Alertas =
   Fase 5) no se implementan: regla «una fase a la vez».

### 1.4 Estado de integración y pendientes

- Las 13 pantallas del administrador (1.3.4) se construyeron en cuatro tareas
  paralelas sobre los mismos contratos y quedaron integradas y verificadas:
  `astro build` genera **28 páginas** sin errores y `tsc --noEmit` no reporta
  errores en el proyecto; el backend queda en **107 pruebas en verde** con
  `ruff` y `mypy` limpios.
- **Salida a producción** (criterio de salida de `docs/09` §1): requiere las
  cuentas del dueño (Hostinger, Render, Neon, Northflank, Cloudflare) y se
  ejecuta con la guía de §3 de este documento más `docs/08`.
- **Pendientes de confirmación del dueño** (ya señalados en `backend/README.md`):
  dataset `docs/data/stands-52.json` y las 6 ventas directas `site_reserved`;
  nombre del evento; decisiones de la Fase 2; flujo «Convertir en lead» del chat.
- **Huecos de contrato** detectados en la revisión (mejoras de API listadas en
  `backend/README.md`): campos sin exponer en listados, `reason` faltante en
  algunos payloads y ediciones sin endpoint (contactos, rubros, borradores de
  comunicados). No bloquean el uso de las pantallas.

---

## 2. Cómo se sincronizan los stands

Los 52 stands tienen **una sola fuente de verdad** y un recorrido unidireccional:

```
docs/data/stands-52.json  →  semillas  →  PostgreSQL  →  API  →  plano y paneles
```

1. **`docs/data/stands-52.json`** — dataset canónico (derivado del plano del
   frontend; **pendiente de confirmación del dueño**). Cada fila: `code`, `zone`
   (este/oeste/norte/sur), `type` (interior/exterior), `area_m2`,
   `price_per_m2`, `map_ref` (coordenadas `x`, `y`, `tx`, `ty` del plano) y
   `notes`. Cifras: 36 interiores + 16 exteriores (`docs/01` §5).
2. **Semillas** — `python -m app.seeds.seed` (o `docker compose exec api python
   -m app.seeds.seed`). El dataset se resuelve en este orden: variable
   `EMC_STANDS_JSON` → la copia horneada en la imagen
   (`/srv/api/data/stands-52.json`, `backend/Dockerfile`) → `docs/data/` del
   repositorio (desarrollo local). Idempotente: hace *upsert* por `code` (clave
   natural): crea el stand si no existe y, si existe, **sincroniza solo el
   catálogo** (zona, tipo, área, precio por m², coordenadas del plano, notas).
   - **No toca el estado** (`status`, `enabled`): reservas, ventas, bloqueos e
     inhabilitaciones son de la máquina de estados y se registran con
     `stand_events` + `audit_log`. Una re-ejecución jamás las borra.
   - Un stand recién creado nace `disponible` y habilitado.
   - Los stands que el sitio muestra como reservados (`site_reserved` en el
     JSON) **no** se siembran como reservados: se registran con **venta
     directa** (docs/03 §3.12.1) una vez el dueño valide el dataset.
3. **Base de datos** — tabla `stands` (+ `zones`), gestionada por migraciones
   Alembic. El precio por m² editado por el administrador («Ajustar precio»)
   vive aquí; una re-ejecución de semillas lo reemplaza por el del JSON
   (el JSON es la fuente de verdad del catálogo).
4. **API** — `GET /v1/public/stands` expone el plano público (ETag + caché de
   5 s; incluye `id`, `code`, `map` y `sector`). Los paneles usan
   `GET /v1/exec/stands` (con cliente solo en stands propios) y
   `GET /v1/admin/stands` (detalle interno completo).
5. **Frontend** — `InteractivePlano.tsx` dibuja los 52 stands desde esa API y
   refresca cada 12 s; **ya no hay coordenadas duplicadas en el frontend**.
   Si un stand cambia de estado, el plano lo pinta solo (verde/ámbar/azul/rojo,
   `docs/03` §0.1) y lo quita de la selección del cliente con aviso.

### Flujo de actualización cuando el dueño confirme el dataset

1. Editar `docs/data/stands-52.json` (altas, bajas, precios, coordenadas).
2. Reconstruir la imagen y ejecutar las semillas (el JSON va horneado en la
   imagen; sin reconstruir, el contenedor seguiría con el dataset antiguo):

   ```bash
   docker compose up -d --build api                 # imagen nueva con el JSON nuevo
   docker compose exec api python -m app.seeds.seed # crea/actualiza por code
   ```

   En desarrollo local sin Docker: `.venv/bin/python -m app.seeds.seed` desde
   `backend/` (lee `docs/data/` del repositorio). Ruta alternativa en cualquier
   entorno: definir `EMC_STANDS_JSON` con la ruta del archivo.
3. Verificar: `GET /v1/public/stands` debe devolver 52 filas con el `map`
   nuevo; el plano público y el panel lo muestran sin desplegar el frontend.
   Si el plano sale vacío, las semillas no corrieron (0 stands en la base):
   revisar el error de `app.seeds.seed` y repetir el paso 2.

> **Advertencia:** una re-ejecución de semillas también restablece a los valores
> por defecto los **paquetes, rubros, ajustes (`organization_settings`) y el
> evento**. En producción, ejecutar las semillas una sola vez (montaje inicial);
> si el administrador ya editó Configuración, actualizar el JSON y correr solo
> `seed_stands` vía script acordado, o editar por la API de Configuración.

---

## 3. Guía de despliegue con Docker

### 3.1 Qué corre en cada contenedor

`docker-compose.yml` (raíz) levanta el entorno local completo:

| Servicio | Imagen | Puerto | Función |
|---|---|---|---|
| `db` | `postgres:16` (con contrib) | 5432 | Base de datos de la aplicación y de n8n |
| `api` | build de `backend/Dockerfile` | 8000 | FastAPI (migraciones al arrancar + uvicorn) |
| `n8n` | `n8nio/n8n:1.72.1` | 5678 | Automatización y envío de correo |
| `mailpit` | `axllent/mailpit:v1.20` | 8025 (web) / 1025 (SMTP) | Correo de prueba: los mensajes salen a Mailpit, nunca a internet |

La imagen de producción de la API (`backend/Dockerfile`) trae Python 3.12 +
Pango/Cairo (WeasyPrint para PDF), corre como usuario sin privilegios y al
arrancar ejecuta `python -m alembic upgrade head && uvicorn app.main:app
--host 0.0.0.0 --port 8000`.

### 3.2 Requisitos previos

- Docker con Compose v2.
- `.env` en la raíz del repo (no se versiona; `.gitignore` lo excluye):

```bash
cp backend/.env.example .env
```

Completar como mínimo (valores de **desarrollo**; en producción, generados y
aleatorios, ver `render.yaml` y `docs/08` §5):

| Variable | Desarrollo | Producción |
|---|---|---|
| `DATABASE_URL` | la fija el compose (`db`) | URL de Neon con SSL |
| `JWT_SECRET` | texto largo aleatorio | generado |
| `INTERNAL_API_KEY` | clave de prueba | generada (la comparte n8n) |
| `SIGNING_SECRET` | texto largo aleatorio | generado |
| `ALLOWED_ORIGINS` | `http://localhost:4321,http://localhost:8080` | dominios reales del sitio y panel |
| `PUBLIC_SITE_URL`, `PANEL_URL`, `API_URL` | URLs locales | URLs reales |
| `COOKIE_SECURE` / `COOKIE_DOMAIN` | `false` / vacío | `true` / `.dominio` |
| `TURNSTILE_SECRET` | vacío (Turnstile se desactiva) | clave de Cloudflare |
| `N8N_WEBHOOK_BASE_URL`, `N8N_WEBHOOK_SECRET` | `http://localhost:5678` + secreto | URL de Northflank + secreto |
| `ENVIRONMENT` | `desarrollo` | `produccion` (las semillas NO crean usuarios ni empresas de ejemplo) |

### 3.3 Comandos de despliegue local

```bash
# 1. Variables de entorno
cp backend/.env.example .env      # y completar secretos de desarrollo

# 2. Base de datos sana (espera al healthcheck)
docker compose up -d db

# 3. API con migraciones (el CMD aplica Alembic al arrancar)
docker compose up -d --build api
docker compose logs -f api        # ver "Application startup complete"

# 4. Semillas: 52 stands, paquetes, rubros, ajustes, evento, usuarios de
#    desarrollo y datos de ejemplo (solo en ENVIRONMENT=desarrollo)
docker compose exec api python -m app.seeds.seed

# 5. Resto del entorno: n8n y mailpit
docker compose up -d

# Estado y salud
docker compose ps
curl http://localhost:8000/health            # sin base
curl http://localhost:8000/ready             # con base
curl http://localhost:8000/v1/public/stands  # 52 stands del plano
```

Servicios de apoyo:

- **API (OpenAPI):** <http://localhost:8000/docs>
- **n8n:** <http://localhost:5678> — importar los workflows de `n8n/workflows/`
  y crear las credenciales/variables que lista `n8n/README.md` (en local, SMTP
  apunta a Mailpit: `mailpit:1025` desde la red del compose).
- **Mailpit (bandeja de correo):** <http://localhost:8025>

Parar y limpiar:

```bash
docker compose down                # para los contenedores, conserva los volúmenes
docker compose down -v             # CUIDADO: borra la base y los datos de n8n
docker compose up -d --build       # re-arranque tras cambiar código del backend
```

### 3.4 Migraciones y semillas a mano (opcional)

El arranque de la API ya aplica las migraciones; para hacerlo explícito:

```bash
docker compose exec api python -m alembic upgrade head     # migrar
docker compose exec api python -m alembic current          # revisar versión
docker compose exec api python -m app.seeds.seed           # semillas (ver §2)
```

Las pruebas **no** usan este compose: `cd backend && ./scripts/setup-dev-pg.sh
&& .venv/bin/pytest -q` levanta un PostgreSQL 16 embebido descartable (o define
`TEST_DATABASE_URL` hacia un PostgreSQL 16 con contrib).

### 3.5 Checklist de producción (criterio de salida de la Fase 2)

Con las cuentas del dueño, siguiendo `docs/08`:

1. **Neon:** crear la base y dejar `DATABASE_URL` (SSL) en Render.
2. **Render:** desplegar desde `render.yaml` (imagen Docker de `backend/`);
   definir los secretos generados; `ENVIRONMENT=produccion`.
3. **Northflank:** n8n always-on; importar `n8n/workflows/` con las
   credenciales `EMC Webhook Secret` y `SMTP EMC` (SMTP de Hostinger; las
   credenciales SMTP **solo** viven en n8n) y las variables `EMC_API_URL` y
   `EMC_INTERNAL_KEY` (ver `n8n/README.md`).
4. **Hostinger:** subir el build estático de `frontend/` (`npm run build` →
   `dist/`) con `PUBLIC_API_URL` apuntando a la API de Render; DNS del dominio.
5. **Una sola pasada de migraciones + semillas** contra la base de producción.
6. **Prueba de salida:** un cliente de prueba completa el flujo público,
   recibe el correo enviado **por n8n** (con la constancia PDF), el ejecutivo
   recibe su aviso, y con **n8n detenido** el bloqueo temporal se libera igual
   (lo gobierna la API, no n8n).

---

## 4. Referencias rápidas

| Qué | Dónde |
|---|---|
| Credenciales de desarrollo (semillas) | `backend/README.md` |
| Variables de entorno completas | `backend/.env.example`, `docs/08` §5 |
| Workflows n8n y credenciales | `n8n/README.md`, `n8n/workflows/` |
| Modelo de datos y API | `docs/04` |
| Pantallas y flujos | `docs/03`, `docs/05` |
| Estado y decisiones por fase | `backend/README.md`, `docs/10-bitacora-de-desarrollo.md` |
