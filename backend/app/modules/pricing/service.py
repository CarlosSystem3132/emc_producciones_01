"""Regla de precio stand/paquete (docs/04 §1.8).

    precio_aplicado = package.price                       si hay paquete (una vez por grupo)
                    = stands.area_m2 × stands.price_per_m2  si no hay paquete
    total_linea     = precio_aplicado − descuento

El paquete incluye sus `stands_count` stands y REEMPLAZA su precio: nunca se suman.
Un paquete ocupa stands del mismo tipo y zona; el precio se registra en la línea
principal (stand de menor código) y las demás líneas del grupo llevan
`applied_price = 0`. Cambiar precios no altera lo ya ofrecido (`price_snapshot`).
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
    package_group_id: uuid.UUID | None
    price_snapshot: dict
    discount_pct: Decimal
    discount_reason: str
    total: Decimal


@dataclass
class CalculoPrecio:
    lineas: list[LineaPrecio] = field(default_factory=list)
    total: Decimal = Decimal("0")


def stand_price(stand: Stand) -> Decimal:
    """Precio sin paquete: área × precio por m² (docs/04 §1.8)."""
    return (stand.area_m2 * stand.price_per_m2).quantize(Decimal("0.01"))


def calcular(items: list[SolicitudItem], currency: str = "USD") -> CalculoPrecio:
    """Calcula líneas y total validando la regla completa de paquetes."""
    if not items:
        raise validation_error({"stands": "Debe elegir al menos un stand."})

    grupos: dict[uuid.UUID, list[SolicitudItem]] = {}
    sueltas: list[SolicitudItem] = []
    for item in items:
        if item.package is None:
            sueltas.append(item)
        else:
            # Identidad de grupo: los stands de un mismo paquete en esta solicitud.
            clave = item.package.id
            grupos.setdefault(clave, []).append(item)

    resultado = CalculoPrecio()
    for item in sueltas:
        precio = stand_price(item.stand)
        resultado.lineas.append(_linea(item, None, None, precio, precio, currency))
    for grupo in grupos.values():
        package = grupo[0].package
        if package is None:  # no ocurre: los grupos solo llevan items con paquete
            continue
        resultado.lineas.extend(_linea_paquete(grupo, package, currency))

    resultado.lineas.sort(key=lambda linea: linea.stand.code)
    resultado.total = sum((linea.total for linea in resultado.lineas), Decimal("0"))
    return resultado


def _linea(
    item: SolicitudItem,
    package_id: uuid.UUID | None,
    package_group_id: uuid.UUID | None,
    precio_aplicado: Decimal,
    precio_stand: Decimal,
    currency: str,
) -> LineaPrecio:
    descuento = (precio_aplicado * item.discount_pct / Decimal("100")).quantize(Decimal("0.01"))
    snapshot = {
        "stand_price": str(precio_stand),
        "package_price": str(precio_aplicado) if package_id else None,
        "applied_price": str(precio_aplicado),
        "currency": currency,
    }
    return LineaPrecio(
        stand=item.stand,
        package_id=package_id,
        package_group_id=package_group_id,
        price_snapshot=snapshot,
        discount_pct=item.discount_pct,
        discount_reason=item.discount_reason,
        total=precio_aplicado - descuento,
    )


def _linea_paquete(
    grupo: list[SolicitudItem], package: Package, currency: str
) -> list[LineaPrecio]:
    """Valida el grupo del paquete y genera sus líneas (precio solo en la principal)."""
    codes = sorted(item.stand.code for item in grupo)
    if len(grupo) != package.stands_count:
        raise validation_error({
            "package": f"El paquete {package.name} incluye {package.stands_count} stand(s) "
                       f"y se eligieron {len(grupo)}."
        }, code="package_count_mismatch")
    tipos = {item.stand.type for item in grupo}
    zonas = {item.stand.zone_id for item in grupo}
    if len(tipos) > 1:
        raise validation_error(
            {"package": "Los stands de un paquete deben ser del mismo tipo."},
            code="package_type_mismatch",
        )
    if len(zonas) > 1:
        raise validation_error(
            {"package": "Los stands de un paquete deben estar en la misma zona."},
            code="package_zone_mismatch",
        )
    tipo = next(iter(tipos))
    if package.applies_to != "ambos" and package.applies_to != tipo:
        raise validation_error(
            {"package": f"El paquete {package.name} no aplica a stands {tipo}."},
            code="package_not_applicable",
        )

    group_id = uuid.uuid4()
    lineas: list[LineaPrecio] = []
    for item in sorted(grupo, key=lambda i: i.stand.code):
        principal = item.stand.code == codes[0]
        precio_stand = stand_price(item.stand)
        aplicado = package.price if principal else Decimal("0")
        linea = _linea(item, package.id, group_id, aplicado, precio_stand, currency)
        linea.price_snapshot["package_price"] = str(package.price)
        lineas.append(linea)
    return lineas
