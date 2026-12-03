# AGENTS.md — Plataforma Comercial EMC Expo El Alto 2027

## Estado actual

La página web pública **ya existe** en Astro (plano de 52 stands con precio y beneficios básicos, 3 paquetes, botón flotante de WhatsApp). La IA **no la reconstruye ni rediseña**.

### Backend (actualizado 01-dic-2026)

La **Fase 0 (Fundamentos)** está implementada y validada en `backend/`:

- API FastAPI + n8n + migraciones Alembic + Docker Compose + CI (ruff, mypy, migraciones, pytest, pip-audit, npm audit).
- Esquema inicial (identidad, inventario y comercial base) con `citext`, `pg_trgm` y `unaccent`.
- Autenticación y roles: login, refresh rotativo (cookie httpOnly), logout, `/me`, cambio de contraseña; Argon2id + JWT; bloqueo tras intentos fallidos.
- Semillas idempotentes (`python -m app.seeds.seed`): 52 stands desde `docs/data/stands-52.json` (archivo del repositorio), paquetes, rubros, ajustes, usuarios y 5 empresas de ejemplo (detalle en `backend/README.md`).
- 17 pruebas funcionales en verde contra PostgreSQL real.

Sigue la **Fase 1** (`docs/09` §1), que incluye una migración de ajuste del esquema a `docs/04`. No se adelantan otras fases.

## Qué se construye

Plataforma para vender los 52 stands de la Expo EMC El Alto 2027 (21, 22 y 23 de abril de 2027): sitio público conectado a una API FastAPI con PostgreSQL; paneles de administrador, ejecutivo y Presidencia (solo lectura); inventario con bloqueo temporal; CRM con seguimiento por etapas; documentos PDF; correo e invitaciones por n8n; chat con IA. El administrador es la única autoridad sobre los datos de negocio.

Despliegue: Hostinger (sitio y paneles), Render (API), Neon (base), Northflank (n8n), Cloudflare R2 (archivos). Ver `docs/08`.

## Qué debe hacer la IA

- Analizar el código Astro existente y reutilizar su estructura, diseño y componentes.
- Agregar únicamente los módulos faltantes (conexión a la API, paneles, formularios, plano interactivo).
- Todo **responsive**; detalles y formularios en **ventanas flotantes**, sin cambiar de pantalla (`docs/03` §0).
- Proponer los cambios antes de modificar archivos importantes.

## Orden de lectura

1. `AGENTS.md`.
2. `docs/01` (alcance y datos de negocio) y `docs/09` (stack y fases).
3. Según la tarea: `docs/02` a `docs/08`.

Siempre se leen `02` §1 y §3, `04` §1.8, §2, §5 y §6.6, y `06` §0.

## Reglas innegociables

1. **No inventes datos de negocio.** Precios, textos legales y plazos salen de los documentos o de Configuración. Si falta algo, pregunta antes de codificar.
2. **Lo excluido no se implementa** (`docs/01` §3). No agregues funcionalidades que los documentos no pidan.
3. **La IA propone, el backend decide.** La IA solo se usa en el chat; ninguna regla crítica depende de ella.
4. **n8n orquesta, la API decide.** Son 4 workflows (`docs/06` §3). Sin workers, colas ni tareas en segundo plano en la API; la cola de envíos es `outbound_messages`. La API nunca abre SMTP: el correo sale solo por n8n desde el correo de EMC, y las credenciales SMTP viven solo en n8n. n8n no accede a la base; solo llama a `/v1/internal/*` (`docs/04` §6.6). Los routers `internal/` son delgados.
5. **Intocables:** bloqueo atómico, auditoría, permisos entre ejecutivos, lista de exclusión, respaldos.
6. **Precio:** cada paquete es individual (un stand); incluye el stand y reemplaza su precio; nunca se suman (`docs/04` §1.8).
7. **Estados del stand:** el sitio muestra 3 (Disponible, Reservado, Vendido); los paneles muestran todos (`docs/03` §0).
8. **Plantillas:** publicar una versión la aprueba; los ejecutivos usan las publicadas sin aprobación por documento. Los datos de clientes reales no van a LLM gratuitos.
9. **Toda transición de estado de stand** escribe `stand_events` y `audit_log` en la misma transacción.
10. **Secretos solo en variables de entorno**; nunca en código, logs ni prompts.
11. **Textos de interfaz con claves de traducción**; idioma: español.
12. **Los PDF usan el diseño EXPOINCO** (`docs/07`, `templates/layouts/expoinco/`); no se rediseña sin aprobación.
13. **Una fase a la vez.**

## Forma de trabajo con el dueño

- Entrega **archivos completos y corregidos**, no parches parciales.
- Valida con las pruebas funcionales de la tarea antes de entregar.
- Comunica en términos técnicos y concretos. Si algo es ambiguo o contradictorio, detente y pregunta.
- Si una decisión cambia el comportamiento, actualiza el documento afectado (y `docs/06` si toca automatizaciones) en la misma entrega.

## Definición de terminado

- [ ] Código importable, limpio y sin funciones duplicadas.
- [ ] Pruebas funcionales en verde.
- [ ] Documentación actualizada.

## Reglas de código y estructura (innegociables)

- Estructura definida y clara.
- Nada de código duplicado, redundante ni innecesario.
- Código limpio; funciones reutilizables centralizadas.
