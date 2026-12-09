from decimal import Decimal

import pytest

from app.domain import Carrito, DomainError, EstadoVenta, MovimientoInventario, Producto, TipoMovimiento
from app.services import ServicioInventario, ServicioVentas


def _carrito_con(producto_id: int, cantidad: int) -> Carrito:
    carrito = Carrito()
    carrito.agregar(producto_id, cantidad)
    return carrito


def test_registra_venta_en_efectivo_y_descuenta_stock(admin, negocio, db):
    with db.session() as session:
        venta = ServicioVentas(session).registrar(
            _carrito_con(negocio.producto_id, 2),
            monto_recibido=Decimal("3000.00"),
            usuario_id=admin.id,
        )

        assert venta.total == Decimal("2000.00")
        assert venta.cambio == Decimal("1000.00")
        assert venta.estado == EstadoVenta.COMPLETADA.value
        assert session.get(Producto, negocio.producto_id).stock == 8

        movimiento = session.query(MovimientoInventario).one()
        assert movimiento.tipo == TipoMovimiento.VENTA
        assert movimiento.cantidad == -2
        assert movimiento.stock_resultante == 8


def test_rechaza_efectivo_insuficiente_y_no_descuenta_stock(admin, negocio, db):
    with db.session() as session:
        with pytest.raises(DomainError):
            ServicioVentas(session).registrar(
                _carrito_con(negocio.producto_id, 1),
                monto_recibido=Decimal("500.00"),
                usuario_id=admin.id,
            )

        assert session.get(Producto, negocio.producto_id).stock == 10
        assert session.query(MovimientoInventario).count() == 0


def test_rechaza_stock_insuficiente(admin, negocio, db):
    carrito = Carrito()
    carrito.establecer(negocio.producto_id, 20)

    with db.session() as session:
        with pytest.raises(DomainError):
            ServicioVentas(session).registrar(
                carrito,
                monto_recibido=Decimal("50000.00"),
                usuario_id=admin.id,
            )

        assert session.get(Producto, negocio.producto_id).stock == 10
        assert session.query(MovimientoInventario).count() == 0


def test_anula_venta_restaura_stock_y_registra_movimiento(admin, negocio, db):
    with db.session() as session:
        servicio = ServicioVentas(session)
        venta = servicio.registrar(
            _carrito_con(negocio.producto_id, 2),
            monto_recibido=Decimal("2000.00"),
            usuario_id=admin.id,
        )

        anulada = servicio.anular(venta.id, "Cobro equivocado", usuario_id=admin.id)

        assert anulada.estado == EstadoVenta.ANULADA.value
        assert session.get(Producto, negocio.producto_id).stock == 10
        tipos = [movimiento.tipo for movimiento in session.query(MovimientoInventario).all()]
        assert TipoMovimiento.VENTA in tipos
        assert TipoMovimiento.ANULACION in tipos
        anulacion = (
            session.query(MovimientoInventario)
            .filter(MovimientoInventario.tipo == TipoMovimiento.ANULACION)
            .one()
        )
        assert anulacion.cantidad == 2
        assert anulacion.stock_resultante == 10

        with pytest.raises(DomainError):
            servicio.anular(venta.id, "Otra vez")


def test_lista_ventas_con_filtro_de_estado(admin, negocio, db):
    with db.session() as session:
        servicio = ServicioVentas(session)
        primera = servicio.registrar(
            _carrito_con(negocio.producto_id, 1),
            monto_recibido=Decimal("1000.00"),
            usuario_id=admin.id,
        )
        servicio.registrar(
            _carrito_con(negocio.producto_id, 1),
            monto_recibido=Decimal("1000.00"),
            usuario_id=admin.id,
        )
        servicio.anular(primera.id, "Devolución", usuario_id=admin.id)

        assert len(servicio.listar()) == 2
        anuladas = servicio.listar(estado=EstadoVenta.ANULADA)
        assert len(anuladas) == 1
        assert anuladas[0].id == primera.id
        assert anuladas[0].vendedor == admin.nombre


def test_movimientos_de_inventario_incluyen_la_venta(admin, negocio, db):
    with db.session() as session:
        ServicioVentas(session).registrar(
            _carrito_con(negocio.producto_id, 3),
            monto_recibido=Decimal("3000.00"),
            usuario_id=admin.id,
        )

        movimientos = ServicioInventario(session).movimientos(negocio.producto_id)

    assert len(movimientos) == 1
    assert movimientos[0].producto_id == negocio.producto_id
    assert movimientos[0].cantidad == -3
    assert movimientos[0].stock_resultante == 7
