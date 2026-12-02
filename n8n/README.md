# n8n — automatización (orquestador)

n8n Community Edition **orquesta, la API decide** (AGENTS.md regla 4): dispara
programaciones, espera plazos, envía el correo por SMTP y llama a `/v1/internal/*`
de la API. Sin reglas de negocio, sin acceso a la base de la aplicación y sin
credenciales SMTP en la API.

**Estado: Fases 2 y 3.** Están versionados en `workflows/` (`docs/06` §4.2):
los 5 de la Fase 2 (`holds_timer`, `holds_sweep`, `dispatch_outbound`,
`health_check`, `error_notify`) y `followups_n2` (Fase 3, diario 09:00 lunes a
sábado → `POST /v1/internal/campaigns/followups`). Los de la Fase 4+
(`import_classify`, `prospecting_extract`, `alerts`, `weekly_summary`,
`backup_check`, `cleanup`) llegan con sus fases.

## Importar los workflows

1. Crear las **credenciales** (Nombres exactos; al importar n8n pedirá asociarlas):
   - `EMC Webhook Secret` — tipo *Header Auth*: nombre `X-Webhook-Secret`, valor
     del secreto de webhooks de la API (`N8N_WEBHOOK_SECRET`).
   - `SMTP EMC` — tipo *SMTP*: Hostinger `smtp.hostinger.com:465` (usuario y
     contraseña SOLO viven en n8n). La API solo guarda el nombre de la
     credencial en `sender_accounts.n8n_credential`.
2. Crear las **variables** de n8n (Ajustes → Variables):
   - `EMC_API_URL`: base de la API, por ejemplo `https://api.tudominio.com`.
   - `EMC_INTERNAL_KEY`: valor de `INTERNAL_API_KEY` de la API.
3. Importar cada JSON de `workflows/` (Workflow → Import from file) y activar.
   Los JSON exportados de otra instancia pueden traer `credentials.id`
   internos: al importar, n8n pide reasignar la credencial con el nombre
   indicado. El nodo «Enviar correo con PDF» de `dispatch_outbound` adjunta la
   propiedad binaria `data`; según la versión de n8n puede requerir ajustar el
   mapeo de adjuntos una sola vez.

## Local

El servicio `n8n` del `docker-compose.yml` de la raíz ya está configurado
(base propia en el contenedor `db`, zona horaria `America/La_Paz`, Mailpit como SMTP).
Interfaz: <http://localhost:5678>. Los workflows se prueban con Mailpit
<http://localhost:8025>.

## Producción (Northflank)

Ver `docs/08` §4: imagen oficial `n8nio/n8n` con base PostgreSQL del plan Sandbox,
`WEBHOOK_URL` HTTPS, y una credencial SMTP por cada `sender_accounts.n8n_credential`
(Hostinger `smtp.hostinger.com:465`). Las contraseñas SMTP viven SOLO en n8n.

Variables de entorno de n8n: `docs/08` §5. Además: `EXECUTIONS_DATA_PRUNE=true`
y `EXECUTIONS_DATA_MAX_AGE=168` (7 días, `docs/06` §4.1).

## Convenciones (los workflows las cumplen)

1. Solo HTTP hacia la API, siempre bajo `/v1/internal/` con `X-Internal-Key`
   (variable `EMC_INTERNAL_KEY`).
2. Ventana operativa lunes a sábado 08:00–20:00 (La Paz) para lo que consulta la
   base: las programaciones usan expresiones cron `* 8-19 * * 1-6` con la zona
   horaria del workflow en `America/La_Paz`. Fuera de la ventana solo actúan los
   temporizadores de bloqueo (`holds_timer`).
3. Timeout de 90 s y 3 intentos con 30 s de pausa hacia la API (Render se duerme).
4. Idempotencia vía `idempotency_key`, `claim_token` y `FOR UPDATE SKIP LOCKED`.
5. Errores → `error_notify` → `POST /v1/internal/alerts/system`.
6. Webhooks de la API hacia n8n (`hold-created`, `outbound-ready`): solo
   identificadores con `X-Webhook-Secret`; si se pierden, la siguiente ejecución
   programada recoge el trabajo desde la base (no son la fuente de verdad).
