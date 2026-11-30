# Arquitectura y Modelo de Datos

## Plataforma Comercial EMC Expo El Alto 2027

Versión 1.1 · 29 de noviembre de 2026 · Complementa a `01-documento-maestro.md`

---

## 1. Arquitectura

```
[Sitio Astro público]──────┐                     ┌──► Gemini / Groq / OpenRouter
 (Hostinger, estático)     │                     │       (Router de IA)
[Paneles Astro: Admin /    │   HTTPS + JWT       │
 Ejecutivo / Presidencia]──┼──► [API FastAPI] ───┼──► PostgreSQL (datos, cola de jobs, auditoría)
                           │         │           │
                           │         │           ├──► Gmail API o SMTP (correo de la empresa)
                           │   [Worker de jobs]──┴──► Almacenamiento S3 compatible (archivos)
                           │   (envíos, barrido de bloqueos, alertas, IA programada)
```

| Componente                 | Responsabilidad                                                                                               |
| -------------------------- | ------------------------------------------------------------------------------------------------------------- |
| Sitio público              | Plano, formulario, chat flotante, botón de WhatsApp; solo endpoints `/v1/public`                              |
| Paneles                    | App Astro con islas interactivas en un subdominio (`panel.dominio`)                                           |
| API FastAPI                | Reglas de negocio, autenticación, permisos, estados, agentes                                                  |
| Worker                     | Mismo código que la API en otro proceso; ejecuta jobs y tareas periódicas                                     |
| PostgreSQL                 | Fuente de verdad, cola de jobs y auditoría                                                                    |
| Almacenamiento de archivos | Comprobantes y contratos subidos; los PDF generados se regeneran desde `data_snapshot` y versión de plantilla |

**Dominios:** `dominio` (sitio), `panel.dominio` y `api.dominio` comparten dominio raíz para la cookie httpOnly del refresh token. CORS estricto. En pruebas sin dominio propio para la API, el panel y la API se sirven bajo el mismo origen (proxy), porque una cookie de otro sitio sería bloqueada; ver `07`.

**Disponibilidad en el plano:** consulta cada 10–15 s con ETag; ante 409 se refresca y se avisa.

### 1.1 Estructura del repositorio

```
emc-expo/
  AGENTS.md
  docs/
  backend/
      app/
        api/                 (FastAPI, worker, migraciones)
        main.py
        core/            (config, seguridad, db, logging)
        modules/
          auth/ users/ stands/ packages/ companies/ leads/
          reservations/ pricing/ imports/ duplicates/ assignment/
          templates/ documents/ campaigns/ outbound/   # layouts de PDF en templates/layouts/expoinco/ (ver 08)
          chat/ faq/ agents/ llm_router/ prospecting/
          notifications/ announcements/ reports/ settings/ audit/
        jobs/            (tareas del worker)
      migrations/        (Alembic)
      tests/
  frontend/              # Web pública y paneles (Astro)
        public/
        src/
          components/
          layouts/
          pages/
          styles/
    astro.config.mjs
    package.json
```

Cada módulo sigue la capa `router → service → repository` con esquemas Pydantic propios.

---

## 2. Secuencia crítica: solicitud web con bloqueo

```
Cliente → Sitio: elige stand(s) + paquete → completa formulario → Turnstile
Sitio → API: POST /v1/public/requests (Idempotency-Key)
API: valida esquema y límite de tasa
API: transacción única
     1) busca o crea empresa (detección de duplicados, sin fusionar solo)
     2) crea contacto y lead (origen = web)
     3) asigna ejecutivo (equidad, con candado de transacción)
     4) bloquea TODOS los stands en orden ascendente de id (UPDATE condicional) ── si alguno falla → rollback → 409
     5) registra stand_events, activities, notifications, jobs
API → Cliente: 201 {codigo, expira_en, ejecutivo, enlace_constancia, enlace_whatsapp}
Worker: genera constancia PDF, envía correo de confirmación, notifica al ejecutivo
```

---

## 3. Bloqueo atómico y expiración

```sql
UPDATE stands
   SET status = 'bloqueado_temporal',
       hold_expires_at = now() + make_interval(mins => :hold_minutes),
       held_by_lead_id = :lead_id,
       updated_at = now()
 WHERE id = :stand_id
   AND enabled = true
   AND (status = 'disponible'
        OR (status = 'bloqueado_temporal' AND hold_expires_at <= now()))
RETURNING id;
```

