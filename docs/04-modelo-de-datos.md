# Modelo de datos, permisos y API

## Plataforma Comercial EMC Expo El Alto 2027

Versión 1.4 · 3 de diciembre de 2026 · Arquitectura: `02`. Flujos: `06`. Variables de entorno: `08` §5.

---

## 1. Modelo de datos

Convenciones: `uuid` como clave, `timestamptz` UTC, `snake_case`, dinero `numeric(12,2)` con `currency`, baja lógica por estado, estados con `CHECK`, `created_at` y `updated_at` en todas las tablas salvo indicación.

### 1.1 Identidad y configuración

```
users   id PK, email citext UNIQUE, password_hash, full_name,
        role CHECK (admin|ejecutivo|presidencia),
        status CHECK (activo|bloqueado|inactivo), must_change_password bool,
        failed_logins int, locked_until, last_login_at
executive_profiles   user_id PK FK, display_name, job_title, experience, whatsapp_e164,
                     public_email, avatar_key, accepts_assignments bool, sales_goal NULL
refresh_tokens       id PK, user_id FK, token_hash, expires_at, revoked_at, user_agent, ip
events               id PK, name, event_date, venue, goals jsonb
sender_accounts      id PK, email, status CHECK (activa|pausada|error), daily_cap,
                     warmup_started_at, n8n_credential   -- la API no guarda contraseñas SMTP
audit_log (sin updated_at)   id PK, actor_user_id NULL, actor_kind CHECK (usuario|sistema),
                             action, entity, entity_id, diff jsonb, ip, created_at

organization_settings   key PK, value jsonb, updated_by
  claves: org.profile (incluye nit) · org.legal_fields · hold.minutes (30) · hold.max_stands (3)
          alerts.new_lead_hours (4) · alerts.inactive_days (7) · business.hours · business.timezone
          automation.window (lunes–sábado 08:00–20:00) · discount.exec_max_pct (0)
          pricing.currency ($us) · pricing.base_per_m2 · pricing.payment_terms · pricing.proposal_validity
          stand.basic_benefits · legal.texts
          invitations.mode (automatico|manual) · invitations.wait_hours (24)
          invitations.sending (lote 8–12, intervalo 20–40 min, ventana 08:30–18:00 lunes–sábado)
          chat.config (habilitado, prompt, reglas, límites, mensaje sin IA)
```

### 1.2 Inventario

```
zones   id PK, name UNIQUE CHECK (este|oeste|norte|sur)

stands  id PK, code UNIQUE, zone_id FK, type CHECK (interior|exterior),
        area_m2 numeric(6,2) DEFAULT 9, price_per_m2 numeric(10,2), currency,
        status CHECK (disponible|bloqueado_temporal|reservado|vendido) DEFAULT 'disponible',
        enabled bool DEFAULT true, hold_expires_at NULL, held_by_lead_id NULL,
        map_ref,   -- id del elemento del plano SVG de la página
        notes

packages  id PK, name, price numeric(12,2), currency, benefits jsonb,
          applies_to CHECK (interior|exterior|ambos), active bool, sort_order
          -- un paquete = un stand; el precio reemplaza al del stand

stand_events (sin updated_at)   id PK, stand_id FK, from_status, to_status,
                                actor_kind, actor_id NULL, lead_id NULL, reason, created_at
```

El precio del stand es `area_m2 × price_per_m2`. Stands y paquetes se crean, editan y habilitan desde el panel; el sitio los lee de la API.

### 1.3 Comercial

