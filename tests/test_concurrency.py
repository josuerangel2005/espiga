from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from app import create_app, db
from app.models import Carrito, Categoria, DetallePedido, DomainError, Pedido, Producto
from app.services.pedidos import ServicioPedidos
from config import TestConfig


@pytest.fixture
def inventory(tmp_path, monkeypatch):
    settings = TestConfig.settings()
    settings["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{tmp_path / 'inventory.db'}"
    monkeypatch.setattr(TestConfig, "settings", lambda: settings)
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        product = Producto(nombre="Pan", precio=2500, stock=1, categoria=Categoria(nombre="Pan"))
        db.session.add(product)
        db.session.commit()
        product_id = product.id
    yield app, product_id
    with app.app_context():
        db.engine.dispose()


def _checkout(product_id):
    cart = Carrito.from_dict({str(product_id): 1})
    return ServicioPedidos.crear_desde_carrito(
        cart, "WHATSAPP", "RECOGIDA",
        {"nombre_contacto": "Ana", "telefono_contacto": "3001234567"},
    )


def test_only_one_checkout_can_buy_the_last_unit(inventory):
    app, product_id = inventory
    ready = Barrier(2, timeout=5)

    def buy():
        with app.app_context():
            connection = db.session.connection().connection.driver_connection
            ready.wait()
            try:
                return connection, _checkout(product_id).id
            except DomainError as error:
                assert "disponible" in str(error)
                return connection, None

    with ThreadPoolExecutor(max_workers=2) as pool:
        attempts = list(pool.map(lambda _: buy(), range(2)))

    assert attempts[0][0] is not attempts[1][0]
    order_ids = [order_id for _, order_id in attempts if order_id is not None]
    assert len(order_ids) == 1
    with app.app_context():
        assert db.session.get(Producto, product_id).stock == 0
        assert db.session.scalars(db.select(Pedido.id)).all() == order_ids
        details = db.session.scalars(db.select(DetallePedido)).all()
        assert [(d.pedido_id, d.producto_id, d.cantidad) for d in details] == [
            (order_ids[0], product_id, 1),
        ]


def test_sqlite_write_lock_becomes_domain_error(inventory):
    app, product_id = inventory
    with app.app_context(), db.engine.connect() as writer:
        writer.exec_driver_sql("BEGIN IMMEDIATE")
        db.session.connection().exec_driver_sql("PRAGMA busy_timeout = 0")
        with pytest.raises(DomainError):
            _checkout(product_id)
        assert db.session.get(Producto, product_id).stock == 1
        assert db.session.scalars(db.select(Pedido.id)).all() == []
        assert db.session.scalars(db.select(DetallePedido.id)).all() == []