- Cero filas afectadas → conflicto (409).
- **Lectura:** un stand `bloqueado_temporal` con `hold_expires_at <= now()` se expone como `disponible`.
- **Barrido** (cada minuto): persiste la liberación, escribe `stand_events`, marca el lead y encola el correo de nutrición N1.
- Al pasar a `reservado` se pone `hold_expires_at = NULL`.
- **Toma de un bloqueo vencido:** el `UPDATE` anterior sobrescribe `held_by_lead_id`, y con eso se perdería el titular anterior (sin evento de expiración y sin correo N1). Por eso, en la misma transacción y antes del `UPDATE`, se lee la fila con `SELECT ... FOR UPDATE`; si estaba `bloqueado_temporal` con `hold_expires_at <= now()`, se escribe el `stand_events` de expiración (motivo `expiracion`, lead anterior) y se encola N1 para ese lead con la misma clave de idempotencia que usa el barrido (`N1:{lead}:{stand}`).
- **Orden de bloqueo múltiple:** cuando una solicitud toma varios stands, los bloquea siempre en orden ascendente de `id`. Dos solicitudes que se cruzan sobre los mismos stands no pueden interbloquearse.

---

## 4. Modelo de datos

Convenciones: `uuid` como clave, `timestamptz` en UTC, `snake_case`, dinero `numeric(12,2)` con `currency`, baja lógica por estado, textos de estado con `CHECK`. `created_at`, `updated_at` en todas las tablas salvo que se indique.

### 4.1 Identidad y configuración

```
users
  id uuid PK, email citext UNIQUE, password_hash text, full_name text,
  role text CHECK (admin|ejecutivo|presidencia),
  status text CHECK (activo|bloqueado|inactivo) DEFAULT 'activo',
  must_change_password bool DEFAULT true, failed_logins int DEFAULT 0, locked_until timestamptz,
  last_login_at timestamptz

executive_profiles
  user_id uuid PK FK users, display_name text, job_title text, experience text,
  whatsapp_e164 text, public_email text, avatar_key text,
  accepts_assignments bool DEFAULT true, sales_goal numeric(12,2) NULL

refresh_tokens
  id uuid PK, user_id FK, token_hash text, expires_at, revoked_at, user_agent, ip

organization_settings
  key text PK, value jsonb, updated_by uuid, updated_at
  -- claves: org.profile (incluye nit), org.legal_fields, hold.minutes, hold.max_stands, alerts.reserved_inactive_days,
  --         alerts.new_lead_hours, business.hours, business.timezone, chat.limits,
  --         discount.exec_max_pct, outreach.defaults, legal.texts,
  --         pricing.currency, pricing.base_per_m2, stand.basic_benefits

events
  id uuid PK, name text, event_date date NULL, venue text, goals jsonb

sender_accounts
  id uuid PK, email text, provider text CHECK (gmail_api|smtp), credentials_encrypted bytea,
  daily_cap int, warmup_started_at timestamptz, status text CHECK (activa|pausada|error)

audit_log   (sin updated_at)
  id uuid PK, actor_user_id uuid NULL, actor_kind text CHECK (usuario|sistema|agente),
  action text, entity text, entity_id uuid, diff jsonb, ip inet, created_at
```

### 4.2 Inventario

```
zones      id uuid PK, name text UNIQUE CHECK (este|oeste|norte|sur)

stands
  id uuid PK, code text UNIQUE, zone_id FK, type text CHECK (interior|exterior),
  area_m2 numeric(6,2) DEFAULT 9, price_per_m2 numeric(10,2), currency text,
  status text CHECK (disponible|bloqueado_temporal|reservado|vendido) DEFAULT 'disponible',
  enabled bool DEFAULT true, hold_expires_at timestamptz NULL, held_by_lead_id uuid NULL,
  map_ref text, notes text

packages
  id uuid PK, name text, price numeric(12,2), currency text, benefits jsonb,
  applies_to text CHECK (interior|exterior|ambos), active bool, sort_order int,
  stands_count int DEFAULT 1
  -- price: precio total del paquete; incluye los stands que ocupa (stands_count) y NO se suma a su precio (ver 4.8)
  -- stands_count: cantidad de stands que ocupa el paquete (Oro 1, Platino 2, Diamante 4; 06 C13); editable por el administrador (06 C14)

stand_events   (sin updated_at)
  id uuid PK, stand_id FK, from_status text, to_status text,
  actor_kind text, actor_id uuid NULL, lead_id uuid NULL, reason text, created_at
```

### 4.3 Comercial

