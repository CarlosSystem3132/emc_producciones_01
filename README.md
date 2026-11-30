# Paquete de documentación — Plataforma Comercial EMC Expo El Alto 2027

Versión 1.1 · 29 de noviembre de 2026

Plataforma web para gestionar la comercialización de stands, paquetes,
reservas, empresas expositoras, oportunidades comerciales y reportes de la
**Expo Inmobiliaria y Construcción EMC El Alto 2027**.

## Objetivo

Centralizar y automatizar el proceso comercial de EMC Producciones para
alcanzar el 100% de ocupación de stands interiores y espacios exteriores
destinados a maquinaria pesada.

Documentación limpia para delegar el desarrollo a una IA. Todo está en Markdown.

## Qué contiene

```
README.md                                   este índice
docs/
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
```

## Orden de lectura

1. `AGENTS.md` → `docs/06` (qué se decidió) → `docs/01` (el proyecto) → el resto según la tarea.


## Reglas de desarrollo

- No reconstruir la página web existente.
- Analizar primero el código fuente Astro existente.
- Reutilizar la estructura y diseño actual.
- Agregar únicamente los módulos faltantes.
- Mantener el código modular, tipado y documentado.