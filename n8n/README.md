# n8n — automatización (orquestador)

n8n Community Edition **orquesta, la API decide** (AGENTS.md regla 4): dispara
programaciones, espera plazos, envía el correo por SMTP y llama a `/v1/internal/*`
de la API. Sin reglas de negocio, sin acceso a la base de la aplicación y sin
credenciales SMTP en la API.

**Estado: Fase 0.** Los workflows JSON (`workflows/`) llegan con la **Fase 2**
(`docs/06` §4.2): `holds_timer`, `holds_sweep`, `dispatch_outbound`, `health_check`
y `error_notify`.

## Local

El servicio `n8n` del `docker-compose.yml` de la raíz ya está configurado
(base propia en el contenedor `db`, zona horaria `America/La_Paz`, Mailpit como SMTP).
Interfaz: <http://localhost:5678>.

## Producción (Northflank)

Ver `docs/08` §4: imagen oficial `n8nio/n8n` con base PostgreSQL del plan Sandbox,
`WEBHOOK_URL` HTTPS, y una credencial SMTP por cada `sender_accounts.n8n_credential`
(Hostinger `smtp.hostinger.com:465`). Las contraseñas SMTP viven SOLO en n8n.

Variables de entorno de n8n: `docs/08` §5.

## Convenciones (para los workflows de la Fase 2)

1. Solo HTTP hacia la API, siempre bajo `/v1/internal/` con `X-Internal-Key`.
2. Ventana operativa lunes a sábado 08:00–20:00 (La Paz) para lo que consulta la base.
3. Timeout de 90 s y 3 intentos con 30 s de pausa hacia la API (Render se duerme).
4. Idempotencia vía `idempotency_key`, `claim_token` y `FOR UPDATE SKIP LOCKED`.
5. Errores → `error_notify` → `POST /v1/internal/alerts/system`.
