# Paquete de documentación — Plataforma Comercial EMC Expo El Alto 2027

Versión 1.1 · 29 de noviembre de 2026

Documentación limpia y skills para delegar el desarrollo a una IA. Todo está en Markdown.

## Qué contiene

```
README.md                                   este índice
docs/
  00-analisis-de-viabilidad.md              veredicto, problemas, soluciones y mejoras propuestas
  01-documento-maestro.md                   problema, alcance, solución, plan, riesgos, pendientes (§15)
  02-arquitectura-y-modelo-de-datos.md      arquitectura, modelo, API, seguridad, despliegue, anexo A (datos publicados)
  03-especificacion-de-paneles.md           pantallas, campos y botones
  04-flujos-por-rol.md                      qué hace cada rol, paso a paso
  05-flujos-de-automatizacion.md            trabajos automáticos, agentes de IA y reglas
  06-registro-de-decisiones.md              decisiones, recortes (detalle y razón), correcciones y propuestas
  07-entornos-de-prueba-gratuitos.md        alternativas gratuitas para probar el backend
  08-diseno-de-plantillas.md                diseño visual EXPOINCO de los PDF, contexto de datos, reglas de render
design/
  EXPOINCO_PLANTILLA.html                   HTML de diseño original del dueño (referencia inmutable)
  render_test.py                            prueba de render (Carta y A4, 1 hoja, seguridad)
  samples/                                  PDF y PNG de ejemplo generados por la prueba
templates/layouts/expoinco/                 layouts listos: membrete, invitación, CSS, fuentes, logo, iconos
skills/
  AGENTS.md                                 contrato de trabajo de la IA
  emc-delegation-playbook/                  plan, tareas y reportes
  emc-api-module/                           módulos, migraciones y errores del backend
  emc-inventory-concurrency/                estados del stand, bloqueo, venta directa
  emc-pricing-packages/                     regla de precio (el paquete reemplaza al stand)
  emc-permissions-ownership/                permisos y aislamiento entre ejecutivos
  emc-documents-templates/                  PDF, plantillas, aprobación
  emc-outbound-email/                       correo, campañas, exclusión
  emc-ai-agents-router/                     router de LLM, chat, prospección
  emc-astro-panels-and-plano/               sitio Astro, plano, paneles
  emc-testing-acceptance/                   pruebas y criterios de aceptación
  emc-ops-deploy-backup/                    Docker, DNS, respaldos
```

## Orden de lectura

1. `docs/00` (qué se encontró) → `docs/06` (qué se decidió) → `docs/01` (el proyecto) → el resto según la tarea.
2. Para la IA que desarrolla: `skills/AGENTS.md` y `skills/emc-delegation-playbook/SKILL.md`.

## Cómo delegar el desarrollo

1. Crea el repositorio y copia `docs/` a `docs/`, `design/` a `design/`, `templates/layouts/expoinco/` a la ruta de layouts del backend, `skills/AGENTS.md` a `AGENTS.md` en la raíz y `skills/emc-*` a `.agents/skills/`.
2. **Antes de la Fase 0**, resuelve y entrega lo que bloquea (ver `docs/00` §5): P20 (fecha del evento), P21 (paquetes de 18 y 36 m²), P25 (cifras comerciales: el HTML y el sitio tienen precios distintos), el archivo `InteractivePlano.tsx` y los datos de los 52 stands (P23), y decide las propuestas M-01 y M-02 de `docs/06` §4.
3. Abre la IA en la raíz del repositorio y asigna una tarea por vez con la plantilla de `emc-delegation-playbook`. Ejemplo de primera tarea: «Fase 0: estructura del repositorio, Docker Compose local (`api`, `worker`, `db`, `mailpit`), autenticación, auditoría y `/health`; sigue `AGENTS.md`».
4. Revisa cada reporte de entrega: pide ver la salida real de `pytest`, `ruff` y `mypy`, no un resumen.

## Estado de los pendientes

Los pendientes de negocio abiertos están en `docs/01-documento-maestro.md` §15 y resumidos en `docs/06` §5. Los más urgentes: **P20, P21, P25, P23, P17 y P22**.

## Limitaciones de este paquete

- Es análisis documental: no se ejecutó código ni pruebas del sistema.
- No se pudo revisar `InteractivePlano.tsx` (solo se recibió un acceso directo `.url`).
- El diseño EXPOINCO se renderizó con WeasyPrint 70 y se revisó a simple vista; no se comparó píxel a píxel con un navegador.
- Las skills no se probaron con evaluaciones automáticas; se validaron su formato y sus referencias a los documentos.
- Las condiciones de los entornos gratuitos cambian: `docs/07` indica la fecha de verificación (29-nov-2026).
