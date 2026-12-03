"""Regla de precio stand/paquete (docs/04 §1.8): cada paquete es individual
(una línea = un stand + un paquete opcional) e incluye y REEMPLAZA el precio del
stand — nunca se suman. Pruebas unitarias, sin base."""

import uuid
from decimal import Decimal

import pytest

from app.core.errors import AppError
from app.models.inventory import Package, Stand
from app.modules.pricing.service import SolicitudItem, calcular, stand_price

ZONE = uuid.UUID("00000000-0000-0000-0000-000000000001")


def _stand(code: str, *, price_per_m2: int = 100, area: int = 9,
           type_: str = "interior", zone: uuid.UUID | None = None) -> Stand:
    return Stand(
        code=code,
        zone_id=zone or ZONE,
        type=type_,
        area_m2=Decimal(area),
        price_per_m2=Decimal(price_per_m2),
    )


def _package(name: str, price: int, applies_to: str = "ambos") -> Package:
    return Package(id=uuid.uuid4(), name=name, price=Decimal(price), applies_to=applies_to)


def test_precio_sin_paquete_area_por_m2():
    stand = _stand("A-01", price_per_m2=150, area=9)
    assert stand_price(stand) == Decimal("1350.00")
    calculo = calcular([SolicitudItem(stand=stand)])
    assert calculo.total == Decimal("1350.00")
    snapshot = calculo.lineas[0].price_snapshot
    assert snapshot["applied_price"] == "1350.00"
    assert snapshot["package_price"] is None


def test_paquete_reemplaza_precio_del_stand():
    """El precio del paquete sustituye al del stand (nunca se suman)."""
    stand = _stand("B-01", price_per_m2=100, area=9)  # stand: 900
    package = _package("Oro", 2500)
    calculo = calcular([SolicitudItem(stand=stand, package=package)])
    # 2500 reemplaza a 900; NO es 900 + 2500.
    assert calculo.total == Decimal("2500.00")
    linea = calculo.lineas[0]
    assert linea.package_id == package.id
    assert Decimal(linea.price_snapshot["stand_price"]) == Decimal("900.00")
    assert Decimal(linea.price_snapshot["applied_price"]) == Decimal("2500.00")
    assert linea.price_snapshot["package_price"] == "2500.00"


def test_paquete_individual_una_linea_por_stand():
    """Cada paquete aplica a un stand: dos stands → dos líneas independientes."""
    s1 = _stand("C-01")
    s2 = _stand("C-02")
    p1 = _package("Platino", 4500)
    p2 = _package("Diamante", 7500)
    calculo = calcular([
        SolicitudItem(stand=s1, package=p1),
        SolicitudItem(stand=s2, package=p2),
    ])
    assert len(calculo.lineas) == 2
    assert calculo.total == Decimal("12000.00")  # 4500 + 7500
    assert {linea.package_id for linea in calculo.lineas} == {p1.id, p2.id}


def test_mezcla_con_y_sin_paquete():
    s1 = _stand("D-01")  # sin paquete: 900
    s2 = _stand("D-02")  # con paquete: 2500
    package = _package("Oro", 2500)
    calculo = calcular([
        SolicitudItem(stand=s1),
        SolicitudItem(stand=s2, package=package),
    ])
    assert calculo.total == Decimal("3400.00")
    sin_paquete = next(linea for linea in calculo.lineas if linea.stand.code == "D-01")
    con_paquete = next(linea for linea in calculo.lineas if linea.stand.code == "D-02")
    assert sin_paquete.package_id is None
    assert con_paquete.package_id == package.id


def test_descuento_sobre_precio_aplicado():
    stand = _stand("E-01", price_per_m2=100, area=9)  # 900
    item = SolicitudItem(stand=stand, discount_pct=Decimal("10"), discount_reason="feria")
    calculo = calcular([item])
    assert calculo.total == Decimal("810.00")
    assert Decimal(calculo.lineas[0].price_snapshot["stand_price"]) == Decimal("900.00")


def test_descuento_sobre_paquete():
    stand = _stand("F-01", price_per_m2=100, area=9)  # 900
    package = _package("Oro", 2500)
    item = SolicitudItem(stand=stand, package=package,
                         discount_pct=Decimal("20"), discount_reason="feria")
    calculo = calcular([item])
    assert calculo.total == Decimal("2000.00")  # 2500 − 20%


def test_paquete_no_aplica_a_ese_tipo():
    package = _package("Solo Interior", 2500, applies_to="interior")
    with pytest.raises(AppError) as exc:
        calcular([SolicitudItem(stand=_stand("G-01", type_="exterior"), package=package)])
    assert exc.value.code == "package_not_applicable"


def test_paquete_ambos_aplica_a_interior_y_exterior():
    package = _package("Oro", 2500, applies_to="ambos")
    calculo = calcular([
        SolicitudItem(stand=_stand("H-01", type_="interior"), package=package),
        SolicitudItem(stand=_stand("H-02", type_="exterior"), package=package),
    ])
    assert calculo.total == Decimal("5000.00")


def test_sin_items_es_error():
    with pytest.raises(AppError):
        calcular([])
