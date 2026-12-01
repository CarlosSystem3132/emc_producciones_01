# Plan de desarrollo e implementación

## Plataforma Comercial EMC Expo El Alto 2027

Versión 1.3 · 1 de diciembre de 2026

## Principio

El frontend público ya existe en Astro. El desarrollo se hace por módulos, integrando funcionalidades sobre el código existente, sin reconstruir la página.

---

## Stack definitivo

| Capa | Elección | Hosting / servicio |
|---|---|---|
| Sitio y paneles | Astro + TypeScript + Tailwind; islas Preact o React | Hostinger Premium (plan actual, con CDN) |
| Backend | Python 3.12, FastAPI, Pydantic v2 | Render Free (runtime Docker, 512 MB RAM, 0,1 CPU) |
| Datos | PostgreSQL 16, SQLAlchemy 2.0 async, Alembic; extensiones `pg_trgm`, `unaccent`, `citext` | Neon Free (1 GB, no expira, SSL incluido) |
| Autenticación | JWT corto + refresh rotativo en cookie httpOnly; Argon2id | Dentro de FastAPI en Render |
| Automatizaciones | n8n Community Edition: programaciones, esperas, webhooks, envío de correo, orquestación; invoca `/v1/internal/*` de FastAPI por HTTP | Northflank Sandbox (always-on; base propia del plan). No va en Render Free: se duerme y bloquea el SMTP |
| IA | Router propio o LiteLLM sobre Gemini, Groq y OpenRouter | Llamadas salientes desde FastAPI |
| PDF y plantillas | Jinja2 (sandbox) + WeasyPrint (Pango/Cairo en el Dockerfile) | Dentro del contenedor de FastAPI |
| Correo | SMTP de Hostinger (`smtp.hostinger.com:465`) con buzón del dominio, enviado desde n8n; Mailpit en local | Buzón incluido en el plan Premium (200 correos/hora) |
| Teléfonos | `phonenumbers` | Librería en FastAPI |
| Protección pública | Cloudflare Turnstile, honeypot, límite de tasa | FastAPI + frontend |
| Archivos | Almacenamiento compatible S3: Cloudflare R2 (10 GB gratis, egreso sin costo) | Cloudflare |
| Calidad | pytest, httpx, Ruff, mypy, pre-commit, GitHub Actions | GitHub Actions (2.000 min/mes gratis) |
| Observabilidad | structlog JSON, Sentry Free (5k errores/mes), UptimeRobot/cron-job.org (uptime y anti-sleep de la API) | Servicios free tier |
| Contenedores | Docker (producción en Render); Docker Compose en local (`api`, `n8n`, `db`, `mailpit`) | — |

---

## Correo, WhatsApp y documentos (resumen)

**Correo.** Todos los envíos (invitaciones, confirmaciones, avisos, documentos) salen por n8n desde el buzón SMTP de Hostinger que registra el administrador. La API arma el mensaje y lo deja en `outbound_messages`; n8n lo envía y reporta el resultado.

**WhatsApp.** El botón del sitio abre un formulario corto; la API registra el lead, asigna ejecutivo y devuelve un enlace `wa.me` con mensaje prellenado y código de referencia. El sistema no ve la conversación: el ejecutivo registra su actividad con un clic.

**Documentos.** Layouts versionados en el repositorio con tema editable por el administrador (logo, colores, encabezado y pie) más bloques de contenido. Solo el administrador edita plantillas; los ejecutivos editan el texto de cada documento salvo los bloques bloqueados. Tipos: constancia (automática), invitación por correo (texto plano), invitación comercial (PDF de una hoja), propuesta (PDF con revisión según ajuste), contrato (PDF borrador, siempre aprobación humana) y nutrición (texto). Ejemplos en `03` §6; diseño en `07`.

---

## 1. Plan por fases

Una fase a la vez; no se adelanta alcance de otra.

| Fase | Entregables | Criterio de salida |
|---|---|---|
| 0. Fundamentos | Estructura FastAPI, `render.yaml`, Neon, n8n en Northflank, esquema inicial, autenticación y roles | Login por rol; migraciones; n8n responde y `/v1/internal/*` rechaza sin clave |
| 1. Núcleo comercial | Migración de ajuste (`automation_runs`, `claim_token`, `dedup_key`, `n8n_credential`, `stands_count`, `package_group_id`); usuarios y ejecutivos, ajustes, zonas, stands y paquetes, regla de precio stand/paquete, máquina de estados con bloqueo atómico y servicio de liberación de bloqueos, venta directa, empresas y contactos, importación Excel con duplicados, asignación equitativa, auditoría | 10 intentos simultáneos sobre un stand dan 1 éxito; pruebas de permisos entre ejecutivos pasan; 5 empresas importadas |
| 2. Flujo público, panel del ejecutivo y n8n base | Plano conectado, formulario y bloqueo, constancia PDF, flujo WhatsApp, avisos, panel del ejecutivo, panel administrador básico, chat con preguntas frecuentes; endpoints internos y workflows `holds_timer`, `holds_sweep`, `dispatch_outbound`, `health_check`, `error_notify` | **Salida a producción**; un cliente de prueba completa el flujo y recibe el correo enviado por n8n; bloqueo liberado sin intervención aunque n8n estuviera detenido |
| 3. Documentos y difusión | Plantillas con el layout EXPOINCO (`07`), invitación comercial, asistente «Nuevo documento» con edición de bloques, propuestas y contratos borrador, envío por correo y enlaces `wa.me`, campañas por lotes, lista de exclusión, nutrición, comunicados; workflow `followups_n2` | Invitación a las 5 empresas de la base sin incidentes; contrato borrador aprobado |
| 4. Agentes de IA | Router, Atención con LLM, Asistente de Prospección (extracción), panel de agentes, registro de ejecuciones; workflows `import_classify` y `prospecting_extract` | Conjunto de evaluación revisado por el administrador; degradación sin LLM verificada |
| 5. Reportes y endurecimiento | Dashboards, reportes con exportación CSV, resumen semanal, alertas, carga, seguridad, restauración de respaldo, paso a LLM de pago; workflows `alerts`, `weekly_summary`, `backup_check`, `cleanup` | Lista de seguridad cerrada; carga objetivo sostenida |
| 6. Aceptación | Pruebas con el administrador y los 4 ejecutivos, capacitación, correcciones, congelamiento | Aceptación firmada |

---

## 2. Criterios de aceptación (toda tarea)

- Estructura organizada y modular.
- Código limpio, tipado y documentado.
- Sin redundancia ni duplicación de funciones.
- Pruebas funcionales de la tarea en verde.
- Documento afectado actualizado en la misma entrega.
