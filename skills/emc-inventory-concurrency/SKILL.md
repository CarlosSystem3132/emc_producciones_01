---
name: emc-inventory-concurrency
description: "Reglas e implementación del inventario de stands: máquina de estados, bloqueo temporal de 30 minutos, barrido de expiración, toma de un bloqueo vencido, orden de bloqueo múltiple, reserva, venta y venta directa del administrador. Úsala siempre que escribas o cambies código que modifique el estado de un stand, la tabla stands, stand_events, reservations o el worker de barrido, y en cualquier prueba de concurrencia."
---

# Inventario y concurrencia

Fuente de verdad: `02` §2, §3, §5; `05` AF-01, AF-02, AF-13. Esta skill resume cómo implementarlo sin carreras.

## Estados

`disponible`, `bloqueado_temporal`, `reservado`, `vendido`, más la bandera `enabled` (inhabilitado, P3). Transiciones permitidas y quién las ejecuta: tabla de `02` §5. **No existe ninguna otra transición.** Disponible → Vendido solo la hace el administrador (venta directa).

## Regla única de escritura

Todo cambio de estado ocurre en un servicio de dominio (`reservations`), nunca en un endpoint ni en el worker directamente. Cada cambio, en la **misma transacción**: `stands`, `stand_events`, `audit_log` y, si aplica, `reservations` y la cola de correos.

## Bloquear stands (solicitud web)

1. Ordena los ids de los stands **ascendente** (evita interbloqueos).
2. En una transacción: `SELECT id, status, hold_expires_at, held_by_lead_id FROM stands WHERE id = ANY(:ids) ORDER BY id FOR UPDATE`.
3. Si algún stand no está `enabled` o no está disponible (o su bloqueo no venció), revierte todo y devuelve 409 con los códigos de los stands ocupados.
4. Si un stand estaba `bloqueado_temporal` con `hold_expires_at <= now()`, **antes de reasignarlo** escribe el `stand_events` de expiración para el lead anterior y encola N1 con la clave `N1:{lead}:{stand}` (el barrido usa la misma clave, así no se duplica).
5. `UPDATE stands SET status='bloqueado_temporal', held_by_lead_id=:lead, hold_expires_at=now()+:minutos WHERE id=:id AND (status='disponible' OR (status='bloqueado_temporal' AND hold_expires_at<=now()))`; si `rowcount` es 0, revierte todo. Es la segunda barrera aunque ya tengas el candado.
6. Duración: `organization_settings` `hold.minutes` (30 por defecto). Nunca una constante en el código.

## Lectura

Un stand con `bloqueado_temporal` y `hold_expires_at <= now()` se **expone como disponible** en las lecturas públicas, sin esperar al barrido.

## Barrido (worker, cada minuto)

Selecciona bloqueos vencidos con `FOR UPDATE SKIP LOCKED`, pasa a `disponible`, escribe el evento y encola N1 (idempotente). Debe poder ejecutarse dos veces seguidas sin efecto doble.

## Reservar, vender, liberar

Reservado: sin plazo automático, solo alerta de inactividad (P8). Vender exige monto y comprobante o contrato. Liberar exige motivo. Un índice único parcial garantiza una sola reserva activa por stand (`02` §4.6).

## Venta directa (administrador)

Una transacción: verificar `disponible` y `enabled` en orden ascendente con operación condicional; empresa (buscar o crear; duplicados a la cola sin fusionar); lead en etapa Vendido con origen `carga_admin` y el ejecutivo elegido; `lead_items` con `price_snapshot` (skill de precios); reserva `vendido`; stand → `vendido`; eventos y auditoría. Si un stand falla, nada se escribe.

## Pruebas obligatorias (`05` §6)

- 100 intentos simultáneos sobre un stand: exactamente 1 éxito y 99 conflictos.
- Dos solicitudes cruzadas sobre los mismos 3 stands en orden distinto: sin interbloqueo; el resultado es coherente.
- Toma de un bloqueo vencido antes del barrido: el titular anterior recibe N1 una vez y existe el evento de expiración.
- Barrido dos veces seguidas: sin duplicar eventos ni correos.
- Dos ventas directas simultáneas sobre el mismo stand: 1 venta y 1 error, sin lead ni reserva huérfanos.
- Cada transición escribe `stand_events` y `audit_log`.

Usa conexiones reales a PostgreSQL de pruebas (no mocks) y `asyncio.gather` con transacciones independientes.