```
rubros     id uuid PK, name text UNIQUE, priority int, active bool

companies
  id uuid PK, legal_name text, normalized_name text, rubro_id FK NULL,
  country text, department text, city text, tax_id text NULL, website text,
  social jsonb, origin text CHECK (carga_ejecutivo|carga_admin|web|chat|whatsapp|campana|prospeccion),
  owner_executive_id uuid NULL FK users,
  contact_status text CHECK (con_contacto|sin_contacto) DEFAULT 'con_contacto',
  do_not_contact bool DEFAULT false,
  status text CHECK (sugerida|prospecto|en_gestion|cliente|descartada) DEFAULT 'prospecto',
  created_by uuid

contacts
  id uuid PK, company_id FK, full_name text, position text,
  email citext NULL, whatsapp_e164 text NULL, phone text NULL,
  is_primary bool, email_valid bool DEFAULT true

leads
  id uuid PK, code text UNIQUE (EMC-00001), company_id FK, contact_id FK NULL,
  executive_id FK users, stage text CHECK (nuevo|contactado|interesado|propuesta_enviada|
    negociacion|reservado|vendido|descartado) DEFAULT 'nuevo',
  origin text, interest_level text CHECK (bajo|medio|alto) NULL, message text,
  first_contact_at timestamptz NULL, last_activity_at timestamptz, next_action_at timestamptz NULL,
  discard_reason text NULL

lead_items
  id uuid PK, lead_id FK, stand_id FK, package_id FK NULL,
  price_snapshot jsonb, -- {stand_price, package_price, applied_price, currency}
  discount_pct numeric(5,2) DEFAULT 0, discount_reason text

activities
  id uuid PK, lead_id FK, user_id uuid NULL,
  type text CHECK (llamada|whatsapp|correo|reunion|nota|sistema),
  summary text, occurred_at timestamptz, next_action_at timestamptz NULL

reservations
  id uuid PK, lead_id FK, stand_id FK, package_id FK NULL, executive_id FK,
  status text CHECK (reservado|vendido|cancelado),
  reserved_at timestamptz, sold_at timestamptz NULL,
  total_amount numeric(12,2) NULL, advance_amount numeric(12,2) NULL, currency text,
  proof_key text NULL, contract_key text NULL, price_snapshot jsonb, notes text

assignment_history
  id uuid PK, lead_id FK, from_executive uuid NULL, to_executive uuid,
  reason text CHECK (auto|manual|reasignacion_masiva|bloqueo_ejecutivo), by_user uuid NULL

duplicate_candidates
  id uuid PK, company_a FK, company_b FK, score numeric(4,3), signals jsonb,
  status text CHECK (pendiente|vinculado|distinto|fusionado), resolved_by uuid NULL, resolved_at

imports       id uuid PK, user_id, filename text, total int, ok int, duplicates int, errors int, status text
import_rows   id uuid PK, import_id FK, row_number int, data jsonb, result text, error text

suppression_list
  id uuid PK, kind text CHECK (email|dominio|telefono), value text, reason text, source text,
  created_by uuid, UNIQUE (kind, value)
```

### 4.4 Comunicación

```
templates
  id uuid PK, kind text CHECK (constancia|invitacion|propuesta|contrato|nutricion),
  name text, channel text CHECK (pdf|correo_texto), layout_ref text NULL,
  is_default bool DEFAULT false, status text CHECK (borrador|activa|archivada),
  current_version_id uuid NULL

template_versions
  id uuid PK, template_id FK, version int, subject text NULL, body text,
  variables_used jsonb, created_by uuid, approved_by uuid NULL, UNIQUE (template_id, version)

layouts      id uuid PK, name text, theme jsonb (logo_key, colores, encabezado, pie), version int   -- el HTML y CSS viven en el repositorio: templates/layouts/expoinco/ (R8, ver 08)

documents
  id uuid PK, kind text, lead_id FK NULL, template_version_id FK, data_snapshot jsonb,
  extra_text text NULL, status text CHECK (borrador|en_revision|aprobado|enviado|anulado),
  file_key text NULL, created_by_kind text CHECK (agente|usuario|sistema), created_by uuid NULL,
  approved_by uuid NULL, approved_at, sent_at, code text UNIQUE, valid_until timestamptz NULL

campaigns
  id uuid PK, name text, plan_id uuid NULL, segment jsonb, template_version_id FK,
  sender_account_id FK, status text CHECK (borrador|programada|en_curso|pausada|finalizada|cancelada),
  daily_cap int, batch_size int, interval_min int, interval_max int, window jsonb, starts_at

outbound_messages
  id uuid PK, channel text CHECK (correo|whatsapp_link), company_id FK, contact_id FK NULL, lead_id FK NULL,
  campaign_id FK NULL, document_id FK NULL, kind text CHECK (invitacion|constancia|propuesta|contrato|nutricion|interno),
  to_address text, subject text, body text,
  status text CHECK (en_cola|enviando|enviado|fallido|cancelado|omitido),
  scheduled_at, sent_at, error text, attempts int DEFAULT 0, idempotency_key text UNIQUE,
  sender_account_id FK NULL, reply_to text NULL

conversations   id uuid PK, session_id text, lead_id uuid NULL, intent text, status text CHECK (abierta|derivada|cerrada)
chat_messages   id uuid PK, conversation_id FK, role text CHECK (usuario|asistente|sistema),
                content text, provider text NULL, model text NULL, tokens int NULL
faq_items       id uuid PK, question text, answer text, keywords text[], language text DEFAULT 'es', active bool,
                search tsvector GENERATED
announcements   id uuid PK, title text, body text, audience text CHECK (todos|ejecutivo),
                audience_user_id uuid NULL, priority text CHECK (normal|alta), starts_at, ends_at, published_by
announcement_reads  announcement_id FK, user_id FK, read_at timestamptz, PK (announcement_id, user_id)
notifications   id uuid PK, user_id FK, kind text, payload jsonb, channel text CHECK (panel|correo),
                read_at NULL, sent_at NULL
```

