---
name: emc-delegation-playbook
description: "Cómo planificar, dividir, ejecutar y reportar el desarrollo de la plataforma comercial EMC Expo El Alto 2027 cuando una IA implementa el código. Úsala siempre al empezar una fase, al recibir o definir una tarea, al preparar una entrega o cuando haya una duda de alcance, aunque el usuario no mencione 'plan' o 'fase'."
---

# Playbook de delegación

El dueño no programa: define, revisa y valida. Tu trabajo es entregar piezas pequeñas, verificables y fieles a los documentos. La confianza se gana con entregas reproducibles, no con volumen.

## Ciclo de cada tarea

1. **Leer.** `06`, luego los apartados de `01`–`05` que cita la tarea. Lista en una línea los documentos usados.
2. **Comprobar pendientes.** Si la tarea toca P17, P20, P21, P22 o P23 (`01` §15) y no están resueltos, no inventes: trabaja con el supuesto de trabajo documentado o pregunta.
3. **Planear en 5 líneas máximo:** qué archivos, qué tablas, qué pruebas.
4. **Pruebas primero** para lo crítico (bloqueo, precio, permisos); después el código.
5. **Implementar** siguiendo la skill del tema (mapa en `AGENTS.md`).
6. **Verificar** con la definición de terminado de `AGENTS.md`.
7. **Reportar** con la plantilla de abajo.

## Tamaño de la tarea

Una tarea cabe en una entrega revisable: un módulo, un flujo o una pantalla. Si necesita más de ~400 líneas nuevas o toca más de dos módulos, divídela. Orden por fase en `01` §10; dentro de una fase, primero modelo y migración, luego servicio, luego API, luego pantalla.

## Dependencias entre fases

| Fase | Requiere cerrado antes |
|---|---|
| 0 Fundaciones | Entorno local (`emc-ops-deploy-backup`) |
| 1 Núcleo comercial | Fase 0; P21 para paquetes |
| 2 Público y conexión del plano | Fase 1; P17 y P23 (código del plano y datos de los 52 stands) |
| 3 Documentos y correo | Fase 2; P22 (buzón de envío) para envío real |
| 4 Agentes de IA | Fase 3; P16 (presupuesto de LLM) |

## Plantilla de tarea (la que recibe la IA)

```
Tarea: <nombre corto>
Fase y documentos: <01 §x, 02 §y ...>
Objetivo: <1-2 líneas>
Fuera de alcance: <lo que NO se toca>
Criterios de aceptación: <lista comprobable>
Pendientes que la afectan: <P.. o ninguno>
```

## Plantilla de reporte de entrega

```
Entregado: <archivos creados/modificados, completos>
Documentos seguidos: <lista>
Verificación: importación OK/FALLA · ruff · mypy · pytest (n pasadas, n fallidas) · migración arriba/abajo
Pruebas negativas de permisos: <cuáles>
Supuestos usados: <solo los documentados en 01 §15>
Desviaciones o dudas: <lo que no pudiste resolver>
Cambios de documentos: <archivos y apartados> / ninguno
```

Nunca escribas «funciona» sin haber ejecutado la prueba; si no pudiste ejecutarla, dilo.

## Control de cambios

- Un cambio de comportamiento exige actualizar el documento afectado y `06` en la misma entrega.
- Una propuesta M-xx no se implementa mientras no esté Confirmada en `06`.
- Si dos documentos se contradicen, para y pregunta; no elijas.

## Cierre de fase

Demostración al administrador con datos ficticios, criterios de `01` §10 de esa fase cumplidos y reporte acumulado. No inicies la fase siguiente sin el visto bueno del dueño.
