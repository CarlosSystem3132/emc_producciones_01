---
name: emc-api-module
description: "Patrón para crear o modificar un módulo del backend FastAPI de la plataforma EMC: router, servicio, repositorio, modelos, migraciones Alembic, errores, idempotencia, auditoría y estructura de pruebas. Úsala siempre que agregues o cambies un endpoint, una tabla, una migración, un servicio, un trabajo del worker o un esquema Pydantic, aunque parezca un cambio pequeño."
---

# Módulo de API

Fuente: `02` §1 (estructura), §4 (modelo), §9 (rutas), §11 (seguridad); `01` §7 (stack).

## Capas (Clean Architecture ligera)

```
router (FastAPI)  →  service (reglas de negocio)  →  repository (SQLAlchemy 2 async)
     ↑ esquemas Pydantic v2 en la frontera                ↑ aplica el filtro por propietario
```

- El **router** valida entrada/salida, el rol por dependencia y llama al servicio; no contiene reglas ni consultas.
- El **servicio** abre la transacción, aplica reglas, escribe auditoría y eventos; es la única capa que cambia estados.
- El **repositorio** hace el acceso a datos y el filtro por propietario (skill de permisos).
- Los módulos siguen la lista de `02` §1.1; si necesitas uno nuevo, justifícalo en el reporte.

## Reglas de código

1. Python 3.12, tipado completo, `mypy` sin errores; `ruff` para estilo.
2. Identificadores `uuid`; fechas `timestamptz` en UTC (zona de visualización `America/La_Paz`); dinero `numeric(12,2)` con `Decimal`.
3. Rutas bajo `/v1/public`, `/v1/auth`, `/v1/admin`, `/v1/exec`, `/v1/presidencia` (`02` §9). Un endpoint nuevo se agrega a la tabla correspondiente de `02` §9 en la misma entrega.
4. **Errores:** `application/problem+json` con un código estable (`stand_not_available`, `price_package_not_applicable`, …); el mensaje al usuario sale de claves de traducción. Nunca un error técnico al público.
5. **Idempotencia:** las operaciones que crean (solicitud web, campañas, ventas) aceptan una clave de idempotencia o la derivan de datos estables.
6. **Paginación** por cursor en listas; filtros explícitos; nada sin límite.
7. **Auditoría:** toda escritura relevante, cambio de estado, reasignación, aprobación, cambio de prompt y exportación escribe `audit_log` en la misma transacción.
8. Validación de teléfonos con `phonenumbers`; correos normalizados en minúsculas; búsquedas con `pg_trgm` y `unaccent`.
9. Ningún secreto en código, logs ni respuestas; configuración por variables de entorno (`02` §12.1) y por `organization_settings` para valores de negocio.

## Migraciones (Alembic)

- Una migración por cambio de modelo; probada **hacia arriba y hacia abajo** con datos de prueba.
- Compatibles hacia atrás: agrega columnas nulas o con valor por defecto antes de volverlas obligatorias; no renombres en un solo paso.
- Índices y restricciones únicas parciales documentadas en `02` §4.6 (por ejemplo una reserva activa por stand).

## Trabajos del worker

Cola en PostgreSQL; cada trabajo es idempotente, tolera ejecutarse dos veces y registra resultado. Los periódicos están en `05` §4.

## Pruebas de un módulo

`pytest` + `httpx` contra PostgreSQL real: camino feliz, validación de entrada, errores con código, permisos (negativas entre ejecutivos), auditoría escrita, idempotencia. Las pruebas de concurrencia usan transacciones independientes.

## Lista antes de entregar

Importación OK · `ruff` · `mypy` · `pytest` · migración arriba/abajo · tabla de rutas de `02` §9 actualizada · reporte (`emc-delegation-playbook`).
