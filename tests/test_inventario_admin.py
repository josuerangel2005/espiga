from decimal import Decimal

import pytest

from app.domain import Carrito, DomainError, MovimientoInventario, Producto, TipoMovimiento
from app.services import ServicioCategorias, ServicioInventario, ServicioProductos, ServicioVentas


def test_ajuste_de_stock_registra_movimiento(admin, negocio, db):
    with db.session() as session:
        ServicioInventario(session).ajustar(
            negocio.producto_id, 15, "Conteo físico", usuario_id=admin.id
        )

        assert session.get(Producto, negocio.producto_id).stock == 15
        movimiento = session.query(MovimientoInventario).one()
        assert movimiento.tipo == TipoMovimiento.AJUSTE
        assert movimiento.cantidad == 5
        assert movimiento.stock_resultante == 15


def test_ajuste_negativo_registra_cantidad_firmada(admin, negocio, db):
    with db.session() as session:
        ServicioInventario(session).ajustar(
            negocio.producto_id, 7, "Merma", usuario_id=admin.id
        )

        movimiento = session.query(MovimientoInventario).one()
        assert movimiento.cantidad == -3
        assert movimiento.stock_resultante == 7


def test_crear_producto_registra_entrada_de_stock(admin, negocio, db, tmp_path):
    with db.session() as session:
        producto = ServicioProductos(session, tmp_path).crear(
            nombre="Galleta de avena",
            categoria_id=negocio.categoria_id,
            precio=Decimal("2500.00"),
            stock=7,
            usuario_id=admin.id,
        )

        assert producto.stock == 7
        movimiento = (
            session.query(MovimientoInventario)
            .filter(MovimientoInventario.producto_id == producto.id)
            .one()
        )
        assert movimiento.tipo == TipoMovimiento.ENTRADA
        assert movimiento.cantidad == 7
        assert movimiento.stock_resultante == 7


def test_bajo_stock_incluye_productos_con_pocas_unidades(admin, negocio, db, tmp_path):
    with db.session() as session:
        servicio = ServicioProductos(session, tmp_path)
        servicio.crear(
            nombre="Última hogaza",
            categoria_id=negocio.categoria_id,
            precio=Decimal("1500.00"),
            stock=2,
            usuario_id=admin.id,
        )

        nombres = [producto.nombre for producto in servicio.bajo_stock(threshold=5)]

    assert "Última hogaza" in nombres
    assert "Pan campesino" not in nombres


def test_elimina_producto_sin_ventas(admin, negocio, db, tmp_path):
    with db.session() as session:
        servicio = ServicioProductos(session, tmp_path)
        producto = servicio.crear(
            nombre="Temporal",
            categoria_id=negocio.categoria_id,
            precio=Decimal("1000.00"),
            stock=1,
            usuario_id=admin.id,
        )
        servicio.eliminar(producto.id)

        assert session.get(Producto, producto.id) is None


def test_desactiva_producto_con_ventas(admin, negocio, db, tmp_path):
    with db.session() as session:
        carrito = Carrito()
        carrito.agregar(negocio.producto_id, 1)
        ServicioVentas(session).registrar(
            carrito,
            monto_recibido=Decimal("1000.00"),
            usuario_id=admin.id,
        )
        resultado = ServicioProductos(session, tmp_path).eliminar(negocio.producto_id)

        producto = session.get(Producto, negocio.producto_id)
        assert resultado == "desactivado"
        assert producto is not None
        assert producto.activo is False


def test_categorias_crear_renombrar_y_validar_duplicados(db):
    with db.session() as session:
        servicio = ServicioCategorias(session)
        nueva = servicio.crear("Bebidas")
        servicio.renombrar(nueva.id, "Bebidas frías")

        assert any(categoria.nombre == "Bebidas frías" for categoria in servicio.listar())

        with pytest.raises(DomainError):
            servicio.crear("BEBIDAS FRÍAS")


def test_no_elimina_categoria_con_productos(negocio, db):
    with db.session() as session:
        with pytest.raises(DomainError):
            ServicioCategorias(session).eliminar(negocio.categoria_id)