```
rubros   id PK, name UNIQUE, priority, active bool

companies  id PK, legal_name, normalized_name, rubro_id FK, country, department NULL, city NULL,
           tax_id NULL, website NULL, social jsonb,
           origin CHECK (carga_ejecutivo|carga_admin|web|chat|whatsapp),
           owner_executive_id NULL FK users,
           contact_status CHECK (con_contacto|sin_contacto),
           do_not_contact bool DEFAULT false,
           status CHECK (prospecto|en_gestion|cliente|descartada) DEFAULT 'prospecto',
           invited_at NULL, created_by

contacts   id PK, company_id FK, full_name NULL, position NULL, email citext NULL,
           whatsapp_e164 NULL, phone NULL, is_primary bool, email_valid bool DEFAULT true

leads      id PK, code UNIQUE (EMC-00001), company_id FK, contact_id FK NULL, executive_id FK,
           stage CHECK (nuevo|contactado|interesado|propuesta_enviada|negociacion|reservado|vendido|descartado),
           origin, message, first_contact_at NULL, last_activity_at, next_action_at NULL, discard_reason NULL

lead_items  id PK, lead_id FK, stand_id FK, package_id FK NULL,
            list_price numeric, final_price numeric, discount_pct numeric(5,2),
            price_snapshot jsonb   -- {stand_price, package_price, applied_price, currency}

activities  id PK, lead_id FK NULL, company_id FK, user_id NULL,
            type CHECK (llamada|whatsapp|correo|reunion|nota|sistema), summary, occurred_at, next_action_at NULL

reservations  id PK, lead_id FK, stand_id FK, package_id FK NULL, executive_id FK,
              status CHECK (reservado|vendido|cancelado), reserved_at, sold_at NULL,
              total_amount NULL, advance_amount NULL, currency, proof_key NULL, contract_key NULL,
              price_snapshot jsonb, notes

assignment_history  id PK, lead_id FK, from_executive NULL, to_executive,
                    reason CHECK (auto|manual|reasignacion_masiva|bloqueo_ejecutivo), by_user NULL

duplicate_candidates  id PK, company_a FK, company_b FK, score, signals jsonb,
                      status CHECK (pendiente|vinculado|distinto|fusionado), resolved_by NULL, resolved_at
imports / import_rows  id PK, user_id, filename, total, ok, duplicates, errors, status / filas con resultado
suppression_list  id PK, kind CHECK (email|dominio|telefono), value, reason, source, created_by, UNIQUE (kind, value)
```

**Seguimiento de la empresa** (columna y filtro de los paneles), derivado:

| Valor | Condición |
|---|---|
| `sin_seguimiento` | Sin oportunidad, sin actividad e `invited_at` nulo |
| `invitada` | `invited_at` informado y sin oportunidad ni actividad |
| `nuevo` … `descartado` | Etapa de su oportunidad abierta más avanzada (o la última cerrada) |

### 1.4 Documentos y mensajes

```
templates  id PK, kind CHECK (constancia|invitacion|invitacion_comercial|propuesta|contrato|nutricion),
           name, channel CHECK (pdf|correo_texto), layout_ref NULL, is_default bool,
           status CHECK (borrador|activa|archivada), current_version_id NULL
template_versions  id PK, template_id FK, version, subject NULL, body, variables_used jsonb,
                   created_by, approved_by NULL, UNIQUE (template_id, version)
  -- body: bloques {id, tipo (texto|texto_formato|clausula), contenido, locked}
  -- publicar una versión = aprobarla: queda disponible para todos los ejecutivos
layouts    id PK, name, theme jsonb, version   -- HTML y CSS en templates/layouts/expoinco/

documents  id PK, kind, lead_id NULL, company_id FK, contact_id NULL, template_version_id FK,
           data_snapshot jsonb, edited_blocks jsonb NULL,
           status CHECK (generado|enviado|anulado), file_key NULL, code UNIQUE,
           created_by_kind CHECK (usuario|sistema), created_by NULL, sent_at NULL

outbound_messages  id PK, company_id FK, contact_id NULL, lead_id NULL, document_id NULL,
                   kind CHECK (invitacion|constancia|documento|nutricion|interno),
                   to_address, subject, body, reply_to NULL, sender_account_id NULL,
                   status CHECK (en_cola|enviando|enviado|fallido|cancelado|omitido),
                   scheduled_at, sent_at, error, attempts DEFAULT 0,
                   claim_token NULL, claimed_at NULL, idempotency_key UNIQUE

notifications  id PK, user_id FK, kind, payload jsonb, channel CHECK (panel|correo),
               dedup_key UNIQUE NULL, read_at NULL, sent_at NULL
automation_runs  id PK, workflow, status CHECK (ok|error), processed, detail jsonb, created_at
```

Las alertas son filas de `notifications` con `dedup_key`; las de sistema se crean para cada administrador.

### 1.5 Chat

```
conversations  id PK, session_id, lead_id NULL, intent, status CHECK (abierta|derivada|cerrada)
chat_messages  id PK, conversation_id FK, role CHECK (usuario|asistente|sistema), content,
               provider NULL, model NULL, tokens NULL
faq_items      id PK, question, answer, keywords text[], language DEFAULT 'es', active, search tsvector
llm_providers  id PK, name CHECK (gemini|groq|openrouter), enabled, priority, models jsonb,
               status, paused_until NULL
```

### 1.6 Índices mínimos

