# AGENTS.md — Plataforma Comercial EMC Expo El Alto 2027

Instalación en el repositorio: copiar este archivo a la raíz como `AGENTS.md`, copiar `skills/*` a `.agents/skills/`, la carpeta `docs/` (documentos 00 a 08) a `docs/`, `design/` a `design/` y `templates/layouts/expoinco/` a la ruta de layouts del backend (`02` §1.1).

## Qué se construye

Plataforma para vender los 52 stands de la Expo EMC El Alto 2027 (evento planificado para el 20 de abril de 2027; ver P20). Sitio público Astro ya existente conectado a una API FastAPI con PostgreSQL; tres paneles (administrador, ejecutivo, Presidencia de solo lectura); inventario con bloqueo temporal; CRM; documentos PDF; correo; agentes de IA acotados. El administrador es la única autoridad sobre datos de negocio.

## Orden de lectura obligatorio

1. `docs/06-registro-de-decisiones.md` (qué está decidido, qué se recortó, qué es solo propuesta).
2. `docs/01-documento-maestro.md` (alcance, reglas, plan por fases, pendientes en §15).
3. `docs/02` (modelo y API), `docs/03` (pantallas), `docs/04` (flujos por rol), `docs/05` (automatizaciones). Lee solo los apartados de la tarea, pero 02 §3, §4.8, §5 y §8 se leen siempre.

## Reglas innegociables

1. **No inventes datos de negocio.** Precios, textos legales, zonas y plazos salen de los documentos. Si falta algo, está en `01` §15 o se pregunta antes de codificar.
2. **Lo recortado no se implementa** (`06` §2, R1–R9). **Las propuestas M-xx tampoco** hasta que pasen a Confirmada.
3. **La IA propone, el backend decide.** Ninguna regla crítica (estado de stand, precio, permiso, envío) depende de la salida de un LLM.
4. **Intocables:** bloqueo atómico, auditoría, permisos entre ejecutivos, lista de exclusión, respaldos.
5. **Precio:** el paquete reemplaza el precio del stand; nunca se suman (`02` §4.8). Skill `emc-pricing-packages`.
6. **Contratos:** nunca se envían sin aprobación humana. Los datos de clientes reales no van a LLM gratuitos.
7. **Toda transición de estado de stand** escribe `stand_events` y `audit_log` en la misma transacción.
8. **Secretos solo en variables de entorno**; nunca en el código, los logs ni los prompts.
9. **Textos de interfaz con claves de traducción** (P15). Idioma de la interfaz: español.
10. **Los PDF usan el diseño EXPOINCO** (`docs/08`, `templates/layouts/expoinco/`); no se rediseña sin aprobación.
11. **Una fase a la vez** (`01` §10). No adelantes alcance de otra fase.

## Forma de trabajo con el dueño

- Entrega **archivos completos y corregidos**, no parches parciales.
- Valida antes de entregar: la importación de todos los módulos, `ruff`, `mypy`, `pytest` y las pruebas funcionales de la tarea; reporta el resultado real, incluidas las fallas.
- Comunica en términos técnicos y concretos. Si algo del documento es ambiguo o contradictorio, detente y pregunta; no lo resuelvas por tu cuenta.
- Si una decisión cambia el comportamiento, actualiza el documento afectado y `06` en la misma entrega.

## Definición de terminado (cada tarea)

- [ ] Código importable (`python -c "import app"` y `pytest --collect-only` sin errores).
- [ ] `ruff check`, `ruff format --check` y `mypy` sin errores (ajusta los comandos al `Makefile` que se cree en la Fase 0).
- [ ] Pruebas nuevas: camino feliz, errores y, si hay datos de ejecutivos, **pruebas negativas de permisos**.
- [ ] Migración Alembic probada hacia arriba y hacia abajo.
- [ ] Sin cambios de alcance no registrados.
- [ ] Reporte de entrega con el formato de `emc-delegation-playbook`.

## Mapa de skills

| Si la tarea toca… | Usa |
|---|---|
| Plan, tareas, entregas, reportes | `emc-delegation-playbook` |
| Un endpoint, servicio o migración | `emc-api-module` |
| Estados del stand, bloqueo, barrido, venta directa | `emc-inventory-concurrency` |
| Precios, paquetes, descuentos, moneda | `emc-pricing-packages` |
| Quién ve qué, filtros por ejecutivo | `emc-permissions-ownership` |
| PDF, plantillas, diseño EXPOINCO, variables, aprobación | `emc-documents-templates` |
| Correo, campañas, exclusiones | `emc-outbound-email` |
| LLM, agentes, chat, prospección | `emc-ai-agents-router` |
| Sitio Astro, plano interactivo, paneles | `emc-astro-panels-and-plano` |
| Pruebas y criterios de aceptación | `emc-testing-acceptance` |
| Docker, despliegue, DNS, respaldos | `emc-ops-deploy-backup` |