### 4.5 Agentes e IA

```
agent_configs
  agent_key text PK CHECK (atencion|prospeccion|contenido|difusion),
  enabled bool, mode text CHECK (automatico|aprobacion|apagado),
  system_prompt text, rules jsonb, model_profile text, params jsonb, version int, updated_by uuid

agent_config_versions   id uuid PK, agent_key, version int, snapshot jsonb, changed_by uuid, created_at

agent_runs
  id uuid PK, agent_key, trigger text, input jsonb, output jsonb,
  status text CHECK (ok|degradado|error|pendiente_aprobacion),
  provider text NULL, model text NULL, tokens_in int, tokens_out int, latency_ms int, error text NULL

approvals
  id uuid PK, entity_type text, entity_id uuid, requested_by_kind text,
  status text CHECK (pendiente|aprobado|rechazado), decided_by uuid NULL, decided_at, notes text

weekly_summaries
  id uuid PK, week_start date UNIQUE, metrics jsonb,
  generated_by_kind text CHECK (sistema|usuario), generated_by uuid NULL

prospect_suggestions
  id uuid PK, run_id FK NULL, data jsonb, source_url text NULL, source_excerpt text,
  status text CHECK (pendiente|aprobada|rechazada), reviewed_by uuid NULL

llm_providers   id uuid PK, name text CHECK (gemini|groq|openrouter), enabled bool, priority int,
                models jsonb, limits jsonb, status text, paused_until timestamptz NULL
llm_usage       provider text, model text, day date, requests int, tokens int, errors int, PK (provider, model, day)
```

### 4.6 Índices mínimos

```
stands (status, hold_expires_at)
companies USING gin (normalized_name gin_trgm_ops)
companies (owner_executive_id, status)
contacts (lower(email)); contacts (whatsapp_e164)
leads (executive_id, stage); leads (last_activity_at)
outbound_messages (status, scheduled_at); UNIQUE (idempotency_key)
activities (lead_id, occurred_at DESC)
faq_items USING gin (search)
audit_log (entity, entity_id, created_at DESC)
```

### 4.7 Reglas de integridad

- Un stand tiene a lo sumo una reserva activa (`reservado` o `vendido`): índice único parcial en `reservations (stand_id) WHERE status IN ('reservado','vendido')`.
- Un lead tiene siempre un ejecutivo.
- `do_not_contact = true` impide cualquier inserción en `outbound_messages` de tipo `invitacion` o `nutricion` (comprobado también por el servicio).
- Toda transición de stand escribe `stand_events` en la misma transacción.
- Los precios se copian a `price_snapshot` al ofrecer, reservar o vender.

### 4.8 Regla de precio (paquete y stand)

```
precio_aplicado = package.price                          si lead_items.package_id no es NULL
                = stands.area_m2 × stands.price_per_m2   si no hay paquete
total_linea     = precio_aplicado − descuento
total_lead      = suma de total_linea de todas las líneas
```

- El precio del paquete **no se suma** al de los stands: el paquete incluye los stands elegidos (uno o más según `stands_count`) y reemplaza sus precios.
- Un paquete solo puede elegirse si su `applies_to` admite el tipo de todos los stands que ocupa.
- Sin paquete, el stand incluye los beneficios de `stand.basic_benefits`; con paquete, los del paquete.
- El descuento se aplica sobre el precio aplicado; la moneda es la de `pricing.currency` ($us por defecto, editable por el administrador).
- Cambiar precios o paquetes no altera lo ya ofrecido: `price_snapshot` guarda `stand_price`, `package_price`, `applied_price` y `currency`.
- P21 resuelto (06 C13): un paquete ocupa N stands contiguos (Oro 1, Platino 2, Diamante 4). El precio del paquete es el precio total de esos stands con sus beneficios; no se suma al precio de los stands que ocupa. La solicitud con paquete bloquea todos sus stands en orden ascendente de `id` (AF-01 ya soporta 1..N stands).

