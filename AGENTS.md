# AGENTS.md — Plataforma Comercial EMC Expo El Alto 2027

## Estado actual del proyecto

El código fuente de la página web pública ya existe y fue reconstruido en Astro. La IA **no debe reconstruirla ni generar un nuevo diseño**.

La página actual incluye: información del evento, plano de stands, paquetes, botón flotante de WhatsApp y estructura visual implementada.

### Estado del backend (actualizado 01-dic-2026)

La **Fase 0 (Fundamentos)** está implementada y validada en `backend/` (construida desde cero el 01-dic-2026; el repositorio no contenía código backend):

- API FastAPI + migraciones Alembic + Dockerfile + Docker Compose (`api`, `n8n`, `db`, `mailpit`) + CI (ruff, mypy, migraciones, pytest, pip-audit, npm audit).
- Esquema inicial (identidad, inventario y comercial base; `docs/04` §1.1–§1.3) con extensiones `citext`, `pg_trgm` y `unaccent`.
- Autenticación y roles: login, refresh rotativo (cookie httpOnly) con detección de reuso, logout, `/me` y cambio de contraseña; Argon2id + JWT; bloqueo tras intentos fallidos.
- Guardia `/v1/internal/*` con `X-Internal-Key` y rutas de salud (`/health`, `/ready`).
- Semillas idempotentes (`python -m app.seeds.seed`): 52 stands desde `docs/data/stands-52.json` (derivado del plano del frontend; pendiente de confirmación), paquetes, rubros, ajustes, usuarios y 5 empresas de ejemplo (detalles y credenciales de desarrollo en `backend/README.md`).
- 25 pruebas funcionales en verde contra PostgreSQL real (sin Docker: `backend/scripts/setup-dev-pg.sh`).

La **Fase 1 (núcleo comercial)** está implementada y validada (01-dic-2026, sobre la Fase 0):

- Migración de ajuste de la Fase 1 (`automation_runs`, `notifications`, `outbound_messages` con `claim_token`/`idempotency_key`, etc.) que alinea el esquema con `docs/04-modelo-de-datos.md`.
- API completa de la fase (`/v1/admin/*`, `/v1/exec/*`): usuarios y ejecutivos, ajustes/rubros/evento, zonas/stands/paquetes, regla de precio stand/paquete, máquina de estados con bloqueo atómico y liberación de bloqueos, venta directa, empresas y contactos, importación Excel/CSV con duplicados (AF-05), asignación equitativa, cola de duplicados y auditoría.
- 68 pruebas funcionales en verde contra PostgreSQL real; ruff y mypy limpios. Criterios de salida cumplidos: 10 intentos simultáneos sobre un stand dan 1 éxito; pruebas de permisos entre ejecutivos; 5 empresas importadas.

La **Fase 2 (flujo público, panel del ejecutivo y n8n base)** está implementada
en código (02-dic-2026): flujo público conectado (plano, solicitud con bloqueo,
constancia PDF, WhatsApp y chat FAQ), panel del ejecutivo completo (§4 de
`docs/03`, incluidos «Mis reportes»), panel administrador básico (§3, sin las
pantallas de las fases 3–5), pantalla de Presidencia (§5, solo lectura),
endpoints internos y los 5 workflows n8n de la fase. **107 pruebas en verde**,
ruff y mypy limpios, `astro build` (28 páginas) y `tsc` sin errores.
Queda la **salida a producción** (criterio de salida de `docs/09` §1; requiere
las cuentas del dueño y la guía de `docs/11` §3) y los pendientes de decisión
señalados en `backend/README.md`. Detalle de alcance y decisiones:
`backend/README.md` y `docs/11-informe-fase-2-y-despliegue-docker.md`.

La **Fase 3 (documentos y difusión)** está implementada en backend (02-dic-2026,
con visto bueno del dueño para avanzar sin cerrar aún la salida a producción de
la Fase 2): plantillas con bloques y versiones (§3.13, `docs/07` §5–§6),
asistente «Nuevo documento» con ciclo Borrador/En revisión/Aprobado/Enviado y
marca de agua en contratos (AF-07/08), campañas por lotes con lista de
exclusión (AF-06/15), seguimiento N2 (`followups_n2`) y envío de invitaciones
desde la cartera. **126 pruebas en verde**, ruff y mypy limpios;
`design/render_test.py` en verde (diseño EXPOINCO intacto). El frontend de las
pantallas §3.13–§3.15 y §4.7–§4.8 se entrega en esta misma fase. Queda la
prueba de salida con el dueño («invitación a las 5 empresas de la base sin
incidentes; contrato borrador aprobado»).

