"""Regla de precio stand/paquete (docs/04 §1.8): el paquete incluye sus stands
y REEMPLAZA su precio — nunca se suman. Pruebas unitarias, sin base."""

import uuid
from decimal import Decimal

import pytest

from app.core.errors import AppError
from app.models.inventory import Package, Stand
from app.modules.pricing.service import SolicitudItem, calcular, stand_price


def _stand(code: str, *, price_per_m2: int = 100, area: int = 9,
           type_: str = "interior", zone: uuid.UUID | None = None) -> Stand:
    return Stand(
        code=code,
        zone_id=zone or uuid.UUID("00000000-0000-0000-0000-000000000001"),
        type=type_,
        area_m2=Decimal(area),
        price_per_m2=Decimal(price_per_m2),
    )


def _package(name: str, price: int, stands_count: int = 1,
             applies_to: str = "ambos") -> Package:
    return Package(
        name=name, price=Decimal(price), stands_count=stands_count, applies_to=applies_to,
    )


def test_precio_sin_paquete_area_por_m2():
    stand = _stand("A-01", price_per_m2=150, area=9)
    assert stand_price(stand) == Decimal("1350.00")
    calculo = calcular([SolicitudItem(stand=stand)])
    assert calculo.total == Decimal("1350.00")
    snapshot = calculo.lineas[0].price_snapshot
    assert snapshot["applied_price"] == "1350.00"
    assert snapshot["package_price"] is None


def test_paquete_reemplaza_precio_de_sus_stands():
    """Oro/Platino/Diamante: el precio del paquete va solo en la línea principal."""
    zone = uuid.UUID("00000000-0000-0000-0000-000000000002")
    s1 = _stand("B-01", zone=zone)
    s2 = _stand("B-02", zone=zone)
    package = _package("Platino", 4500, stands_count=2)
    calculo = calcular([SolicitudItem(stand=s1, package=package),
                        SolicitudItem(stand=s2, package=package)])
    # El paquete NUNCA se suma al precio de los stands.
    assert calculo.total == Decimal("4500.00")
    principal = next(linea for linea in calculo.lineas if linea.stand.code == "B-01")
    secundaria = next(linea for linea in calculo.lineas if linea.stand.code == "B-02")
    assert Decimal(principal.price_snapshot["applied_price"]) == Decimal("4500.00")
    assert Decimal(secundaria.price_snapshot["applied_price"]) == Decimal("0")
    assert principal.package_group_id == secundaria.package_group_id
    assert principal.package_group_id is not None


def test_descuento_sobre_precio_aplicado():
    stand = _stand("C-01", price_per_m2=100, area=9)  # 900
    item = SolicitudItem(stand=stand, discount_pct=Decimal("10"), discount_reason="feria")
    calculo = calcular([item])
    assert calculo.total == Decimal("810.00")
    assert Decimal(calculo.lineas[0].price_snapshot["stand_price"]) == Decimal("900.00")


def test_paquete_exige_su_cantidad_de_stands():
    s1 = _stand("D-01")
    package = _package("Diamante", 7500, stands_count=4)
    with pytest.raises(AppError) as exc:
        calcular([SolicitudItem(stand=s1, package=package)])
    assert exc.value.code == "package_count_mismatch"


def test_paquete_exige_mismo_tipo_y_zona():
    zone = uuid.UUID("00000000-0000-0000-0000-000000000003")
    package = _package("Platino", 4500, stands_count=2)
    with pytest.raises(AppError) as exc:
        calcular([SolicitudItem(stand=_stand("E-01", type_="interior", zone=zone)),
                  SolicitudItem(stand=_stand("E-02", type_="exterior", zone=zone), package=package),
                  SolicitudItem(stand=_stand("E-03", type_="interior", zone=zone), package=package)])
    assert exc.value.code in ("package_count_mismatch", "package_type_mismatch")

    other_zone = uuid.UUID("00000000-0000-0000-0000-000000000004")
    with pytest.raises(AppError) as exc:
        calcular([SolicitudItem(stand=_stand("E-04", zone=zone), package=package),
                  SolicitudItem(stand=_stand("E-05", zone=other_zone), package=package)])
    assert exc.value.code == "package_zone_mismatch"


def test_paquete_no_aplica_a_ese_tipo():
    zone = uuid.UUID("00000000-0000-0000-0000-000000000005")
    package = _package("Solo Interior", 2500, stands_count=1, applies_to="interior")
    with pytest.raises(AppError) as exc:
        calcular([SolicitudItem(stand=_stand("F-01", type_="exterior", zone=zone), package=package)])
    assert exc.value.code == "package_not_applicable"


def test_sin_items_es_error():
    with pytest.raises(AppError):
        calcular([])
