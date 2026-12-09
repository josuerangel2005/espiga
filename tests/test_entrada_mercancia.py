from decimal import Decimal

import pytest

from app.domain import DomainError, MovimientoInventario, Producto, TipoMovimiento
from app.services.inventario import ServicioInventario


def test_entry_increases_stock_and_records_entry_movement(admin, negocio, db):
    with db.session() as session:
        vista = ServicioInventario(session).registrar_entrada(
            negocio.producto_id, 5, "Compra", usuario_id=admin.id
        )

        assert vista.tipo == "ENTRADA"
        assert vista.cantidad == 5
        assert vista.stock_resultante == 15
        assert vista.producto == "Pan campesino"
        assert vista.motivo == "Compra"
        assert vista.usuario == "Administrador"
        assert session.get(Producto, negocio.producto_id).stock == 15
        movimiento = session.query(MovimientoInventario).one()
        assert movimiento.tipo == TipoMovimiento.ENTRADA
        assert movimiento.cantidad == 5
        assert movimiento.stock_resultante == 15
        assert movimiento.motivo == "Compra"


def test_entry_allows_inactive_product(negocio, db):
    with db.session() as session:
        producto = session.get(Producto, negocio.producto_id)
        producto.activo = False
        session.commit()

        ServicioInventario(session).registrar_entrada(
            negocio.producto_id, 3, "Producción"
        )

        assert session.get(Producto, negocio.producto_id).stock == 13


def test_entry_rejects_non_positive_quantity_without_changes(negocio, db):
    with db.session() as session:
        with pytest.raises(DomainError, match="debe ser mayor que cero"):
            ServicioInventario(session).registrar_entrada(negocio.producto_id, 0)

        assert session.get(Producto, negocio.producto_id).stock == 10
        assert session.query(MovimientoInventario).count() == 0


def test_entry_rejects_invalid_or_unknown_product(negocio, db):
    with db.session() as session:
        servicio = ServicioInventario(session)
        with pytest.raises(DomainError, match="El producto no es válido."):
            servicio.registrar_entrada(0, 1)
        with pytest.raises(DomainError, match="El producto no existe."):
            servicio.registrar_entrada(9999, 1)

        assert session.query(MovimientoInventario).count() == 0


def test_entry_reason_is_optional(negocio, db):
    with db.session() as session:
        vista = ServicioInventario(session).registrar_entrada(
            negocio.producto_id, 2, "   "
        )

        assert vista.motivo == ""
        movimiento = session.query(MovimientoInventario).one()
        assert movimiento.motivo is None


def test_adjustment_still_records_adjustment_movement(admin, negocio, db):
    with db.session() as session:
        ServicioInventario(session).ajustar(
            negocio.producto_id, 14, "Conteo físico", usuario_id=admin.id
        )

        movimiento = session.query(MovimientoInventario).one()
        assert movimiento.tipo == TipoMovimiento.AJUSTE
        assert movimiento.cantidad == 4
        assert movimiento.stock_resultante == 14


def test_entry_rolls_back_stock_and_movement_on_commit_failure(
    negocio, db, monkeypatch
):
    with pytest.raises(RuntimeError):
        with db.session() as session:
            monkeypatch.setattr(
                session,
                "commit",
                lambda: (_ for _ in ()).throw(RuntimeError("commit failed")),
            )
            ServicioInventario(session).registrar_entrada(negocio.producto_id, 5)

    with db.session() as session:
        assert session.get(Producto, negocio.producto_id).stock == 10
        assert session.query(MovimientoInventario).count() == 0


def test_entry_keeps_decimal_precision_of_unrelated_fields(negocio, db):
    with db.session() as session:
        ServicioInventario(session).registrar_entrada(negocio.producto_id, 1)

        producto = session.get(Producto, negocio.producto_id)
        assert producto.precio == Decimal("1000.00")