---

## 5. Máquina de estados del stand

| De                 | A                  | Quién                              | Efecto                                                                                                                                                                                   |
| ------------------ | ------------------ | ---------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Disponible         | Bloqueado temporal | Sistema (formulario web)           | `hold_expires_at = now + 30 min`                                                                                                                                                         |
| Bloqueado temporal | Disponible         | Sistema (expiración) o ejecutivo   | Libera; si expiró, nutrición N1                                                                                                                                                          |
| Bloqueado temporal | Reservado          | Ejecutivo asignado                 | `hold_expires_at = NULL`                                                                                                                                                                 |
| Disponible         | Reservado          | Ejecutivo                          | Reserva directa                                                                                                                                                                          |
| Reservado          | Vendido            | Ejecutivo o administrador          | Exige monto y comprobante o contrato (el paquete, si lo hay)                                                                                                                             |
| Disponible         | Vendido            | Solo administrador (venta directa) | Para stands ya vendidos fuera del flujo web; crea o reutiliza la empresa, crea el lead en etapa Vendido con el ejecutivo elegido y la reserva en estado `vendido`; exige monto; auditado |
| Reservado          | Disponible         | Ejecutivo o administrador          | Lead a Descartado o a etapa anterior                                                                                                                                                     |
| Vendido            | Disponible         | Solo administrador, con motivo     | Cancelación auditada                                                                                                                                                                     |

Cualquier otra transición lanza un error de dominio.

---

## 6. Asignación equitativa

1. Candidatos: usuarios con rol ejecutivo, `status = activo` y `accepts_assignments = true`.
2. Carga = leads con `stage` fuera de `vendido` y `descartado`.
3. Se elige la menor carga; en empate, quien recibió el lead más antiguo.
4. `pg_advisory_xact_lock` evita asignaciones simultáneas al mismo ejecutivo.
5. Se registra en `assignment_history`.
6. Empresas sin contacto: mismo criterio; el ejecutivo las ve en «Seguimiento manual».
7. Si un ejecutivo es bloqueado o desactivado, sus oportunidades abiertas quedan marcadas para reasignación y el administrador recibe una alerta.
8. Al crear un lead para una empresa sin propietario, la empresa queda con `owner_executive_id` igual al ejecutivo asignado; así las solicitudes siguientes de esa empresa van al mismo ejecutivo.

---

## 7. Duplicados

Señales: correo exacto; mismo teléfono o WhatsApp normalizado; razón social normalizada (minúsculas, sin tildes, sin S.R.L., S.A., LTDA, etc.); similitud `pg_trgm` > 0.85 (configurable); NIT cuando exista. Resultado: fila en `duplicate_candidates`; el administrador decide. Nunca se fusiona automáticamente. Si una empresa existente ya pertenece a un ejecutivo y llega una solicitud pública, el lead se asigna a ese ejecutivo y se avisa al administrador.

---

## 8. Permisos

| Recurso                    | Administrador                                        | Ejecutivo                                              | Presidencia     | Público       |
| -------------------------- | ---------------------------------------------------- | ------------------------------------------------------ | --------------- | ------------- |
| Empresas, contactos, leads | Todo                                                 | Solo propios                                           | Lectura         | —             |
| Reservas y ventas          | Todo                                                 | Solo propias                                           | Lectura         | —             |
| Venta directa de stands    | Solo administrador                                   | —                                                      | —               | —             |
| Cartera importada          | Todas                                                | Solo la suya                                           | Lectura         | —             |
| Plano y stands             | Edita                                                | Lee estado; sin clientes ajenos                        | Lee             | Estado básico |
| Layout (tema)              | Edita el tema; el HTML y CSS están en el repositorio | —                                                      | —               | —             |
| Plantillas (contenido)     | Edita                                                | Solo lectura; agrega texto adicional en sus documentos | —               | —             |
| Agentes, prompts, ajustes  | Todo                                                 | —                                                      | —               | —             |
| Campañas                   | Todo                                                 | Invitaciones de su cartera                             | —               | —             |
| Reportes                   | Todos                                                | Solo los suyos                                         | Todos (lectura) | —             |
| Comunicados                | Publica                                              | Lee                                                    | Lee             | —             |
| Auditoría                  | Lee                                                  | —                                                      | —               | —             |

**Propio** significa: una empresa es propia si `owner_executive_id` es el ejecutivo; un lead, una reserva y sus documentos son propios si `executive_id` es el ejecutivo. El filtro por propietario se aplica en una única capa de repositorio. Cada recurso nuevo exige pruebas negativas entre ejecutivos.

---

## 9. API

