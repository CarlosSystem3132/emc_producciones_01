# Modelo de datos, permisos y API

## Plataforma Comercial EMC Expo El Alto 2027

Versión 1.3 · 1 de diciembre de 2026 · Arquitectura: `02`. Flujos: `06`. Variables de entorno: `08` §5.

---

## 1. Modelo de datos

Convenciones: `uuid` como clave, `timestamptz` en UTC, `snake_case`, dinero `numeric(12,2)` con `currency`, baja lógica por estado, textos de estado con `CHECK`, `created_at` y `updated_at` en todas las tablas salvo indicación.

### 1.1 Identidad y configuración

```
users
  id PK, email citext UNIQUE, password_hash, full_name,
  role CHECK (admin|ejecutivo|presidencia),
  status CHECK (activo|bloqueado|inactivo) DEFAULT 'activo',
  must_change_password bool DEFAULT true, failed_logins int DEFAULT 0,
  locked_until timestamptz, last_login_at

executive_profiles
  user_id PK FK users, display_name, job_title, experience, whatsapp_e164,
  public_email, avatar_key, accepts_assignments bool DEFAULT true, sales_goal numeric(12,2) NULL

refresh_tokens   id PK, user_id FK, token_hash, expires_at, revoked_at, user_agent, ip

organization_settings   key PK, value jsonb, updated_by, updated_at
  -- claves: org.profile (incluye nit), org.legal_fields, hold.minutes (30), hold.max_stands (4),
  --   alerts.reserved_inactive_days (7), alerts.new_lead_hours (4), business.hours, business.timezone,
  --   automation.window (lunes–sábado 08:00–20:00), chat.limits, discount.exec_max_pct (0),
  --   outreach.defaults, legal.texts, pricing.currency ($us), pricing.base_per_m2,
  --   pricing.payment_terms, pricing.proposal_validity, stand.basic_benefits,
  --   documents.approval (por tipo: constancia no, propuesta sí, invitación comercial no, contrato siempre)

events    id PK, name, event_date date NULL, venue, goals jsonb

sender_accounts
  id PK, email, status CHECK (activa|pausada|error), daily_cap int,
  warmup_started_at, n8n_credential text   -- nombre de la credencial SMTP en n8n; la API no guarda contraseñas

audit_log   (sin updated_at)
  id PK, actor_user_id NULL, actor_kind CHECK (usuario|sistema|agente),
  action, entity, entity_id, diff jsonb, ip inet, created_at
```

### 1.2 Inventario

```
zones   id PK, name UNIQUE CHECK (este|oeste|norte|sur)

stands
  id PK, code UNIQUE, zone_id FK, type CHECK (interior|exterior),
  area_m2 numeric(6,2) DEFAULT 9, price_per_m2 numeric(10,2), currency,
  status CHECK (disponible|bloqueado_temporal|reservado|vendido) DEFAULT 'disponible',
  enabled bool DEFAULT true, hold_expires_at NULL, held_by_lead_id NULL, map_ref, notes

packages
  id PK, name, price numeric(12,2), currency, benefits jsonb,
  applies_to CHECK (interior|exterior|ambos), active bool, sort_order int,
  stands_count int DEFAULT 1   -- Oro 1, Platino 2, Diamante 4; editable por el administrador

stand_events   (sin updated_at)
  id PK, stand_id FK, from_status, to_status, actor_kind, actor_id NULL,
  lead_id NULL, reason, created_at
```

### 1.3 Comercial

