# Backend — Plataforma Comercial EMC (Expo El Alto 2027)

API FastAPI + PostgreSQL (SQLAlchemy 2.0 async + Alembic). Stack definitivo: `docs/09`.
Arquitectura y estructura: `docs/02` §1.4. Modelo de datos: `docs/04`.

**Estado: Fases 0, 1, 2 y 3 implementadas** en backend y frontend (la Fase 3
completa su frontend en esta entrega; ver `docs/10-bitacora-de-desarrollo.md`).
De la Fase 3 queda la **prueba de salida** con el dueño («invitación a las 5
empresas de la base sin incidentes; contrato borrador aprobado») y la salida a
producción de la Fase 2 (`docs/09` §1; guía en `docs/11` §3). No se adelantan
otras fases.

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
│   │   ├── auth/              # login, refresh rotativo, logout, /me, password/change/forgot/reset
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
│   │   ├── documents/         # constancia, asistente «Nuevo documento» y render PDF EXPOINCO (AF-07/08)
│   │   ├── templates/         # plantillas, versiones y tema (§3.13)
│   │   ├── campaigns/         # campañas por lotes, exclusión y cuentas de envío (AF-06/15)
│   │   ├── public/            # /v1/public/*: plano, solicitudes AF-01, WhatsApp AF-03
│   │   ├── chat/              # chat de atención (AF-09: FAQ + degradación)
│   │   ├── faq/               # preguntas frecuentes y conversaciones (admin)
│   │   ├── announcements/     # comunicados (admin publica, ejecutivo lee)
│   │   ├── executive/         # inicio del panel del ejecutivo
│   │   ├── outbound/          # cola de envíos, exclusión y despacho (AF-06/15)
│   │   ├── notifications/     # notificaciones de panel (AF-12/16)
│   │   ├── audit/             # auditoría (solo lectura para el administrador)
│   │   ├── health/            # /health, /ready y /health/automation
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
  El archivo se resuelve así: `EMC_STANDS_JSON` (variable de entorno) →
  `data/stands-52.json` horneado en la imagen Docker → `docs/data/` del
  repositorio (desarrollo local).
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
(sin red: transporte ASGI). 107 pruebas funcionales: Fase 0 (autenticación, salud,
interna, semillas —incluido que no pisan el estado de los stands—,
restablecimiento de contraseña), Fase 1 (bloqueo atómico, permisos entre
ejecutivos, importación, inventario, ventas, precios y auditoría) y Fase 2
(solicitud pública con bloqueo y constancia PDF, WhatsApp, chat FAQ,
comunicados, notificaciones, ficha con línea de tiempo, «Mis reportes», dashboards
del administrador y de Presidencia, despacho de la cola y endpoints internos).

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
| POST | `/v1/auth/password/forgot` | Enlace de restablecimiento (respuesta neutra; encola el correo para n8n) |
| POST | `/v1/auth/password/reset` | Restablece con el enlace firmado (revoca sesiones) |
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
| Oportunidades | `/v1/admin/leads` (lista, `reassign`); ficha en `/v1/admin/leads/{id}/*` y `/v1/exec/leads/{id}/*` (`activities`, `timeline`, `first-contact`, `stage`, `discard`, `items/{item}` descuentos) |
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
`token_reused`, `forbidden`, `not_found`, `validation_error`, `internal_key_invalid`,
`stand_conflict`, `rate_limited`, `turnstile_invalid`, `claim_invalid`,
`document_overflow`).

## Endpoints de la Fase 2 (flujo público y panel)