Prefijo `/v1`. Errores `application/problem+json` con `code` estable. Paginación por cursor. Los POST públicos aceptan `Idempotency-Key`. Esquema OpenAPI generado; el cliente TypeScript se genera desde él.

### 9.1 Público (`/v1/public`, Turnstile y límite de tasa)

| Método | Ruta                          | Descripción                                                                                                 |
| ------ | ----------------------------- | ----------------------------------------------------------------------------------------------------------- |
| GET    | `/stands`                     | Estado básico de cada stand con ETag                                                                        |
| GET    | `/packages`                   | Paquetes activos                                                                                            |
| GET    | `/event`                      | Datos públicos del evento                                                                                   |
| POST   | `/requests`                   | Formulario: crea empresa, contacto, lead; asigna; bloquea; devuelve código, expiración, ejecutivo y enlaces |
| GET    | `/requests/{code}/constancia` | PDF por URL firmada                                                                                         |
| POST   | `/whatsapp-leads`             | Formulario corto; devuelve enlace `wa.me`                                                                   |
| POST   | `/chat`                       | Mensaje del chat; devuelve respuesta y acción de interfaz                                                   |
| POST   | `/chat/lead`                  | Datos confirmados por el cliente desde el chat                                                              |

### 9.2 Autenticación (`/v1/auth`)

`POST /login`, `POST /refresh`, `POST /logout`, `GET /me`, `POST /password/change`, `POST /password/forgot`, `POST /password/reset`.

### 9.3 Administrador (`/v1/admin`)

| Grupo                  | Rutas principales                                                                                                               |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| Usuarios               | `GET/POST /users`, `PATCH /users/{id}`, `POST /users/{id}/block`, `/unblock`, `/deactivate`, `/reset-password`                  |
| Ejecutivos             | `GET /executives` (con carga y métricas), `PATCH /executives/{id}/profile`                                                      |
| Ajustes                | `GET/PUT /settings/{key}`, `GET/POST /rubros`, `GET/PUT /event`                                                                 |
| Cuentas de envío       | `GET/POST /sender-accounts`, `POST /sender-accounts/{id}/test`                                                                  |
| Inventario             | `GET/POST /stands`, `PATCH /stands/{id}`, `POST /stands/{id}/transition`, `GET /stands/{id}/events`, CRUD `/packages`, `/zones` |
| Empresas               | `GET/POST /companies`, `PATCH /companies/{id}`, `POST /companies/{id}/do-not-contact`, `POST /companies/bulk-reassign`          |
| Importación            | `POST /imports`, `GET /imports/{id}`, `POST /imports/{id}/confirm`, `GET /imports/template`                                     |
| Duplicados             | `GET /duplicates`, `POST /duplicates/{id}/resolve` (`vincular`, `distinto`, `fusionar`)                                         |
| Oportunidades          | `GET /leads`, `GET /leads/{id}`, `POST /leads/{id}/reassign`                                                                    |
| Reservas               | `GET /reservations`, `POST /reservations/{id}/sell`, `/release`, `/cancel`, `POST /reservations/direct-sale`                    |
| Plantillas             | CRUD `/templates`, `/templates/{id}/versions`, `/templates/{id}/preview`, `GET/PUT /layouts/{id}/theme`                         |
| Documentos             | `GET /documents`, `POST /documents/{id}/approve`, `/reject`, `/send`                                                            |
| Campañas               | CRUD `/campaigns`, `POST /campaigns/{id}/preview`, `/test`, `/schedule`, `/pause`, `/resume`, `/cancel`                         |
| Exclusión              | `GET/POST/DELETE /suppression`                                                                                                  |
| Agentes                | `GET/PUT /agents/{key}`, `GET /agents/{key}/versions`, `POST /agents/{key}/test`, `GET /agent-runs`                             |
| Proveedores IA         | `GET/PUT /llm/providers`, `POST /llm/providers/{id}/test`, `GET /llm/usage`                                                     |
| Resumen semanal        | `GET /weekly-summaries`, `POST /weekly-summaries/generate`                                                                      |
| Prospección            | `POST /prospecting/extract`, `GET /prospecting/suggestions`, `POST /prospecting/suggestions/{id}/approve`, `/reject`            |
| Aprobaciones y alertas | `GET /approvals`, `GET /alerts`                                                                                                 |
| FAQ y chat             | CRUD `/faq`, `GET /conversations`, `GET /conversations/{id}`, `POST /conversations/{id}/to-lead`                                |
| Comunicados            | CRUD `/announcements`, `GET /announcements/{id}/reads`                                                                          |
| Reportes               | `GET /reports/{tipo}`, `GET /reports/{tipo}/export`                                                                             |
| Auditoría              | `GET /audit`                                                                                                                    |
| Dashboard              | `GET /dashboard`                                                                                                                |