```
rubros   id PK, name UNIQUE, priority int, active bool

companies
  id PK, legal_name, normalized_name, rubro_id FK NULL, country, department, city,
  tax_id NULL, website, social jsonb,
  origin CHECK (carga_ejecutivo|carga_admin|web|chat|whatsapp|campana|prospeccion),
  owner_executive_id NULL FK users,
  contact_status CHECK (con_contacto|sin_contacto) DEFAULT 'con_contacto',
  do_not_contact bool DEFAULT false,
  status CHECK (sugerida|prospecto|en_gestion|cliente|descartada) DEFAULT 'prospecto',
  created_by

contacts
  id PK, company_id FK, full_name, position, email citext NULL,
  whatsapp_e164 NULL, phone NULL, is_primary bool, email_valid bool DEFAULT true

leads
  id PK, code UNIQUE (EMC-00001), company_id FK, contact_id FK NULL, executive_id FK users,
  stage CHECK (nuevo|contactado|interesado|propuesta_enviada|negociacion|reservado|vendido|descartado)
    DEFAULT 'nuevo',
  origin, interest_level CHECK (bajo|medio|alto) NULL, message,
  first_contact_at NULL, last_activity_at, next_action_at NULL, discard_reason NULL

lead_items
  id PK, lead_id FK, stand_id FK, package_id FK NULL, package_group_id uuid NULL,
  price_snapshot jsonb,   -- {stand_price, package_price, applied_price, currency}
  discount_pct numeric(5,2) DEFAULT 0, discount_reason

activities
  id PK, lead_id FK, user_id NULL, type CHECK (llamada|whatsapp|correo|reunion|nota|sistema),
  summary, occurred_at, next_action_at NULL

reservations
  id PK, lead_id FK, stand_id FK, package_id FK NULL, executive_id FK,
  status CHECK (reservado|vendido|cancelado), reserved_at, sold_at NULL,
  total_amount numeric(12,2) NULL, advance_amount numeric(12,2) NULL, currency,
  proof_key NULL, contract_key NULL, price_snapshot jsonb, notes

assignment_history
  id PK, lead_id FK, from_executive NULL, to_executive,
  reason CHECK (auto|manual|reasignacion_masiva|bloqueo_ejecutivo), by_user NULL

duplicate_candidates
  id PK, company_a FK, company_b FK, score numeric(4,3), signals jsonb,
  status CHECK (pendiente|vinculado|distinto|fusionado), resolved_by NULL, resolved_at

imports       id PK, user_id, filename, total, ok, duplicates, errors, status
import_rows   id PK, import_id FK, row_number, data jsonb, result, error

suppression_list
  id PK, kind CHECK (email|dominio|telefono), value, reason, source, created_by, UNIQUE (kind, value)
```

### 1.4 Comunicación

```
templates
  id PK, kind CHECK (constancia|invitacion|invitacion_comercial|propuesta|contrato|nutricion),
  name, channel CHECK (pdf|correo_texto), layout_ref NULL, is_default bool,
  status CHECK (borrador|activa|archivada), current_version_id NULL

template_versions
  id PK, template_id FK, version int, subject NULL, body, variables_used jsonb,
  created_by, approved_by NULL, UNIQUE (template_id, version)
  -- body: lista de bloques {id, tipo (texto|texto_formato|clausula), contenido, locked}

layouts   id PK, name, theme jsonb (logo_key, colores, encabezado, pie), version int
  -- el HTML y CSS viven en el repositorio: templates/layouts/expoinco/

documents
  id PK, kind, lead_id FK NULL, company_id FK, template_version_id FK, data_snapshot jsonb,
  edited_blocks jsonb NULL,
  status CHECK (borrador|en_revision|aprobado|enviado|anulado), file_key NULL,
  created_by_kind CHECK (agente|usuario|sistema), created_by NULL,
  approved_by NULL, approved_at, sent_at, code UNIQUE, valid_until NULL

campaigns
  id PK, name, segment jsonb, template_version_id FK, sender_account_id FK,
  status CHECK (borrador|programada|en_curso|pausada|finalizada|cancelada),
  daily_cap, batch_size, interval_min, interval_max, window jsonb, followup_days NULL, starts_at

outbound_messages
  id PK, channel CHECK (correo|whatsapp_link), company_id FK NULL (NULL en mensajes internos),
  contact_id FK NULL, lead_id FK NULL,
  campaign_id FK NULL, document_id FK NULL,
  kind CHECK (invitacion|constancia|propuesta|contrato|nutricion|interno),
  to_address, subject, body, reply_to NULL, sender_account_id FK NULL,
  status CHECK (en_cola|enviando|enviado|fallido|cancelado|omitido),
  scheduled_at, sent_at, error, attempts int DEFAULT 0,
  claim_token uuid NULL, claimed_at NULL, idempotency_key UNIQUE

conversations   id PK, session_id, lead_id NULL, intent, status CHECK (abierta|derivada|cerrada)
chat_messages   id PK, conversation_id FK, role CHECK (usuario|asistente|sistema), content,
                provider NULL, model NULL, tokens NULL
faq_items       id PK, question, answer, keywords text[], language DEFAULT 'es', active bool,
                search tsvector GENERATED
announcements   id PK, title, body, audience CHECK (todos|ejecutivo), audience_user_id NULL,
                priority CHECK (normal|alta), starts_at, ends_at, published_by
announcement_reads   announcement_id FK, user_id FK, read_at, PK (announcement_id, user_id)
notifications   id PK, user_id FK, kind, payload jsonb, channel CHECK (panel|correo),
                dedup_key text UNIQUE NULL, read_at NULL, sent_at NULL
```

