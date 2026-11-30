---
name: emc-permissions-ownership
description: "Permisos por rol (administrador, ejecutivo, Presidencia, público) y aislamiento entre ejecutivos: definición de 'propio', filtro único en el repositorio, propietario de empresa, pruebas negativas. Úsala siempre que crees o cambies un endpoint, una consulta, un reporte, un dashboard, una búsqueda o una pantalla que lea o escriba empresas, contactos, leads, reservas, documentos o campañas, aunque el usuario no hable de 'permisos'."
---

# Permisos y propiedad

Fuente: `02` §6 (regla 8), §8; `03` §4–5; `04` §2, §4. Un ejecutivo que ve datos de otro es un fallo grave de la v1.

## Roles

`administrador`, `ejecutivo`, `presidencia` (solo lectura) y público sin sesión. La matriz por recurso está en `02` §8; no la reinterpretes.

## Definición de «propio»

- **Empresa:** `owner_executive_id` = el ejecutivo.
- **Lead, reserva, documento, actividad:** `executive_id` = el ejecutivo.
- Al crear el primer lead de una empresa sin propietario, la empresa queda a nombre del ejecutivo asignado (`02` §6, regla 8).

## Cómo se implementa

1. **Una sola capa.** Todo acceso a datos de negocio pasa por repositorios que reciben un `Actor` (usuario, rol). El filtro por propietario vive ahí; los routers y servicios no lo repiten ni lo omiten.
2. **Sin atajos.** Reportes, dashboards, búsquedas globales, exportaciones CSV y el chat interno usan los mismos repositorios. Un ejecutivo nunca obtiene filas ajenas, ni siquiera agregadas con detalle identificable.
3. **Qué sí ve un ejecutivo de otros:** la ocupación general de stands (solo lectura y sin datos de clientes). Nada más.
4. **Presidencia:** ninguna ruta de escritura. Agrega una prueba que recorra todas las rutas `/presidencia` y compruebe que no hay `POST`, `PUT`, `PATCH` ni `DELETE`.
5. **Recurso ajeno = 404**, no 403 (no revela que existe). Convención registrada en `06`.
6. **Escritura:** un ejecutivo no puede cambiar `owner_executive_id`, `executive_id`, precios, plantillas ni la configuración; solo el administrador reasigna.
7. **Público:** solo `/v1/public/*`, con límite de tasa y control antirrobots; nunca devuelve datos de clientes ni de otros leads.

## Pruebas negativas (plantilla)

Para cada recurso nuevo con dueño, crea dos ejecutivos A y B y datos de cada uno, y comprueba que A recibe 404 al hacer `GET`, `PATCH` y `DELETE` sobre un recurso de B; que las listas de A no contienen filas de B; que las exportaciones y los reportes de A tampoco; y que un token de Presidencia recibe 403/405 en toda escritura. Un recurso sin estas pruebas no está terminado.

## Auditoría

Toda lectura de exportación y toda escritura relevante deja `audit_log` con usuario, acción y entidad. Los intentos denegados se registran.