### 9.4 Ejecutivo (`/v1/exec`, solo datos propios)

| Grupo         | Rutas principales                                                                                                                                                                                    |
| ------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Inicio        | `GET /home`, `GET /notifications`, `POST /notifications/{id}/read`, `GET /announcements`, `POST /announcements/{id}/read`                                                                            |
| Oportunidades | `GET /leads`, `GET /leads/{id}`, `PATCH /leads/{id}`, `POST /leads/{id}/activities`, `POST /leads/{id}/first-contact`, `POST /leads/{id}/stage`, `POST /leads/{id}/discard`                          |
| Precios       | `PATCH /leads/{id}/items/{item}` (descuento dentro del tope; si no, solicita aprobación)                                                                                                             |
| Cartera       | `GET/POST /companies`, `PATCH /companies/{id}`, `POST /imports`, `POST /imports/{id}/confirm`, `POST /companies/{id}/do-not-contact`                                                                 |
| Invitaciones  | `POST /companies/invite` (selección de la cartera; entra a la cola de Difusión)                                                                                                                      |
| Plano         | `GET /stands`                                                                                                                                                                                        |
| Reservas      | `POST /stands/{id}/reserve`, `POST /reservations/{id}/sell`, `POST /reservations/{id}/release`                                                                                                       |
| Documentos    | `POST /documents` (generar), `PATCH /documents/{id}` (texto adicional), `POST /documents/{id}/submit`, `POST /documents/{id}/send`, `GET /documents/{id}/download`, `GET /documents/{id}/share-link` |
| Plantillas    | `GET /templates`, `POST /templates/{id}/preview` (solo lectura; los ejecutivos no crean ni editan plantillas, R7)                                                                                    |
| Perfil        | `GET/PUT /profile`, `POST /password/change`                                                                                                                                                          |
| Reportes      | `GET /reports/{tipo}`                                                                                                                                                                                |

### 9.5 Presidencia (`/v1/presidencia`)

`GET /dashboard`, `GET /occupancy`, `GET /sales`, `GET /funnel`, `GET /executives`, `GET /reports/{tipo}`, `GET /reports/{tipo}/export`, `GET /announcements`. Todo de solo lectura.

### 9.6 Interno

Sin endpoints internos en la v1 (R5: n8n y webhooks retirados).

### 9.7 Eventos de dominio

`lead_creado`, `lead_asignado`, `stand_bloqueado`, `stand_liberado`, `stand_reservado`, `stand_vendido`, `venta_directa_registrada`, `documento_generado`, `documento_aprobado`, `documento_enviado`, `envio_fallido`, `campana_pausada`, `sugerencias_listas`, `proveedor_ia_agotado`. Son nombres para auditoría y registros; no hay webhooks salientes en la v1.

---

## 10. Router de IA

- **Perfiles por tarea** (`chat`, `extraccion`, `redaccion_corta`): lista ordenada de proveedor y modelo, guardada en `llm_providers`.
- **Selección:** primer proveedor habilitado, no pausado y con cuota disponible (`llm_usage`).
- **Fallos:** ante 429, timeout o error 5xx pasa al siguiente; tras N fallos seguidos (propuesta 3) el proveedor queda pausado unos minutos (disyuntor).
- **Salida:** JSON validado con Pydantic; un reintento; luego degradación definida por agente.
- **Timeouts:** 20 s por llamada (configurable).
- **Claves:** variables de entorno `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`; nunca en base ni en pantalla.
- **Registro:** cada llamada en `agent_runs` y `llm_usage`.
- **Sugerencia inicial de perfiles:** Groq para chat, Gemini para extracción larga, OpenRouter como respaldo. Los nombres de modelo son configuración, no código. Los límites gratuitos cambian con frecuencia (ver `07`): verificar en la consola de cada proveedor antes de fijar capacidades.
- **Capacidad propuesta del chat:** pruebas, 3–5 conversaciones simultáneas y ~100 mensajes/día; producción, 20 simultáneas y ~1.500 mensajes/día; 20 mensajes por IP cada 10 minutos.
- **Datos:** en pruebas, solo datos ficticios hacia proveedores gratuitos.

---

## 11. Seguridad