Las alertas (`06` §3, AF-12) son filas de `notifications` con `dedup_key`; las alertas de sistema se crean para cada administrador.

### 1.5 Automatización, agentes e IA

```
automation_runs   id PK, workflow, status CHECK (ok|error), processed int, detail jsonb, created_at

agent_configs
  agent_key PK CHECK (atencion|prospeccion|contenido|difusion), enabled bool,
  mode CHECK (automatico|aprobacion|apagado), system_prompt, rules jsonb,
  model_profile, params jsonb, version int, updated_by

agent_config_versions   id PK, agent_key, version int, snapshot jsonb, changed_by, created_at

agent_runs
  id PK, agent_key, trigger, input jsonb, output jsonb,
  status CHECK (en_proceso|ok|degradado|error|pendiente_aprobacion),
  provider NULL, model NULL, tokens_in, tokens_out, latency_ms, error NULL

approvals   id PK, entity_type, entity_id, requested_by_kind,
            status CHECK (pendiente|aprobado|rechazado), decided_by NULL, decided_at, notes

weekly_summaries   id PK, week_start date UNIQUE, metrics jsonb,
                   generated_by_kind CHECK (sistema|usuario), generated_by NULL

prospect_suggestions   id PK, run_id FK NULL, data jsonb, source_url NULL, source_excerpt,
                       status CHECK (pendiente|aprobada|rechazada), reviewed_by NULL

llm_providers   id PK, name CHECK (gemini|groq|openrouter), enabled bool, priority int,
                models jsonb, limits jsonb, status, paused_until NULL
llm_usage       provider, model, day date, requests, tokens, errors, PK (provider, model, day)
```

### 1.6 Índices mínimos

```
stands (status, hold_expires_at)
companies USING gin (normalized_name gin_trgm_ops); companies (owner_executive_id, status)
contacts (lower(email)); contacts (whatsapp_e164)
leads (executive_id, stage); leads (last_activity_at)
outbound_messages (status, scheduled_at); outbound_messages (idempotency_key) UNIQUE
notifications (dedup_key) UNIQUE
activities (lead_id, occurred_at DESC)
faq_items USING gin (search)
audit_log (entity, entity_id, created_at DESC)
automation_runs (workflow, created_at DESC)
```

### 1.7 Reglas de integridad

- Un stand tiene a lo sumo una reserva activa: índice único parcial en `reservations (stand_id) WHERE status IN ('reservado','vendido')`.
- Un lead siempre tiene ejecutivo.
- `do_not_contact = true` impide insertar en `outbound_messages` mensajes de tipo `invitacion` o `nutricion` (también lo comprueba el servicio).
- Toda transición de stand escribe `stand_events` y `audit_log` en la misma transacción.
- Los precios se copian a `price_snapshot` al ofrecer, reservar o vender.

### 1.8 Regla de precio (paquete y stand)

```
precio_aplicado = package.price                          si hay paquete (una vez por grupo de stands)
                = stands.area_m2 × stands.price_per_m2   si no hay paquete
total_linea     = precio_aplicado − descuento
total_lead      = suma de total_linea
```

- El paquete **no se suma** al precio de los stands: incluye los `stands_count` stands del grupo y reemplaza sus precios.
- Un paquete ocupa `stands_count` stands del mismo tipo y zona; todos los stands del grupo comparten `package_group_id`. El precio del paquete se registra en la línea principal del grupo (código de stand menor) y las demás líneas llevan `applied_price = 0`. La contigüidad física la confirma el ejecutivo al reservar.
- Un paquete solo puede elegirse si su `applies_to` admite el tipo de sus stands.
- Sin paquete rigen los beneficios de `stand.basic_benefits`; con paquete, los del paquete.
- El descuento se aplica sobre el precio aplicado; moneda de `pricing.currency`.
- Cambiar precios o paquetes no altera lo ya ofrecido (`price_snapshot`).

