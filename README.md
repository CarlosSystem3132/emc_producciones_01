# Paquete de documentación — Plataforma Comercial EMC Expo El Alto 2027

Versión 1.4 · 3 de diciembre de 2026

Plataforma web para gestionar la comercialización de stands, paquetes, reservas, empresas expositoras, seguimiento comercial y reportes de la **Expo Inmobiliaria y Construcción EMC El Alto 2027**.

## Objetivo

Centralizar y automatizar el proceso comercial de EMC Producciones para alcanzar el 100% de ocupación de los 52 stands (36 interiores y 16 exteriores para maquinaria pesada). Documentación en Markdown, lista para delegar el desarrollo a una IA.

## Contenido

```
README.md                                   este índice
AGENTS.md                                   reglas de trabajo para la IA que desarrolla
docs/
  01-objetivos-y-alcances.md                problema, objetivos, alcance y datos de negocio
  02-arquitectura.md                        componentes, reparto API / n8n (4 workflows), bloqueo atómico
  03-especificacion-de-paneles.md           pantallas flotantes, campos y botones; anexo de plantillas
  04-modelo-de-datos.md                     modelo de datos, estados, permisos, API (incluida la interna de n8n), seguridad
  05-flujos-por-rol.md                      qué hace cada rol, paso a paso
  06-flujos-de-automatizacion.md            flujos AF-xx, workflows de n8n, chat con IA, aceptación
  07-diseno-de-plantillas.md                diseño EXPOINCO, variables, bloques y render PDF
  08-entornos-y-despliegue.md               local, Render, Neon, Northflank (n8n), R2, Hostinger, variables
  09-plan-de-desarrollo.md                  stack definitivo y plan por fases
design/
  EXPOINCO_PLANTILLA.html                   HTML de diseño original del dueño (referencia inmutable)
  render_test.py                            prueba de render (Carta y A4, 1 hoja, seguridad)
  samples/                                  PDF y PNG de ejemplo generados por la prueba
templates/
  layouts/expoinco/                         layouts: membrete, invitación comercial, CSS, fuentes, logo, iconos
```

El código (`backend/`, `frontend/`, `n8n/`) y `docs/data/stands-52.json` viven en el repositorio del proyecto y no forman parte de este paquete. El backend implementado se documenta en `backend/README.md`.

## Orden de lectura

`AGENTS.md` → `docs/01` → `docs/09` → el resto según la tarea.

## Reglas de desarrollo

- No reconstruir la página web existente.
- Analizar primero el código fuente Astro existente.
- Reutilizar la estructura y el diseño actuales.
- Agregar únicamente los módulos faltantes.
- Todo responsive; detalles y formularios en ventanas flotantes.
- Mantener el código modular, tipado y documentado.