`stands (status, hold_expires_at)` · `companies` gin `normalized_name` trgm y `(owner_executive_id, status)` · `contacts (lower(email))`, `(whatsapp_e164)` · `leads (executive_id, stage)`, `(last_activity_at)` · `outbound_messages (status, scheduled_at)`, `(idempotency_key)` UNIQUE · `notifications (dedup_key)` UNIQUE · `activities (company_id, occurred_at DESC)` · `faq_items` gin `search` · `audit_log (entity, entity_id, created_at DESC)`.

### 1.7 Reglas de integridad

- Un stand tiene a lo sumo una reserva activa: índice único parcial en `reservations (stand_id) WHERE status IN ('reservado','vendido')`.
- Un lead siempre tiene ejecutivo.
- `do_not_contact = true` impide insertar `invitacion` y `nutricion` en `outbound_messages`.
- Toda transición de stand escribe `stand_events` y `audit_log` en la misma transacción.
- Los precios se copian a `price_snapshot` al ofrecer, reservar o vender.

### 1.8 Regla de precio

```
precio_lista    = package.price                        si hay paquete (reemplaza al del stand)
                = stand.area_m2 × stand.price_per_m2   si no hay paquete (beneficios básicos)
precio_final    = precio_lista − descuento             (editable al generar el documento)
descuento_pct   = (precio_lista − precio_final) / precio_lista
total_lead      = suma de precio_final de sus líneas
```

- Cada paquete es individual: una línea = un stand + un paquete opcional.
- El paquete incluye el stand; nunca se suman.
- Un paquete solo se elige si `applies_to` admite el tipo del stand.
- El ejecutivo puede dejar `descuento_pct` hasta `discount.exec_max_pct`; sobre el tope solo el administrador.
- Cambiar precios o paquetes no altera lo ya ofrecido (`price_snapshot`).

---

## 2. Estados del stand

| De | A | Quién | Efecto |
|---|---|---|---|
| Disponible | Bloqueado temporal | Sistema (formulario web) | `hold_expires_at = now + 30 min` |
| Bloqueado temporal | Disponible | Sistema (expiración) o ejecutivo | Si expiró, correo N1 |
| Bloqueado temporal | Reservado | Ejecutivo asignado | `hold_expires_at = NULL` |
| Disponible | Reservado | Ejecutivo | Reserva directa |
| Reservado | Vendido | Ejecutivo o administrador | Exige monto; comprobante si hay anticipo |
| Disponible | Vendido | Administrador (venta directa) | Crea o reutiliza empresa; lead en Vendido; reserva `vendido`; auditado |
| Reservado | Disponible | Ejecutivo o administrador | Reserva `cancelado`; lead a Descartado o etapa anterior |
| Vendido | Disponible | Administrador, con motivo | Cancelación auditada |

Toda otra transición lanza un error de dominio. Además, el administrador puede inhabilitar un stand (`enabled = false`) si no tiene reserva activa.

## 3. Asignación equitativa

1. Candidatos: ejecutivos `activo`, con `accepts_assignments` y WhatsApp válido.
2. Carga = leads fuera de `vendido` y `descartado`.
3. Menor carga; desempate por último lead recibido hace más tiempo.
4. `pg_advisory_xact_lock` evita asignaciones simultáneas; se registra en `assignment_history`.
5. Empresa sin propietario: queda a nombre del ejecutivo asignado; sus solicitudes siguientes van a él.
6. Ejecutivo bloqueado o desactivado: sus oportunidades abiertas quedan marcadas para reasignación y se alerta al administrador.
7. Sin candidatos: lead sin asignar y alerta crítica.

## 4. Duplicados

Señales: correo exacto, teléfono o WhatsApp normalizado, razón social normalizada (sin tildes ni S.R.L., S.A., LTDA…), similitud `pg_trgm` > 0,85 y NIT. Resultado: fila en `duplicate_candidates`; decide el administrador; nunca se fusiona automáticamente. Si la empresa ya pertenece a un ejecutivo y llega una solicitud pública, el lead va a ese ejecutivo y se avisa al administrador.

---

## 5. Permisos

| Recurso | Administrador | Ejecutivo | Presidencia | Público |
|---|---|---|---|---|
| Empresas, contactos, leads, reservas | Todo | Solo propios | Lectura | — |
| Venta directa | Sí | — | — | — |
| Stands y plano | Edita | Lee; sin clientes ajenos | Lee | 3 estados |
| Paquetes | Edita | Lee | Lee | Activos |
| Plantillas y tema | Edita y publica | Usa las publicadas | — | — |
| Documentos | Todos | Solo de su cartera | Lectura | — |
| Descuento sobre el tope | Sí | — | — | — |
| Envíos y exclusión | Todo | Invitar su cartera | — | — |
| Chat, FAQ, ajustes | Todo | — | — | — |
| Reportes | Todos | Solo los suyos | Todos | — |
| Auditoría | Lee | — | — | — |

