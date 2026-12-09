from decimal import Decimal

import pytest

from app.domain import (
    Carrito,
    DomainError,
    EstadoVenta,
    ItemCarrito,
    MetodoPago,
    Producto,
    Venta,
)


def test_carrito_acumula_cantidades_y_calcula_total():
    carrito = Carrito()
    carrito.agregar(1, 2)
    carrito.agregar(1, 3)

    assert carrito.cantidades[1] == 5
    assert carrito.calcular_total({1: Decimal("2.50")}) == Decimal("12.50")


def test_carrito_rechaza_cantidades_invalidas():
    with pytest.raises(DomainError):
        Carrito().agregar(1, 0)


def test_carrito_serializa_y_restaura():
    carrito = Carrito()
    carrito.agregar(1, 2)
    carrito.agregar(2, 1)

    restaurado = Carrito.from_dict(carrito.to_dict())

    assert restaurado.items == carrito.items
    assert restaurado.cantidades == carrito.cantidades


def test_item_carrito_calcula_subtotal():
    item = ItemCarrito(producto_id=1, cantidad=3)

    assert item.subtotal(Decimal("2.50")) == Decimal("7.50")


def test_producto_valida_stock_y_disponibilidad():
    producto = Producto(nombre="Pan", precio=Decimal("1000"), stock=2, categoria_id=1)

    assert producto.esta_disponible()
    producto.actualizar_stock(0)
    assert not producto.esta_disponible()

    with pytest.raises(DomainError):
        producto.actualizar_stock(-1)


def test_venta_anula_y_rechaza_doble_anulacion():
    venta = Venta(
        usuario_id=1,
        metodo_pago=MetodoPago.EFECTIVO,
        total=Decimal("1000.00"),
        monto_recibido=Decimal("2000.00"),
        cambio=Decimal("1000.00"),
    )

    assert venta.estado == EstadoVenta.COMPLETADA
    assert venta.calcular_cambio() == Decimal("1000.00")

    venta.anular("Cobro equivocado")

    assert venta.estado == EstadoVenta.ANULADA
    assert venta.motivo_anulacion == "Cobro equivocado"
    assert venta.fecha_anulacion is not None

    with pytest.raises(DomainError):
        venta.anular("Otra vez")
