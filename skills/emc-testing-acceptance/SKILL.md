---
name: emc-testing-acceptance
description: "Estrategia de pruebas y trazabilidad de los criterios de aceptación de la plataforma EMC: pruebas de concurrencia, permisos, precios, documentos, correo y agentes; prueba de carga; evidencias. Úsala siempre que escribas pruebas, prepares el cierre de una fase, verifiques un criterio de aceptación (01 §13 o 05 §6) o debas demostrar que algo funciona, y antes de decir que una tarea está terminada."
---

# Pruebas y aceptación

Fuente: `01` §10 (criterios de salida por fase), §13 (criterios del proyecto); `05` §6 (criterios de automatización); `02` §12 (prueba de carga).

## Regla

Una tarea está terminada cuando sus pruebas pasan **ejecutadas** y el reporte dice cuáles. «Debería funcionar» no es un resultado. Una prueba que falla se reporta con su salida; no la borres ni la debilites para que pase.

## Pirámide

| Nivel | Qué cubre | Herramienta |
|---|---|---|
| Unitarias | Precio, estados válidos, validadores, plantillas | `pytest` |
| Integración | Endpoints + PostgreSQL real, transacciones, auditoría | `pytest` + `httpx` |
| Concurrencia | Bloqueo, venta directa, toma de bloqueo vencido | `asyncio.gather`, conexiones independientes |
| Permisos | Negativas entre ejecutivos y Presidencia sin escritura | `pytest` parametrizado por recurso |
| Extremo a extremo | Solicitud → constancia; aprobación de documento | Playwright (propuesta; no figura en `01` §7, confirmar antes de adoptarlo) |
| Carga | 1 administrador, 4 ejecutivos, Presidencia y ~50 visitantes simultáneos, foco en el bloqueo | k6 o Locust |

## Trazabilidad (completa esta tabla en `docs/` y mantenla al día)

| Criterio | Dónde | Prueba | Estado |
|---|---|---|---|
| 100 intentos simultáneos sobre un stand: 1 éxito | `01` §10 F1; `05` AF-01 | `test_hold_concurrency` | |
| Cruce de 3 stands en distinto orden sin interbloqueo | `05` §6 | `test_hold_lock_order` | |
| Toma de bloqueo vencido: N1 al titular anterior una vez | `05` §6 | `test_takeover_expired_hold` | |
| Dos ventas directas simultáneas: 1 venta, 1 error | `05` §6 | `test_direct_sale_concurrency` | |
| Línea con paquete = precio del paquete; sin paquete = precio del stand | `01` §13 (12) | `test_price_rule` | |
| Un ejecutivo no ve datos de otro (empresas, leads, reportes, exportaciones) | `01` §13 | `test_exec_isolation_*` | |
| Presidencia sin rutas de escritura | `03` §5 | `test_presidencia_readonly` | |
| Contrato no se envía sin aprobación humana | `05` AF-07 | `test_contract_needs_human` | |
| Exclusión revisada al encolar y al enviar | `05` AF-06, AF-15 | `test_suppression_twice` | |
| Resumen semanal sin LLM, cifras de SQL | `05` AF-10 | `test_weekly_summary_no_llm` | |
| Respaldo restaurado con éxito | `01` §13 (11); `05` AF-17 | procedimiento manual + registro | |

Los demás criterios de `01` §13 y `05` §6 se agregan a la tabla con su prueba.

## Datos de prueba

Solo ficticios; fábricas reproducibles; 5 empresas, 4 ejecutivos y 52 stands con códigos del plano real cuando se reciban (P23). Nunca datos de clientes reales ni claves reales en el repositorio.

## Integración continua

En cada cambio: `ruff`, `ruff format --check`, `mypy`, `pytest`, `pip-audit`, `npm audit`. Las pruebas de concurrencia y de permisos no se pueden omitir.

## Evidencia de cierre de fase

Reporte con comandos ejecutados y resultados, tabla de trazabilidad actualizada, resultado de la prueba de carga (si la fase la incluye) y la lista de desviaciones. La aceptación final es del administrador (`01` §13).