---

## 2. Máquina de estados del stand

| De | A | Quién | Efecto |
|---|---|---|---|
| Disponible | Bloqueado temporal | Sistema (formulario web) | `hold_expires_at = now + 30 min` |
| Bloqueado temporal | Disponible | Sistema (expiración) o ejecutivo | Libera; si expiró, nutrición N1 |
| Bloqueado temporal | Reservado | Ejecutivo asignado | `hold_expires_at = NULL` |
| Disponible | Reservado | Ejecutivo | Reserva directa |
| Reservado | Vendido | Ejecutivo o administrador | Exige monto; comprobante si hay anticipo |
| Disponible | Vendido | Solo administrador (venta directa) | Crea o reutiliza empresa; lead en Vendido con el ejecutivo elegido; reserva `vendido`; exige monto; auditado |
| Reservado | Disponible | Ejecutivo o administrador | Reserva `cancelado`; lead a Descartado o etapa anterior |
| Vendido | Disponible | Solo administrador, con motivo | Cancelación auditada |

Cualquier otra transición lanza un error de dominio.

---

## 3. Asignación equitativa

1. Candidatos: rol ejecutivo, `status = activo`, `accepts_assignments = true` y WhatsApp válido.
2. Carga = leads con `stage` fuera de `vendido` y `descartado`.
3. Se elige la menor carga; en empate, quien recibió su último lead hace más tiempo.
4. `pg_advisory_xact_lock` evita asignaciones simultáneas.
5. Se registra en `assignment_history`.
6. Empresas sin contacto: mismo criterio; el ejecutivo las ve en «Seguimiento manual».
7. Si un ejecutivo es bloqueado o desactivado, sus oportunidades abiertas quedan marcadas para reasignación y el administrador recibe una alerta.
8. Al crear un lead para una empresa sin propietario, `owner_executive_id` queda igual al ejecutivo asignado; las solicitudes siguientes de esa empresa van al mismo ejecutivo.
9. Sin candidatos: el lead queda sin asignar y se crea una alerta crítica para el administrador.

## 4. Duplicados

Señales: correo exacto; teléfono o WhatsApp normalizado igual; razón social normalizada (minúsculas, sin tildes, sin S.R.L., S.A., LTDA…); similitud `pg_trgm` > 0,85 (configurable); NIT cuando exista. Resultado: fila en `duplicate_candidates`; decide el administrador; nunca se fusiona automáticamente. Si la empresa existente ya pertenece a un ejecutivo y llega una solicitud pública, el lead se asigna a ese ejecutivo y se avisa al administrador.

---

## 5. Permisos

| Recurso | Administrador | Ejecutivo | Presidencia | Público |
|---|---|---|---|---|
| Empresas, contactos, leads | Todo | Solo propios | Lectura | — |
| Reservas y ventas | Todo | Solo propias | Lectura | — |
| Venta directa | Sí | — | — | — |
| Cartera importada | Todas | Solo la suya | Lectura | — |
| Plano y stands | Edita | Lee estado; sin clientes ajenos | Lee | Estado básico |
| Layout (tema) | Edita el tema | — | — | — |
| Plantillas | Edita | Solo lectura; edita el texto de sus documentos | — | — |
| Documentos | Todos | Solo de su cartera | Lectura | — |
| Agentes, prompts, ajustes | Todo | — | — | — |
| Campañas | Todo | Invitaciones de su cartera | — | — |
| Reportes | Todos | Solo los suyos | Todos (lectura) | — |
| Comunicados | Publica | Lee | Lee | — |
| Auditoría | Lee | — | — | — |

**Propio:** una empresa es propia si `owner_executive_id` es el ejecutivo; un lead, una reserva y sus documentos son propios si `executive_id` es el ejecutivo. El filtro por propietario se aplica en una única capa de repositorio. Cada recurso nuevo exige pruebas negativas entre ejecutivos.

---

## 6. API

Prefijo `/v1`. Errores `application/problem+json` con `code` estable. Paginación por cursor. Los POST públicos aceptan `Idempotency-Key`. OpenAPI generado; el cliente TypeScript se genera desde él.