**Propio:** empresa con `owner_executive_id` del ejecutivo; lead, reserva y documentos con `executive_id` o empresa propia. El filtro se aplica en una única capa de repositorio; cada recurso nuevo exige pruebas negativas entre ejecutivos.

---

## 6. API

Prefijo `/v1`. Errores `application/problem+json` con `code` estable. Paginación por cursor. POST públicos con `Idempotency-Key`. OpenAPI generado; el cliente TypeScript se genera desde él.

### 6.1 Público (`/v1/public`, Turnstile y límite de tasa)

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/stands` | Código, zona, tipo, área, precio, beneficios básicos y estado público (`disponible`, `reservado`, `vendido`), con ETag |
| GET | `/packages` | Paquetes activos con precio y beneficios |
| GET | `/event` | Datos públicos del evento |
| POST | `/requests` | Cuerpo: `empresa`, `correo`, `rubro`, `pais`, `whatsapp` y, opcional, stands con opción de compra. Crea empresa, contacto y lead; asigna; bloquea si hay stands; devuelve código, expiración, ejecutivo y enlaces (`constancia`, `wa.me`) |
| GET | `/requests/{code}/constancia` | PDF por URL firmada |
| POST | `/chat` | Mensaje del chat; devuelve respuesta y acción de interfaz |

### 6.2 Autenticación (`/v1/auth`)

`POST /login`, `/refresh`, `/logout`, `GET /me`, `POST /password/change`, `/password/forgot`, `/password/reset`.

### 6.3 Administrador (`/v1/admin`)

| Grupo | Rutas |
|---|---|
| Usuarios y ejecutivos | `GET/POST /users`, `PATCH /users/{id}`, `POST /users/{id}/block`, `/unblock`, `/deactivate`, `/reset-password`; `GET /executives` (carga y métricas), `PATCH /executives/{id}/profile`; `POST /assignment/redistribute` |
| Ajustes | `GET/PUT /settings/{key}`, `GET/POST /rubros`, `GET/PUT /event`, `GET/POST /sender-accounts`, `POST /sender-accounts/{id}/test` |
| Inventario | CRUD `/stands`, `POST /stands/{id}/transition`, `GET /stands/{id}/events`, `POST /stands/bulk-price`, CRUD `/packages`, `/zones` |
| Empresas | `GET/POST /companies` (filtro `seguimiento`), `PATCH /companies/{id}`, `POST /companies/{id}/do-not-contact`, `POST /companies/bulk-reassign`, `POST /companies/invite` |
| Importación | `POST /imports`, `GET /imports/{id}`, `POST /imports/{id}/confirm`, `GET /imports/template` |
| Duplicados | `GET /duplicates`, `POST /duplicates/{id}/resolve` (`vincular`, `distinto`, `fusionar`, `revision`) |
| Oportunidades | `GET /leads`, `GET /leads/{id}`, `POST /leads/{id}/reassign`; mismas acciones que `/v1/exec/leads/{id}/*` sin filtro de propietario |
| Reservas | `GET /reservations`, `POST /reservations/{id}/sell`, `/release`, `/cancel`, `POST /reservations/direct-sale` |
| Plantillas | CRUD `/templates`, `/templates/{id}/versions`, `POST /templates/{id}/publish`, `/preview`, `GET/PUT /layouts/{id}/theme` |
| Documentos | `GET /documents`, `POST /documents`, `POST /documents/{id}/send`, `/void`, `GET /documents/{id}/download` |
| Envíos | `GET /outbound`, `POST /outbound/{id}/cancel`, `GET/POST/DELETE /suppression` |
| Chat | CRUD `/faq`, `GET/PUT /chat/config`, `GET/PUT /llm/providers`, `POST /llm/providers/{id}/test`, `GET /conversations`, `GET /conversations/{id}`, `POST /conversations/{id}/to-lead` |
| Otros | `GET /reports/{tipo}`, `/reports/{tipo}/export`, `GET /alerts`, `GET /audit`, `GET /dashboard` |

### 6.4 Ejecutivo (`/v1/exec`, solo datos propios)

| Grupo | Rutas |
|---|---|
| Inicio | `GET /home`, `GET /notifications`, `POST /notifications/{id}/read` |
| Empresas | `GET/POST /companies` (filtro `seguimiento`), `PATCH /companies/{id}`, `POST /companies/{id}/do-not-contact`, `POST /companies/invite`, `POST /imports`, `POST /imports/{id}/confirm` |
| Oportunidades | `GET /leads`, `GET /leads/{id}`, `PATCH /leads/{id}`, `POST /leads/{id}/activities`, `/first-contact`, `/stage`, `/discard` |
| Plano y reservas | `GET /stands`, `POST /stands/{id}/reserve`, `POST /reservations/{id}/sell`, `/release` |
| Documentos | `GET /templates` (solo publicadas), `POST /templates/{id}/preview`, `POST /documents`, `POST /documents/{id}/send`, `GET /documents/{id}/download` |
| Perfil y reportes | `GET/PUT /profile`, `POST /password/change`, `GET /reports/{tipo}` |

### 6.5 Presidencia (`/v1/presidencia`, solo lectura)

`GET /dashboard`, `/stands`, `/executives`, `/reports/{tipo}`, `/reports/{tipo}/export`.

### 6.6 Interna para n8n (`/v1/internal`)

Todas exigen `X-Internal-Key` (401 sin ella), son idempotentes y registran una fila en `automation_runs`.

| Método | Ruta | Cuerpo | Respuesta |
|---|---|---|---|
| POST | `/outbound/claim` | `{limit}` | `[{id, claim_token, to, subject, body, reply_to, sender:{email, n8n_credential}, document_id}]` |
| GET | `/documents/{id}/pdf?claim_token=` | — | `application/pdf` |
| POST | `/outbound/{id}/result` | `{claim_token, status: enviado\|fallido, error}` | `{status, next_attempt_at}` |
| POST | `/tick` | — | `{released, alerts, invitations_scheduled, requeued, health}` |
| POST | `/daily` | — | `{alerts, backup_age_hours, cleaned}` |
| POST | `/alerts/system` | `{workflow, message}` | `{created}` |

Rutas públicas de salud: `GET /health` (sin base), `GET /ready` (con base) y `GET /health/automation` (solo `ok` o `error` según el latido de n8n).

**Webhook API → n8n** (`X-Webhook-Secret`): `outbound-ready` `{count}`.

### 6.7 Eventos de dominio (auditoría)

`lead_creado`, `lead_asignado`, `stand_bloqueado`, `stand_liberado`, `stand_reservado`, `stand_vendido`, `venta_directa_registrada`, `documento_generado`, `documento_enviado`, `envio_fallido`.

---

## 7. Router de IA (solo chat)

- Lista ordenada de proveedores (Gemini, Groq, OpenRouter) en `llm_providers`; usa el primero habilitado y no pausado.
- Ante 429, timeout (20 s) o 5xx pasa al siguiente; tras 3 fallos seguidos el proveedor se pausa 5 minutos.
- Salida JSON validada con Pydantic; un reintento; luego respuesta fija.
- Claves `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY` solo en variables de entorno.
- Los límites gratuitos cambian: se consultan en cada proveedor. Los nombres de modelo son configuración, no código.
- Capacidad: 20 mensajes por IP cada 10 minutos. El chat solo recibe información pública; nunca datos de clientes.

## 8. Seguridad

- Acceso de 15 minutos; refresh rotativo en cookie httpOnly; Argon2id; bloqueo de 15 minutos tras 5 intentos fallidos; cambio de contraseña en el primer ingreso.
- Rol por ruta; filtro por propietario en repositorio; pruebas negativas.
- Público: Turnstile, honeypot, límite de tasa por IP y correo, tamaño máximo de carga.
- Chat: sin herramientas de escritura, salida filtrada, defensa ante inyección.
- Interna: `X-Internal-Key` en tiempo constante; webhook con `X-Webhook-Secret`; n8n sin acceso a la base; la API nunca abre SMTP; credenciales SMTP solo en n8n.
- Archivos: URL firmada con vencimiento; validación de tipo y tamaño.
- Plantillas: Jinja2 en sandbox con lista blanca; WeasyPrint sin red (`07` §7).
- Auditoría de estados, reasignaciones, publicación de plantillas, descuentos sobre el tope y exportaciones.
- Respaldos: `pg_dump` diario cifrado a R2, retención 14–30 días, restauración probada antes del lanzamiento y luego mensual.
- CI con `pip-audit` y `npm audit`; HTTPS, cabeceras de seguridad y CORS estricto.