| Grupo | Rutas |
|---|---|
| Plano y datos | `GET /v1/public/stands` (ETag + caché 5 s; incluye `id`, `code`, `map` y `sector` para dibujar el plano), `/packages` (con `id`), `/event`, `/rubros` (solo activos, `id` + `name`) |
| Solicitud | `POST /v1/public/requests` (AF-01: Turnstile, honeypot, límite de tasa por IP y correo, `Idempotency-Key`, bloqueo atómico, constancia y correos en cola); `GET /v1/public/requests/{code}/constancia?token=` (URL firmada 24 h) |
| WhatsApp | `POST /v1/public/whatsapp-leads` (AF-03: lead + asignación + enlace `wa.me`) |
| Chat | `POST /v1/public/chat` (AF-09 capa 1: FAQ en español; sin coincidencia → respuesta fija y `accion_ui=abrir_formulario`), `POST /v1/public/chat/lead` (vincula la conversación al lead) |
| FAQ y chat (admin) | `GET/POST/PATCH/DELETE /v1/admin/faq`, `POST /v1/admin/faq/test`; `GET /v1/admin/conversations` (+`/{id}` con transcripción) |
| Comunicados | `GET/POST/PATCH /v1/admin/announcements`, `POST /{id}/archive`, `GET /{id}/reads`; `GET /v1/exec/announcements`, `POST /{id}/read` |
| Panel ejecutivo | `GET /v1/exec/home` (tarjetas, «Hoy», alertas), `GET /v1/exec/notifications`, `POST /{id}/read`, `POST /read-all` |
| Interna (n8n) | `POST /v1/internal/holds/alert`, `/holds/expire`, `/outbound/claim`, `/outbound/{id}/result`, `GET /documents/{id}/pdf?claim_token=`, `POST /alerts/system`; `GET /v1/internal/health` (salud extendida); `GET /health/automation` (latido para cron-job.org) |

## Endpoints de la Fase 3 (documentos y difusión)