### 6.1 Público (`/v1/public`, Turnstile y límite de tasa)

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/stands` | Estado básico de cada stand, con ETag |
| GET | `/packages` | Paquetes activos |
| GET | `/event` | Datos públicos del evento |
| GET | `/rubros` | Rubros activos (`id`, `name`) para el selector del formulario (docs/03 §1.2); el CRUD sigue en `/v1/admin/settings/rubros` |
| POST | `/requests` | Formulario: crea empresa, contacto y lead; asigna; bloquea; devuelve código, expiración, ejecutivo y enlaces |
| GET | `/requests/{code}/constancia` | PDF por URL firmada |
| POST | `/whatsapp-leads` | Formulario corto; devuelve enlace `wa.me` |
| POST | `/chat` | Mensaje del chat; devuelve respuesta y acción de interfaz |
| POST | `/chat/lead` | Datos confirmados por el cliente desde el chat |

### 6.2 Autenticación (`/v1/auth`)

`POST /login`, `/refresh`, `/logout`, `GET /me`, `POST /password/change`, `/password/forgot`, `/password/reset`.

`/password/forgot` responde siempre con el mismo mensaje (exista o no el correo) y
encola el enlace firmado (`SIGNING_SECRET`, vigencia 1 h) en `outbound_messages`;
`/password/reset` aplica la contraseña, la marca como ya configurada y revoca las
sesiones. Ambas limitan la tasa por IP.

### 6.3 Administrador (`/v1/admin`)

| Grupo | Rutas principales |
|---|---|
| Usuarios | `GET/POST /users`, `PATCH /users/{id}`, `POST /users/{id}/block`, `/unblock`, `/deactivate`, `/reset-password` |
| Ejecutivos | `GET /executives` (carga y métricas), `PATCH /executives/{id}/profile`, `GET /executives/{id}/performance` |
| Asignación | `GET /assignment`, `POST /assignment/redistribute` |
| Ajustes | `GET/PUT /settings/{key}`, `GET/POST /rubros`, `GET/PUT /event` |
| Cuentas de envío | `GET/POST /sender-accounts`, `POST /sender-accounts/{id}/test` (encola un mensaje `interno`) |
| Inventario | `GET/POST /stands`, `PATCH /stands/{id}`, `POST /stands/{id}/transition`, `GET /stands/{id}/events`, `POST /stands/bulk-price`, CRUD `/packages`, `/zones` |
| Empresas | `GET/POST /companies`, `PATCH /companies/{id}`, `POST /companies/{id}/do-not-contact`, `POST /companies/bulk-reassign` |
| Importación | `POST /imports`, `GET /imports/{id}`, `POST /imports/{id}/confirm`, `GET /imports/template` |
| Duplicados | `GET /duplicates`, `POST /duplicates/{id}/resolve` (`vincular`, `distinto`, `fusionar`, `revision`) |
| Oportunidades | `GET /leads`, `GET /leads/{id}`, `POST /leads/{id}/reassign`; mismas acciones que `/v1/exec/leads/{id}/*` sin filtro de propietario |
| Reservas | `GET /reservations`, `POST /reservations/{id}/sell`, `/release`, `/cancel`, `POST /reservations/direct-sale` |
| Plantillas | CRUD `/templates`, `/templates/{id}/versions`, `/templates/{id}/preview`, `GET/PUT /layouts/{id}/theme` |
| Documentos | `GET /documents`, `POST /documents`, `PATCH /documents/{id}`, `POST /documents/{id}/approve`, `/reject`, `/send`, `/void`, `GET /documents/{id}/download` |
| Campañas | CRUD `/campaigns`, `POST /campaigns/{id}/preview`, `/test`, `/schedule`, `/pause`, `/resume`, `/cancel`; `GET /outbound`, `POST /outbound/{id}/cancel` |
| Exclusión | `GET/POST/DELETE /suppression` |
| Agentes | `GET/PUT /agents/{key}`, `GET /agents/{key}/versions`, `POST /agents/{key}/test`, `GET /agent-runs` |
| Proveedores IA | `GET/PUT /llm/providers`, `POST /llm/providers/{id}/test`, `GET /llm/usage` |
| Resumen semanal | `GET /weekly-summaries`, `POST /weekly-summaries/generate` |
| Prospección | `POST /prospecting/extract`, `GET /prospecting/runs/{id}`, `GET /prospecting/suggestions`, `POST /prospecting/suggestions/{id}/approve`, `/reject` |
| Aprobaciones y alertas | `GET /approvals`, `GET /alerts` |
| FAQ y chat | CRUD `/faq`, `GET /conversations`, `GET /conversations/{id}`, `POST /conversations/{id}/to-lead` |
| Comunicados | CRUD `/announcements`, `GET /announcements/{id}/reads` |
| Reportes | `GET /reports/{tipo}`, `GET /reports/{tipo}/export` |
| Auditoría | `GET /audit` |
| Dashboard | `GET /dashboard` |

### 6.4 Ejecutivo (`/v1/exec`, solo datos propios)

| Grupo | Rutas principales |
|---|---|
| Inicio | `GET /home`, `GET /notifications`, `POST /notifications/{id}/read`, `GET /announcements`, `POST /announcements/{id}/read` |
| Oportunidades | `GET /leads`, `GET /leads/{id}`, `GET /leads/{id}/timeline` (actividades, etapas, documentos, envíos y avisos del sistema), `PATCH /leads/{id}`, `POST /leads/{id}/activities`, `/first-contact`, `/stage`, `/discard` |
| Precios | `PATCH /leads/{id}/items/{item}` (descuento dentro del tope; si no, solicita aprobación) |
| Cartera | `GET/POST /companies`, `PATCH /companies/{id}`, `POST /imports`, `POST /imports/{id}/confirm`, `POST /companies/{id}/do-not-contact` |
| Invitaciones | `POST /companies/invite` (selección de la cartera; entra a la cola de Difusión) |
| Plano | `GET /stands` |
| Reservas | `POST /stands/{id}/reserve`, `POST /reservations/{id}/sell`, `/release` |
| Documentos | `POST /documents`, `PATCH /documents/{id}`, `POST /documents/{id}/submit`, `/send`, `GET /documents/{id}/download`, `/share-link` |
| Plantillas | `GET /templates`, `POST /templates/{id}/preview` (solo lectura) |
| Perfil | `GET/PUT /profile`, `POST /password/change` |
| Reportes | `GET /reports/{tipo}` |

### 6.5 Presidencia (`/v1/presidencia`, solo lectura)

`GET /dashboard`, `/occupancy`, `/sales`, `/funnel`, `/executives`, `/reports/{tipo}`, `/reports/{tipo}/export`, `/announcements`.

### 6.6 Interna para n8n (`/v1/internal`)

Todas exigen `X-Internal-Key` (401 sin ella), son idempotentes y registran una fila en `automation_runs`. Responden `200` con JSON.

| Método | Ruta | Cuerpo | Respuesta | Usa |
|---|---|---|---|---|
| POST | `/holds/alert` | `{lead_id, stand_ids}` | `{created}` | `holds_timer` |
| POST | `/holds/expire` | — | `{released}` | `holds_timer`, `holds_sweep` |
| POST | `/outbound/claim` | `{limit}` | `[{id, claim_token, to, subject, body, reply_to, sender:{email, n8n_credential}, document_id}]` | `dispatch_outbound` |
| GET | `/documents/{id}/pdf?claim_token=` | — | `application/pdf` | `dispatch_outbound` |
| POST | `/outbound/{id}/result` | `{claim_token, status: enviado\|fallido, error}` | `{status, next_attempt_at}` | `dispatch_outbound` |
| POST | `/alerts/run` | `{type}` | `{created}` | `alerts` |
| POST | `/alerts/system` | `{workflow, message}` | `{created}` | `error_notify` |
| POST | `/campaigns/followups` | — | `{scheduled}` | `followups_n2` |
| POST | `/imports/{id}/classify` | `{batch}` | `{classified, pending}` | `import_classify` |
| POST | `/prospecting/{run}/fetch` | `{url}` | `{ok, chars}` | `prospecting_extract` |
| POST | `/prospecting/{run}/extract` | — | `{suggestions}` | `prospecting_extract` |
| POST | `/summaries/weekly` | `{week_start?}` | `{id}` | `weekly_summary` |
| GET | `/health` | — | `{db, n8n_heartbeat, backlog, senders, llm, backup}` | `health_check` |
| GET | `/backups/status` | — | `{last_backup_at, age_hours}` | `backup_check` |
| POST | `/cleanup` | — | `{tokens, links, chats}` | `cleanup` |

Valores de `type` en `/alerts/run`: `lead_sin_contacto`, `oportunidad_sin_actividad`, `reserva_inactiva`, `documento_en_revision`, `descuento_pendiente`.

Rutas públicas de salud: `GET /health` (sin tocar la base), `GET /ready` (con base) y `GET /health/automation` (devuelve solo `ok` o `error` según el latido de n8n; lo consulta cron-job.org fuera de la ventana operativa).

**Webhooks API → n8n** (`X-Webhook-Secret`, solo identificadores):

| Webhook | Cuerpo | Workflow |
|---|---|---|
| `hold-created` | `{lead_id, stand_ids, expires_at}` | `holds_timer` |
| `outbound-ready` | `{count}` | `dispatch_outbound` |
| `import-confirmed` | `{import_id}` | `import_classify` |
| `prospecting-run` | `{run_id}` | `prospecting_extract` |

### 6.7 Eventos de dominio

`lead_creado`, `lead_asignado`, `stand_bloqueado`, `stand_liberado`, `stand_reservado`, `stand_vendido`, `venta_directa_registrada`, `documento_generado`, `documento_aprobado`, `documento_enviado`, `envio_fallido`, `campana_pausada`, `sugerencias_listas`, `proveedor_ia_agotado`. Son nombres para auditoría y registros; los únicos mensajes salientes hacia n8n son los webhooks de §6.6.

---

## 7. Router de IA

- **Perfiles por tarea** (`chat`, `extraccion`, `redaccion_corta`): lista ordenada de proveedor y modelo en `llm_providers`.
- **Selección:** primer proveedor habilitado, no pausado y con cuota disponible (`llm_usage`).
- **Fallos:** ante 429, timeout o 5xx pasa al siguiente; tras 3 fallos seguidos el proveedor se pausa 5 minutos (disyuntor).
- **Salida:** JSON validado con Pydantic; un reintento; luego degradación definida por agente.
- **Timeout:** 20 s por llamada (configurable).
- **Claves:** `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY` en variables de entorno; nunca en base ni en pantalla.
- **Registro:** cada llamada en `agent_runs` y `llm_usage`.
- **Perfiles iniciales:** Groq para chat, Gemini para extracción larga, OpenRouter como respaldo. Los nombres de modelo son configuración, no código. Los límites gratuitos cambian: se consultan en la consola de cada proveedor y se registran en `llm_providers.limits`.
- **Capacidad del chat:** pruebas 3–5 conversaciones simultáneas y ~100 mensajes/día; producción 20 simultáneas y ~1.500 mensajes/día; 20 mensajes por IP cada 10 minutos.
- **Datos:** con proveedores gratuitos solo se envían datos ficticios.

---

## 8. Seguridad

- Acceso de 15 minutos; refresh rotativo en cookie httpOnly; Argon2id; bloqueo de 15 minutos tras 5 intentos fallidos; cambio de contraseña obligatorio en el primer ingreso.
- Rol por ruta con dependencia; filtro por propietario en repositorio; pruebas negativas.
- Público: Turnstile, honeypot, límite de tasa por IP y por correo, tamaño máximo de carga.
- Chat: sin herramientas de escritura, salida filtrada, defensa ante inyección de instrucciones.
- Interna: `X-Internal-Key` en tiempo constante; webhooks con `X-Webhook-Secret`; n8n sin acceso a la base de la aplicación; la API nunca abre conexiones SMTP; credenciales SMTP solo en n8n; claves de LLM en entorno.
- Archivos: URL firmada con vencimiento; validación de tipo y tamaño.
- Plantillas: Jinja2 en sandbox con lista blanca de variables; WeasyPrint con `url_fetcher` restringido al directorio de layouts, sin red (`07` §7).
- Auditoría de cambios de estado, reasignaciones, aprobaciones, cambios de prompts y exportaciones.
- Respaldos: `pg_dump` diario cifrado a R2, retención 14–30 días, restauración probada antes del lanzamiento y luego mensual (`06` AF-17).
- CI con `pip-audit` y `npm audit`; HTTPS, cabeceras de seguridad y CORS estricto.
