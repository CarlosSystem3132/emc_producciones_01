# Plan de desarrollo e implementación

## Plataforma Comercial EMC Expo El Alto 2027

Versión 1.4 · 3 de diciembre de 2026

## Principio

El frontend público ya existe en Astro. No se reconstruye: se reutilizan su estructura y diseño y se agregan solo los módulos faltantes. Todo es responsive; formularios y detalles se abren en ventanas flotantes (`03` §0).

---

## Stack definitivo

| Capa | Elección | Hosting / servicio |
|---|---|---|
| Sitio y paneles | Astro + TypeScript + Tailwind; islas Preact o React | Hostinger Premium (con CDN) |
| Backend | Python 3.12, FastAPI, Pydantic v2 | Render Free (Docker, 512 MB RAM, 0,1 CPU) |
| Datos | PostgreSQL 16, SQLAlchemy 2.0 async, Alembic; `pg_trgm`, `unaccent`, `citext` | Neon Free (1 GB, no expira, SSL) |
| Autenticación | JWT corto + refresh rotativo en cookie httpOnly; Argon2id | Dentro de FastAPI |
| Automatización | n8n Community: envío de correo por SMTP y 3 programaciones; llama a `/v1/internal/*` | Northflank Sandbox (always-on, base propia). No va en Render Free: se duerme y bloquea el SMTP |
| IA | Router propio o LiteLLM sobre Gemini, Groq y OpenRouter; solo para el chat | Llamadas salientes desde FastAPI |
| PDF y plantillas | Jinja2 (sandbox) + WeasyPrint (Pango/Cairo en el Dockerfile) | Dentro del contenedor de FastAPI |
| Correo | SMTP de Hostinger (`smtp.hostinger.com:465`), buzón del dominio, enviado desde n8n; Mailpit en local | Incluido en el plan Premium (200 correos/hora) |
| Teléfonos | `phonenumbers` | FastAPI |
| Protección pública | Cloudflare Turnstile, honeypot, límite de tasa | FastAPI + frontend |
| Archivos | S3 compatible: Cloudflare R2 (10 GB gratis) | Cloudflare |
| Calidad | pytest, httpx, Ruff, mypy, pre-commit, GitHub Actions | GitHub Actions (2.000 min/mes) |
| Observabilidad | structlog JSON, Sentry Free, cron-job.org (vigilancia fuera de la ventana operativa) | Free tier |
| Contenedores | Docker (producción en Render); Docker Compose en local (`api`, `n8n`, `db`, `mailpit`) | — |

**Correo.** Todo envío sale por n8n desde el correo de EMC; la API arma el mensaje y n8n lo envía.
**WhatsApp.** Enlace `wa.me` al número del ejecutivo con mensaje y código de referencia; el sistema no ve la conversación.
**Documentos.** Layouts EXPOINCO en el repositorio; el administrador edita y publica plantillas (publicar = aprobar); los ejecutivos las usan sin aprobación. Tipos: constancia, invitación por correo, invitación comercial, propuesta, contrato y nutrición (`03` §6, `07`).

---

## 1. Plan por fases

Una fase a la vez; no se adelanta alcance de otra.

| Fase | Entregables | Criterio de salida |
|---|---|---|
| 0. Fundamentos | FastAPI, `render.yaml`, Neon, n8n en Northflank, esquema inicial, autenticación y roles | Login por rol; migraciones; `/v1/internal/*` rechaza sin clave |
| 1. Núcleo comercial | Migración de ajuste (`04`); usuarios y ejecutivos, ajustes, zonas, **administración de stands y paquetes**, regla de precio, máquina de estados con bloqueo atómico y servicio de liberación, venta directa, empresas y contactos, seguimiento por etapas, importación con duplicados, asignación equitativa, auditoría | 10 intentos simultáneos sobre un stand dan 1 éxito; permisos entre ejecutivos; 5 empresas importadas |
| 2. Sitio y panel del ejecutivo | Sitio conectado a la API (plano de 3 estados, paquetes, formulario flotante corto), constancia PDF, WhatsApp; panel del ejecutivo y del administrador con plano interactivo y ventanas flotantes; workflows `dispatch_outbound`, `tick`, `error_notify` | **Salida a producción**; un cliente de prueba completa el flujo y recibe el correo enviado por n8n; bloqueo liberado sin n8n |
| 3. Documentos e invitaciones | Plantillas EXPOINCO (publicar = aprobar), asistente «Nuevo documento» (precio, descuento, PDF, envío automático por correo), invitaciones automáticas o manuales, lista de exclusión, N1, panel Envíos | Invitación a las 5 empresas sin incidentes; un ejecutivo envía un documento de una plantilla publicada |
| 4. Chat | Preguntas frecuentes, agente de IA (router de 3 proveedores), panel Chat y FAQ | Evaluación revisada por el administrador; degradación sin IA verificada |
| 5. Reportes y endurecimiento | Dashboards, reportes CSV, workflow `daily`, seguridad, carga, restauración de respaldo, paso a LLM de pago | Lista de seguridad cerrada; carga objetivo sostenida |
| 6. Aceptación | Pruebas con el administrador y los 4 ejecutivos, capacitación, congelamiento | Aceptación firmada |

## 2. Criterios de aceptación (toda tarea)

- Estructura organizada y modular; código limpio, tipado y documentado.
- Sin código duplicado ni redundante.
- Pruebas funcionales de la tarea en verde.
- Documento afectado actualizado en la misma entrega.