El siguiente alcance de código es la **Fase 3 (documentos y difusión)**, pero no
se comienza sin el visto bueno del dueño: primero se cierra la salida a
producción de la Fase 2 (`docs/09-plan-de-desarrollo.md` §1).

## Qué se construye

Plataforma para vender los 52 stands de la Expo EMC El Alto 2027 (21, 22 y 23 de abril de 2027): sitio público Astro conectado a una API FastAPI con PostgreSQL; tres paneles (administrador, ejecutivo, Presidencia de solo lectura); inventario con bloqueo temporal; CRM; documentos PDF; correo y tareas programadas con **n8n**; agentes de IA acotados. El administrador es la única autoridad sobre datos de negocio.

Despliegue: sitio y paneles en Hostinger, API en Render, base en Neon, n8n en Northflank, archivos en Cloudflare R2 (`docs/08-entornos-y-despliegue.md`).

## Qué debe hacer la IA

- Analizar el código Astro existente: páginas, componentes, layouts, rutas, estilos y librerías.
- Reutilizar estructura, diseño y componentes; agregar únicamente los módulos faltantes.
- Integrar autenticación, base de datos, paneles, formularios, reservas, n8n y agentes.
- Proponer los cambios antes de modificar archivos importantes y mantener la compatibilidad con el diseño actual.

## Orden de lectura obligatorio

1. `AGENTS.md`.
2. `docs/01-objetivos-y-alcances.md` (alcance y datos de negocio) y `docs/09-plan-de-desarrollo.md` (stack y fases).
3. Según la tarea: `docs/02` (arquitectura), `docs/03` (pantallas), `docs/04` (modelo y API), `docs/05` (flujos por rol), `docs/06` (automatización y n8n), `docs/07` (plantillas), `docs/08` (entornos).

Se leen solo los apartados de la tarea, pero siempre: `02` §1 y §3, `04` §1.8, §2, §5 y §6.6, y `06` §0.

## Reglas innegociables

1. **No inventes datos de negocio.** Precios, textos legales, zonas y plazos salen de los documentos o de Configuración. Si falta algo, pregunta antes de codificar.
2. **Lo excluido no se implementa** (`docs/01` §4).
3. **La IA propone, el backend decide.** Ninguna regla crítica (estado de stand, precio, permiso, envío) depende de la salida de un LLM.
4. **n8n orquesta, la API decide.** No hay workers, colas ni tareas en segundo plano dentro de la API; la cola de envíos es `outbound_messages`. La API nunca abre conexiones SMTP: el correo sale solo por n8n, y las credenciales SMTP viven solo en n8n. n8n no se conecta a la base de la aplicación; solo llama a `/v1/internal/*` (`docs/04` §6.6). Los routers de `internal/` son delgados y no duplican lógica.
5. **Intocables:** bloqueo atómico, auditoría, permisos entre ejecutivos, lista de exclusión, respaldos.
6. **Precio:** el paquete incluye sus stands y reemplaza su precio; nunca se suman (`docs/04` §1.8).
7. **Contratos:** nunca se envían sin aprobación humana. Los datos de clientes reales no van a LLM gratuitos.
8. **Toda transición de estado de stand** escribe `stand_events` y `audit_log` en la misma transacción.
9. **Secretos solo en variables de entorno**; nunca en el código, los logs ni los prompts.
10. **Textos de interfaz con claves de traducción.** Idioma de la interfaz: español.
11. **Los PDF usan el diseño EXPOINCO** (`docs/07`, `templates/layouts/expoinco/`); no se rediseña sin aprobación.
12. **Una fase a la vez.** No adelantes alcance de otra fase.

## Forma de trabajo con el dueño

- Entrega **archivos completos y corregidos**, no parches parciales.
- Valida antes de entregar con las pruebas funcionales de la tarea.
- Comunica en términos técnicos y concretos. Si algo del documento es ambiguo o contradictorio, detente y pregunta; no lo resuelvas por tu cuenta.
- Si una decisión cambia el comportamiento, actualiza el documento afectado (y `docs/06` si toca automatizaciones) en la misma entrega.

## Definición de terminado (cada tarea)

- [ ] Código importable, limpio y sin funciones duplicadas.
- [ ] Pruebas funcionales de la tarea en verde.
- [ ] Documentación actualizada.

## Reglas de código y estructura (innegociables)

- Desarrollar siempre con estructura definida y clara.
- Nunca desarrollar código duplicado, redundante ni innecesario.
- Mantener el código limpio; centralizar las funciones reutilizables.