- Acceso de 15 minutos; refresh rotativo en cookie httpOnly; Argon2id; bloqueo temporal tras intentos fallidos; cambio de contraseña obligatorio en el primer ingreso.
- Rol por ruta con dependencia; filtro por propietario en repositorio; pruebas negativas.
- Público: Turnstile, honeypot, límite de tasa por IP y por correo, tamaño máximo de carga.
- Chat: sin herramientas de escritura, salida filtrada, defensa ante inyección de instrucciones.
- Credenciales de envío cifradas (Fernet); claves de LLM en entorno.
- Archivos: URL firmada con vencimiento; validación de tipo y tamaño.
- Plantillas: Jinja2 en sandbox con lista blanca de variables; WeasyPrint sin acceso a la red ni a archivos locales fuera del directorio de layouts (`url_fetcher` restringido).
- Auditoría de cambios de estado, reasignaciones, aprobaciones, cambios de prompts y exportaciones.
- Respaldos: `pg_dump` diario cifrado, retención 14–30 días, restauración probada antes del lanzamiento y luego mensual.
- CI con `pip-audit` y `npm audit`; HTTPS, cabeceras de seguridad y CORS estricto.

---

## 12. Entornos y despliegue

| Entorno    | Servicios                                                          | Notas                                                                                                        |
| ---------- | ------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------ |
| Local      | `api`, `worker`, `db`, `mailpit` (+ `minio` opcional)              | Datos ficticios; `.env` fuera de Git                                                                         |
| Pruebas    | Mismo Compose; opciones en `07-entornos-de-prueba-gratuitos.md`    | Condiciones verificadas el 29-nov-2026; nunca con clientes reales; panel y API bajo el mismo origen (ver 07) |
| Producción | VPS con Compose, Caddy, PostgreSQL con volumen, respaldos externos | Sitio estático en Hostinger                                                                                  |

- Migraciones Alembic antes de levantar la API; compatibles hacia atrás.
- `/health` y `/ready`; monitoreo externo; Sentry; logs JSON.
- Alertas al administrador por correo si el worker se detiene, la cola se atrasa, el correo falla o se agota un proveedor de IA.
- Prueba de carga (k6 o Locust) con 1 administrador, 4 ejecutivos, Presidencia y ~50 visitantes simultáneos, con foco en el bloqueo concurrente.

### 12.1 Variables de entorno

```
DATABASE_URL, JWT_SECRET, JWT_ACCESS_MINUTES=15, REFRESH_DAYS=14
ALLOWED_ORIGINS, PUBLIC_SITE_URL, PANEL_URL, API_URL
TURNSTILE_SECRET, FERNET_KEY, SIGNING_SECRET
GEMINI_API_KEY, GROQ_API_KEY, OPENROUTER_API_KEY
SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD   (pruebas; en producción se usa sender_accounts)
S3_ENDPOINT, S3_BUCKET, S3_KEY, S3_SECRET
SENTRY_DSN, TZ=America/La_Paz
```

---

## Anexo A. Datos iniciales publicados en el sitio actual (a verificar con EMC)

Fuente: https://www.expoinmobiliariayconstruccion.com/ consultado el 29 de noviembre de 2026. Son los textos tal como están publicados (no coinciden con el HTML EXPOINCO: P25, `08` §9); sirven de carga inicial (`stand.basic_benefits` y `packages`) y el administrador los confirma o corrige en el panel. Ver P20, P21 y P23.

**Tarifa del stand:** $us 98 / m²; stand de 9 m² (3 × 3 m); inversión estimada $us 882.

**Beneficios estándar del stand (`stand.basic_benefits`):**

- Estructura modular de aluminio perfil estándar
- Panel de fondo y laterales blancos
- Cenefa con nombre de la empresa
- Iluminación spot LED orientable
- 1 punto de toma eléctrica monofásica
- Acreditaciones para personal expositor
- Inclusión en catálogo y directorio web

**Paquetes (`packages`):**

| Paquete  | Precio    | Descripción                                                          | Beneficios publicados                                                                                                                                                                                                     |
| -------- | --------- | -------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Oro      | $us 2.500 | Para empresas que buscan una presencia destacada en pabellón.        | Stand de 9 m² en ubicación preferencial; logo en material gráfico y redes oficiales; menciones durante el evento; 3 credenciales para expositores                                                                         |
| Platino  | $us 4.500 | Máxima visibilidad y ubicación estratégica en accesos principales.   | Stand de 18 m² en esquina o acceso norte; logo destacado en pórtico principal; entrevista y cobertura en medios aliados; 6 credenciales + pases VIP para clientes; espacio en el ciclo de conferencias                    |
| Diamante | $us 7.500 | Copatrocinio oficial con presencia en todas las plataformas y sedes. | Isla central de 36 m² con diseño libre; presencia en medios nacionales e internacionales; participación en la Rueda de Negocios VIP; 10 credenciales + pases ilimitados; presencia en las ediciones de Santa Cruz y Miami |

**Zonas:** el sitio muestra p. ej. «Lateral Este · Sector Norte (Fila 1)» para el stand 01; la correspondencia con las zonas Este, Oeste, Norte y Sur del modelo se confirma al recibir el código del plano (P23).
