"""Regla de precio stand/paquete (docs/04 §1.8).

    precio_lista = package.price                       si hay paquete (REEMPLAZA al del stand)
                 = stands.area_m2 × stands.price_per_m2   si no hay paquete (beneficios básicos)
    precio_final = precio_lista − descuento

**Cada paquete es individual: una línea = un stand + un paquete opcional.** El
paquete incluye el stand y reemplaza su precio; nunca se suman (docs/01 §4,
docs/03 §1.1). Un paquete solo se elige si `applies_to` admite el tipo del stand.
No se agrupan stands ni se exige misma zona: los paquetes especiales no unifican
stands. Cambiar precios o paquetes no altera lo ya ofrecido (`price_snapshot`).
"""

import uuid
from dataclasses import dataclass, field
from decimal import Decimal

from app.core.errors import validation_error
from app.models.inventory import Package, Stand


@dataclass
class SolicitudItem:
    """Un stand elegido con su opción de compra (solo stand o paquete)."""

    stand: Stand
    package: Package | None = None
    discount_pct: Decimal = Decimal("0")
    discount_reason: str = ""


@dataclass
class LineaPrecio:
    """Línea resultante lista para `lead_items` (incluye el precio congelado)."""

    stand: Stand
    package_id: uuid.UUID | None
    price_snapshot: dict
    discount_pct: Decimal
    discount_reason: str
    total: Decimal


@dataclass
class CalculoPrecio:
    lineas: list[LineaPrecio] = field(default_factory=list)
    total: Decimal = Decimal("0")


def stand_price(stand: Stand) -> Decimal:
    """Precio del stand con beneficios básicos: área × precio por m² (docs/04 §1.8)."""
    return (stand.area_m2 * stand.price_per_m2).quantize(Decimal("0.01"))


def _list_price(item: SolicitudItem) -> tuple[uuid.UUID | None, Decimal]:
    """`(package_id, precio_lista)` de la línea: el paquete reemplaza al stand."""
    if item.package is None:
        return None, stand_price(item.stand)
    package = item.package
    if package.applies_to != "ambos" and package.applies_to != item.stand.type:
        raise validation_error(
            {"package": f"El paquete {package.name} no aplica a stands {item.stand.type}."},
            code="package_not_applicable",
        )
    return package.id, Decimal(package.price).quantize(Decimal("0.01"))


def calcular(items: list[SolicitudItem], currency: str = "USD") -> CalculoPrecio:
    """Calcula una línea por stand y el total, validando la regla de paquetes."""
    if not items:
        raise validation_error({"stands": "Debe elegir al menos un stand."})

    resultado = CalculoPrecio()
    for item in items:
        package_id, precio_lista = _list_price(item)
        resultado.lineas.append(
            _linea(item, package_id, precio_lista, stand_price(item.stand), currency)
        )
    resultado.lineas.sort(key=lambda linea: linea.stand.code)
    resultado.total = sum((linea.total for linea in resultado.lineas), Decimal("0"))
    return resultado


def _linea(
    item: SolicitudItem,
    package_id: uuid.UUID | None,
    precio_lista: Decimal,
    precio_stand: Decimal,
    currency: str,
) -> LineaPrecio:
    """Una línea = un stand con su opción de compra y su precio congelado."""
    descuento = (precio_lista * item.discount_pct / Decimal("100")).quantize(Decimal("0.01"))
    snapshot = {
        "stand_price": str(precio_stand),
        "package_price": str(precio_lista) if package_id else None,
        "applied_price": str(precio_lista),
        "currency": currency,
    }
    return LineaPrecio(
        stand=item.stand,
        package_id=package_id,
        price_snapshot=snapshot,
        discount_pct=item.discount_pct,
        discount_reason=item.discount_reason,
        total=precio_lista - descuento,
    )
