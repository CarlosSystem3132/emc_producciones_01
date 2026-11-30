---
name: emc-pricing-packages
description: "Regla de precio de stands y paquetes (el paquete incluye el stand y reemplaza su precio; nunca se suman), descuentos, moneda, beneficios estándar y snapshot de precios. Úsala siempre que escribas código, plantillas, pantallas o pruebas que muestren, calculen o guarden un precio, un total, un paquete, un descuento o una moneda, incluidas constancias, propuestas y el plano público."
---

# Precios y paquetes

Fuente: `02` §4.8; `01` §5; `03` 1.1, 3.11, 4.6; anexo A de `02` (datos publicados).

## Regla

```
precio_aplicado = package.price                          si hay paquete
                = stands.area_m2 × stands.price_per_m2   si no hay paquete
total_linea     = precio_aplicado − descuento
total_lead      = suma de las líneas
```

- El paquete **no se suma** al stand: lo incluye y reemplaza su precio.
- El paquete es opcional por stand; sin paquete, el stand lleva los beneficios de `stand.basic_benefits`.
- Un paquete solo aplica a stands cuyo tipo admite su `applies_to`.
- La moneda es `pricing.currency` ($us por defecto) y la edita el administrador; nunca la fijes en el código ni en las plantillas.
- **P21:** 1 paquete = 1 stand. No implementes paquetes de varios stands ni unión de stands hasta que se resuelva.

## Implementación

- Un único módulo `pricing` con una función pura `price_line(stand, package|None, discount, currency)`; todo el sistema la usa (formulario, chat, constancia, propuesta, venta, reportes). Prohibido calcular precios en el frontend como fuente de verdad: el frontend muestra lo que devuelve la API.
- Usa `Decimal` y `numeric(12,2)`; nunca `float`. Redondeo a 2 decimales, mitad hacia arriba (convención no definida por el negocio, registrada en `06`).
- `price_snapshot` por línea: `{stand_price, package_price, applied_price, currency}`. Cambiar precios después no altera lo ofrecido.
- Descuentos: porcentaje sobre el precio aplicado, con motivo. Sobre el máximo configurable (`discount.exec_max_pct`, 0 por defecto, P18) exige aprobación del administrador.

## Ejemplo (valores publicados, a verificar con EMC)

| Caso | Cálculo | Resultado |
|---|---|---|
| Stand de 9 m² sin paquete | 9 × 98 | $us 882 |
| Stand con paquete Oro | precio del paquete | $us 2.500 (no 3.382) |
| Oro con 10% de descuento | 2.500 − 250 | $us 2.250 |

## Pruebas mínimas

Sin paquete; con paquete (no suma); paquete no aplicable al tipo → error; descuento sobre el tope → pendiente de aprobación; cambio de precio base después de ofrecer → el snapshot no cambia; cambio de moneda → no reescribe snapshots; dos líneas con paquetes distintos suman bien; ninguna ruta devuelve `float`.