| Grupo | Rutas |
|---|---|
| Plantillas | `GET/POST /v1/admin/templates`, `GET /templates/{id}`, `POST /templates/{id}/versions` (publicar), `GET /templates/{id}/versions`, `POST /templates/{id}/versions/{vid}/restore`, `/default`, `/duplicate`, `/archive`, `/preview`; `GET/PUT /v1/admin/layouts/theme`; `GET /v1/exec/templates` y `POST /v1/exec/templates/{id}/preview` (solo lectura) |
| Documentos | `GET/POST /v1/admin/documents`, `POST /documents/preview` (PDF sin guardar), `PATCH /documents/{id}`, `POST /documents/{id}/approve`, `/reject`, `/send`, `/void`, `GET /documents/{id}/download`; el ejecutivo añade `POST /documents/{id}/submit` y `GET /documents/{id}/share-link` (enlace firmado 7 días) |
| Compartido | `GET /v1/public/shared/{id}?token=*** (PDF por enlace de WhatsApp, AF-08) |
| Campañas | `GET/POST /v1/admin/campaigns`, `GET/PATCH /campaigns/{id}`, `POST /campaigns/{id}/preview`, `/test`, `/schedule`, `/pause`, `/resume`, `/cancel` |
| Cola y exclusión | `GET /v1/admin/outbound`, `POST /outbound/{id}/cancel`; `GET/POST /v1/admin/suppression`, `DELETE /suppression/{id}` (AF-15) |
| Cuentas de envío | `GET/POST /v1/admin/sender-accounts`, `POST /sender-accounts/{id}/test` |
| Invitaciones | `POST /v1/exec/companies/invite` (cartera → cola de Difusión, AF-06) |
| Interna (n8n) | `POST /v1/internal/campaigns/followups` (seguimiento N2, `followups_n2`) |

Códigos de error nuevos: `block_locked`, `block_unknown`, `document_not_approved`,
`document_locked`, `document_state`, `template_state`, `campaign_state`,
`message_state`, `recipient_excluded`, `already_suppressed`,
`contract_send_forbidden`.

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

## Decisiones de la Fase 3

1. **Bloques de la invitación comercial (docs/07 §6.7):** los textos iniciales
   viven en `templates/layouts/expoinco/invitacion_blocks.json` (fuente única:
   es el texto del layout) y `invitacion.html.j2` los recibe como `bloques`.
   `design/render_test.py` pasa el mismo JSON: 1 página en Carta/A4 y las
   comprobaciones de desborde y seguridad siguen en verde.
2. **Saneamiento al publicar:** `publish_version` sanea cada bloque (`texto`
   escapa HTML; `texto_formato`/`clausula` conservan solo etiquetas
   permitidas) además de validar variables y sintaxis.
3. **Estado inicial del documento (AF-07 paso 6):** contrato siempre
   **Borrador**; lo demás nace **Aprobado** salvo que `documents.approval`
   exija revisión para el tipo y lo cree un ejecutivo (el administrador aprueba
   al confirmar). Editar un documento En revisión o Aprobado lo devuelve a
   **Borrador**.
4. **Descuentos del asistente:** el ejecutivo respeta `discount.exec_max_pct`;
   sobre el tope el servicio lo rechaza con instrucción de gestionarlo con el
   administrador (el flujo completo de `approvals` para descuentos llega con
   la Fase 5).
5. **Invitación comercial sin stands:** no usa items ni oportunidad; el
   snapshot de `stand.*`/`paquete.*` sale de los paquetes activos y el precio
   por m² (`docs/07` §5–§6.7). Las variables `stand.*` de documentos con varios
   stands unen los valores distintos con `, `.
6. **Envío de documentos (AF-08):** solo Aprobados; contratos solo los envía
   el administrador; `outbound_messages` con `document_id`, `Reply-To` del
   ejecutivo y cuerpo con sus datos; n8n descarga el PDF con `claim_token`.
   Los contratos no aprobados se descargan con marca de agua **BORRADOR**.
7. **Re-programar campañas es idempotente:** sin elegibles devuelve
   `{scheduled: 0}` en lugar de error (la clave `{campaña}:{empresa}:{plantilla}`
   impide duplicados).
8. **Semillas:** plantillas por defecto de los 6 tipos con las estructuras del
   anexo §6 de `docs/03`. El contrato nace en **Borrador** con cláusulas vacías
   (bloqueadas): el administrador carga los textos legales y publica; sin eso
   el sistema no genera ni envía contratos.
9. **`followups_n2`** usa el texto N2 de `docs/03` §6.5 construido con datos
   (igual criterio que el N1 de AF-02); un único recordatorio por empresa y
   campaña (`idempotency_key = followup:{campaña}:{empresa}`).
10. **WeasyPrint:** el PDF de contratos con marca de agua se superpone en
    `documents/render.py` (sin tocar los layouts del diseño).

## Decisiones de la Fase 2

1. **Corrección (render):** `documents/render.py` resolvía mal la raíz del
   repositorio y no encontraba `templates/layouts/expoinco/`; ahora apunta a la
   raíz correcta y la constancia se renderiza de punta a punta en las pruebas.
2. **Corrección (dependencias):** `requirements.txt` no incluía `jinja2`,
   `weasyprint` ni `segno`, que el módulo de documentos importa (el Dockerfile ya
   instalaba Pango/Cairo). Añadidas.
3. **Corrección (asignación):** el desempate de `pick_executive` comparaba
   `datetime.min` sin zona con marcas timezone-aware y fallaba con ejecutivos
   sin leads; ahora usa UTC.
4. **Corrección (contacto):** en AF-01 los datos del formulario ACTUALIZAN el
   contacto encontrado por correo/teléfono/nombre (antes solo se rellenaban
   campos vacíos y el correo de la constancia podía ir al dato antiguo).
5. **Idempotencia de `POST /requests`:** la misma `Idempotency-Key` devuelve la
   respuesta anterior (la marca es `outbound_messages.idempotency_key =
   solicitud:{clave}`). Dos envíos simultáneos con la misma clave no se
   solapan: el segundo choca en el bloqueo del stand y responde 409.
6. **Honeypot lleno:** la solicitud se descarta con 422 `invalid_request`
   (docs/03 §1.2 no fija el comportamiento; elegido para no delatar al bot).
7. **Límites de tasa públicos** (configurables, no son datos de negocio):
   5 solicitudes por IP cada 10 min y 3 por correo al día; chat 20 mensajes por
   IP cada 10 min (`chat.limits`).
8. **Mensajes internos sin empresa:** `outbound_messages.company_id` admite
   NULL (migración `f2a1b2c3d4e5`): los avisos, comunicados y alertas no tienen
   empresa asociada. `docs/04` §1.4 actualizado.
9. **Salud interna:** `GET /v1/internal/health` devuelve el contrato de
   `docs/04` §6.6 (`db`, `n8n_heartbeat`, `backlog`, `senders`, `llm`, `backup`);
   `llm` y `backup` se llenan con sus fases (4 y 5).
10. **Corrección (FAQ):** el empate por palabras clave elige la coincidencia
    con más términos, no la primera fila (una pregunta con «¿dónde…?» no debe
    ganarle a una con «parking»).
11. **Workflows n8n:** los JSON de `n8n/workflows/` son la versión canónica de
    los 5 workflows de la Fase 2; al importar hay que crear las credenciales
    (`EMC Webhook Secret`, `SMTP EMC`) y las variables `EMC_API_URL` y
    `EMC_INTERNAL_KEY` (ver `n8n/README.md`). El nodo de correo con adjunto
    puede requerir un ajuste de mapeo según la versión de n8n.
12. **Aviso al ejecutivo (AF-01/AF-16):** una sola notificación de panel por
    evento (`lead_asignado`, `stand_bloqueado`) y un correo interno de aviso;
    no dos correos para la misma solicitud.
13. **«Mis reportes» (§4.10):** `GET /v1/exec/reports` con filtros de fecha y
    solo cartera propia (cada métrica se filtra por su propia marca: creación
    del lead, actividad, venta); la ocupación general es solo lectura y no se
    filtra. Presidencia no accede (§5).
14. **Desglose de ventas (§5):** `ventas_detalle` en el dashboard de
    Presidencia: por paquete y por rubro (cada fila de reserva aporta su
    `total_amount`, así que ambos desgloses suman el monto vendido) y
    proyección lineal simple hasta `Event.goals.fecha_fin` (ritmo diario desde
    la primera venta registrada).
15. **Corrección (semillas):** `seed_stands` sincroniza solo el catálogo; el
    estado de los stands (`status`, `enabled`) se fija únicamente al crear y lo
    gobierna la máquina de estados (`stand_events` + `audit_log`, regla 8).

## Huecos de contrato detectados (mejoras de API; no bloquean el uso)

- `GET /v1/admin/leads` no incluye `items` por fila (solo el detalle); el panel
  hidrata la lista con el detalle.
- `GET /v1/admin/reservations` no expone `stand_code`/`company_name`/`lead_code`
  (el del ejecutivo sí, vía `_detail_rows`); el panel admin las enriquece.
- Sin campo `reason` en `bulk-reassign` de empresas, `ResolveRequest` ni
  `PackagePatch`; la UI exige confirmación (y motivo donde el contrato lo
  permite).
- Sin `GET /v1/admin/companies/{id}` (la ficha se arma desde la fila del listado);
  sin `PATCH` de contactos (editar/marcar principal/marcar correo inválido);
  sin edición/orden de rubros (solo `GET`/`POST`); sin estado «borrador» de
  comunicados; sin `created_at` en el historial de asignaciones; sin filtros de
  fecha en `GET /v1/admin/audit`.
- `users.service._profile_dict` descarta valores `null`: no se puede vaciar
  `public_email` ni `sales_goal` por la API.
- `release`/`cancel_sale` no escriben `audit_log` con `entity="reservations"`
  (solo actividad del lead y `stand_events`): el «Historial» de la ficha de
  reserva queda parcial.
- `AuditOut.created_at` tipado como `object` en el router (debería ser
  `datetime`).

## Próximos pasos

1. **Salida a producción** (criterio de salida de la Fase 2, `docs/09` §1):
   despliegue según `docs/08` y la guía de `docs/11` §3; cliente de prueba
   recibe el correo vía n8n y el bloqueo se libera solo aunque n8n esté
   detenido. Requiere las cuentas del dueño.
2. **Aún pendiente de confirmación del dueño:** dataset `docs/data/stands-52.json`
   y las 6 ventas directas de los stands `site_reserved`; nombre del evento
   (sembrado según `docs/01`, el sitio muestra otro); aprobación de las
   decisiones de las fases 0–2; definición del flujo «Convertir en lead» de
   las conversaciones (docs/03 §3.18) que hoy exige datos de contacto que el
   chat no captura — se resuelve con el dueño antes de implementarlo.
3. **Fase 3 (documentos y difusión)** solo con el visto bueno del dueño.
