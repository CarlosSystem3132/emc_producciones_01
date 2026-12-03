# Entornos y despliegue

## Plataforma Comercial EMC Expo El Alto 2027

Versión 1.4 · 3 de diciembre de 2026 · Stack: `09`. Arquitectura: `02`. Workflows: `06` §3.

---

## 1. Entornos

| Entorno | Servicios | Notas |
|---|---|---|
| Local | Docker Compose: `api`, `n8n`, `db`, `mailpit` (+ `minio` opcional) | Datos ficticios; `.env` fuera de Git; n8n envía a Mailpit |
| Producción | API en Render, base en Neon, n8n en Northflank, archivos en R2, sitio y paneles en Hostinger | Mismo despliegue desde la Fase 2; hasta la aceptación (Fase 6) solo datos ficticios hacia proveedores de IA gratuitos |

Migraciones Alembic antes de levantar la API; compatibles hacia atrás.

## 2. Servicios y límites que condicionan el diseño

| Servicio | Plan | Límite relevante | Consecuencia |
|---|---|---|---|
| Render | Free, Docker, 512 MB, 0,1 CPU | Se duerme tras 15 min sin tráfico (~1 min en despertar); **bloquea el SMTP saliente (465 y 587)**; disco efímero | La API no envía correo; n8n llama con timeout de 90 s y 3 intentos; `tick` cada 5 min la mantiene despierta en la ventana; un PDF a la vez |
| Neon | Free, 1 GB | 100 h de cómputo al mes; suspende la base tras 5 min de inactividad | Ventana operativa lunes–sábado 08:00–20:00; `/health` no toca la base |
| Northflank | Sandbox | Always-on; 2 servicios, 1 base de datos y 2 cron jobs | n8n corre allí con su propia base (4 workflows); no se usan los cron jobs de Northflank |
| Cloudflare R2 | Free, 10 GB | — | Comprobantes, contratos subidos y respaldos |
| Hostinger | Premium | Buzón SMTP del dominio, 200 correos/hora | Tope diario y lotes por debajo de ese límite |
| GitHub Actions | Free, 2.000 min/mes | — | CI y respaldo diario |
| cron-job.org / UptimeRobot | Free | — | Vigila fuera de la ventana operativa (`GET /health/automation`) |
| Sentry | Free, 5.000 errores/mes | — | Errores de API y frontend |

## 3. Render (API)

- `render.yaml` en la raíz del repositorio; runtime Docker con `backend/Dockerfile` (Python 3.12, Pango/Cairo para WeasyPrint, usuario sin privilegios).
- Dominio personalizado `api.dominio` (comparte dominio raíz con `panel.dominio` para la cookie del refresh token).
- Comando de arranque: migraciones Alembic y luego Uvicorn.
- Salud: `GET /health` (sin base) y `GET /ready` (con base).
- Variables de entorno en el panel de Render (§5); nunca en el repositorio.

## 4. n8n (Northflank)

- Servicio con la imagen oficial `n8nio/n8n` (versión fija, Community Edition) y su base PostgreSQL del plan Sandbox.
- URL pública HTTPS para los webhooks (`WEBHOOK_URL`); la API los llama con `X-Webhook-Secret`.
- **Credenciales:** una credencial SMTP por cuenta de envío (Hostinger: `smtp.hostinger.com`, puerto 465, buzón del dominio), creada en n8n con el mismo nombre que `sender_accounts.n8n_credential`. Las contraseñas SMTP no existen en la API.
- **Workflows:** los 4 de `06` §3 se importan desde `n8n/workflows/` (JSON sin credenciales); `n8n/README.md` documenta la importación y la creación de credenciales.
- **Zona horaria:** `America/La_Paz`. **Purga:** ejecuciones a los 7 días.
- Verificación de salida a producción: un correo de prueba enviado por n8n con la credencial SMTP de Hostinger debe llegar (confirma que Northflank permite el puerto 465).

## 5. Variables de entorno

**API (Render)**

```
DATABASE_URL, JWT_SECRET, JWT_ACCESS_MINUTES=15, REFRESH_DAYS=14
ALLOWED_ORIGINS, PUBLIC_SITE_URL, PANEL_URL, API_URL
TURNSTILE_SECRET, SIGNING_SECRET
INTERNAL_API_KEY, N8N_WEBHOOK_BASE_URL, N8N_WEBHOOK_SECRET
GEMINI_API_KEY, GROQ_API_KEY, OPENROUTER_API_KEY
S3_ENDPOINT, S3_BUCKET, S3_KEY, S3_SECRET
SENTRY_DSN, TZ=America/La_Paz
```

**n8n (Northflank)**

```
N8N_ENCRYPTION_KEY
DB_TYPE=postgresdb, DB_POSTGRESDB_HOST, DB_POSTGRESDB_PORT, DB_POSTGRESDB_DATABASE,
DB_POSTGRESDB_USER, DB_POSTGRESDB_PASSWORD
N8N_HOST, N8N_PROTOCOL=https, WEBHOOK_URL
GENERIC_TIMEZONE=America/La_Paz, TZ=America/La_Paz
EXECUTIONS_DATA_PRUNE=true, EXECUTIONS_DATA_MAX_AGE=168
API_BASE_URL, INTERNAL_API_KEY, N8N_WEBHOOK_SECRET
```

**GitHub Actions (secretos):** URL de la base para `pg_dump`, frase de cifrado del respaldo y credenciales de R2.

**Local:** las mismas variables en `.env`, con `DATABASE_URL` hacia el contenedor `db` y SMTP de n8n hacia `mailpit`.

## 6. Mismo origen en local

El navegador bloquea las cookies entre sitios distintos. En local, un proxy (Caddy) sirve el panel en `/` y reenvía `/api` a la API bajo el mismo host. El sitio público solo llama a `/v1/public/...` con CORS y **sin cookies**. En producción, `panel.dominio` y `api.dominio` comparten dominio raíz.

## 7. Correo

- Local: Mailpit (captura sin enviar).
- Producción: SMTP de Hostinger desde n8n; `Reply-To` = correo público del ejecutivo; SPF, DKIM y DMARC del dominio verificados antes del primer envío; tope diario y calentamiento por cuenta (`sender_accounts`).

## 8. Respaldos y monitoreo

- GitHub Actions: `pg_dump` diario, cifrado, a R2; retención 14–30 días (`06` AF-11).
- Restauración probada antes del lanzamiento y luego mensual en una rama temporal de Neon.
- Alertas al administrador (panel y correo) si n8n se detiene, la cola de envíos se atrasa, una cuenta de envío falla, se agota un proveedor de IA o el respaldo supera 26 horas.
- Prueba de carga (k6 o Locust): 1 administrador, 4 ejecutivos, Presidencia y ~50 visitantes simultáneos, con foco en el bloqueo concurrente.

## 9. Lista de verificación antes de producción

- [ ] Cookie del refresh token funciona entre `panel.dominio` y `api.dominio`.
- [ ] La API despierta y responde a n8n dentro de 90 s.
- [ ] Correo de prueba enviado por n8n con la credencial SMTP de Hostinger.
- [ ] `/v1/internal/*` responde 401 sin `X-Internal-Key`.
- [ ] Webhook perdido: el mensaje sale en la siguiente ejecución programada.
- [ ] Respaldo diario en R2 y restauración probada en Neon.
- [ ] Solo datos ficticios hasta la aceptación.
