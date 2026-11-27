from decimal import Decimal
from urllib.parse import parse_qs, urlsplit

import pytest


@pytest.fixture
def producto(db):
    from app.models import Categoria, Producto

    product = Producto(nombre="Pan & café", precio=Decimal("2.50"), stock=4,
                       categoria=Categoria(nombre="Pan"))
    db.session.add(product)
    db.session.commit()
    return product


@pytest.fixture
def carrito(producto):
    from app.models import Carrito

    cart = Carrito()
    cart.agregar(producto, 2)
    return cart


def test_password_and_persisted_roles(db):
    from app.models import Administrador, Cliente, Usuario

    with pytest.raises(TypeError):
        Usuario()
    customer = Cliente(nombre="Ana", correo="ana@example.com", telefono="3001234567")
    admin = Administrador(nombre="Admin", correo="admin@example.com")
    for user in (customer, admin):
        user.set_password("original")
        assert user._password_hash != "original"
        assert user.verificar_password("original")
        assert not user.cambiar_password("wrong", "new")
        assert user.cambiar_password("original", "new")
        assert not user.verificar_password("original")
    db.session.add_all([customer, admin])
    db.session.commit()
    db.session.expunge_all()
    users = db.session.scalars(db.select(Usuario).order_by(Usuario.id)).all()
    assert [type(user) for user in users] == [Cliente, Administrador]
    assert [user.es_admin() for user in users] == [False, True]
    assert all(user.verificar_password("new") for user in users)


def test_cart_round_trip(carrito, producto, client):
    from app.models import Carrito

    carrito.agregar(producto, 1)
    assert carrito.calcular_total() == Decimal("7.50")
    carrito.actualizar_cantidad(producto.id, 1)
    with client.session_transaction() as session:
        session["carrito"] = carrito.to_dict()
    with client.session_transaction() as session:
        state = session["carrito"]
    assert state == {str(producto.id): 1}
    restored = Carrito.from_dict(state)
    assert restored.calcular_total() == Decimal("2.50")
    restored.quitar(producto)
    assert restored.calcular_total() == Decimal("0.00")
    restored.agregar(producto, 1)
    restored.vaciar()
    assert restored.to_dict() == {}


def test_order_transitions(app):
    from app.models import DomainError, EstadoPedido as Estado, Pedido

    order = Pedido()
    with pytest.raises(DomainError):
        order.cambiar_estado(Estado.LISTO)
    assert order.estado is Estado.PENDIENTE
    for target in (Estado.EN_PREPARACION, Estado.LISTO, Estado.ENTREGADO):
        order.cambiar_estado(target)
        assert order.estado is target
    with pytest.raises(DomainError):
        order.cambiar_estado(Estado.CANCELADO)
    for state in (Estado.PENDIENTE, Estado.EN_PREPARACION, Estado.LISTO):
        order = Pedido(estado=state)
        order.cambiar_estado(Estado.CANCELADO)
        with pytest.raises(DomainError):
            order.cambiar_estado(Estado.EN_PREPARACION)


def checkout(cart, *, delivery="RECOGIDA", **contact):
    from app.models import MetodoPedido, TipoEntrega
    from app.services.pedidos import ServicioPedidos

    return ServicioPedidos.crear_desde_carrito(
        cart, MetodoPedido.WHATSAPP, TipoEntrega(delivery),
        {"nombre_contacto": "Ana", "telefono_contacto": "3001234567"} | contact,
    )


def test_visitor_order_persists_stock_and_price_snapshot(carrito, producto, db):
    from app.models import EstadoPedido, MetodoPedido, Pedido, Producto

    order = checkout(carrito)
    order_id, product_id = order.id, producto.id
    producto.precio = Decimal("5.00")
    db.session.commit()
    db.session.remove()
    persisted = db.session.get(Pedido, order_id)
    assert persisted.usuario_id is None
    assert persisted.nombre_contacto == "Ana"
    assert persisted.telefono_contacto == "3001234567"
    assert persisted.estado is EstadoPedido.PENDIENTE
    assert persisted.metodo is MetodoPedido.WHATSAPP
    assert persisted.detalles[0].precio_unitario == Decimal("2.50")
    assert persisted.calcular_total() == persisted.total == Decimal("5.00")
    assert db.session.get(Producto, product_id).stock == 2


@pytest.mark.parametrize("case", ["address", "phone", "inactive", "stock"])
def test_invalid_order_does_not_persist(carrito, producto, db, case):
    from app.models import DomainError, Pedido

    arguments = {}
    if case == "address":
        arguments["delivery"] = "DOMICILIO"
    elif case == "phone":
        arguments["telefono_contacto"] = "not a phone"
    elif case == "inactive":
        producto.activo = False
    else:
        producto.stock = 1
    db.session.commit()
    stock = producto.stock
    with pytest.raises(DomainError):
        checkout(carrito, **arguments)
    assert producto.stock == stock
    assert db.session.scalars(db.select(Pedido)).all() == []


def test_whatsapp_link(carrito):
    from app.services.whatsapp import ServicioWhatsApp

    order = checkout(carrito, delivery="DOMICILIO", direccion_entrega="Calle 5 #3/2")
    url = ServicioWhatsApp("+57 300 123 4567").generar_enlace(order)
    parts = urlsplit(url)
    assert (parts.scheme, parts.netloc, parts.path) == ("https", "wa.me", "/573001234567")
    assert "%26" in parts.query and "%2F" in parts.query and "%0A" in parts.query
    message = parse_qs(parts.query)["text"][0]
    for value in (f"#{order.id}", "Pan & café", "2 ×", "5.00", "DOMICILIO", "Calle 5 #3/2"):
        assert value in message


def test_reports_exclude_cancelled_orders(carrito, producto, db):
    from app.models import EstadoPedido
    from app.services.reportes import GeneradorReportes

    checkout(carrito)
    cancelled = checkout(carrito)
    cancelled.cambiar_estado(EstadoPedido.CANCELADO)
    db.session.commit()
    reports = GeneradorReportes()
    assert [reports.ventas_por_periodo(period) for period in ("dia", "semana", "mes")] == [
        Decimal("5.00")
    ] * 3
    assert reports.total_ventas() == Decimal("5.00")
    assert reports.numero_pedidos() == 1
    assert reports.comparacion_metodos() == {"WEB": 0, "WHATSAPP": 1}
    fila = reports.productos_mas_vendidos(1)[0]
    assert (fila.nombre, fila.unidades) == (producto.nombre, 2)
    assert fila.ingresos == Decimal("5.00")


def test_home_and_not_found(client):
    response = client.get("/")
    assert response.status_code == 200
    assert 'name="csrf-token"' in response.text
    assert "Panadería La Espiga" in response.text
    assert client.get("/missing").status_code == 404


def test_seed_is_idempotent(app, db, monkeypatch):
    from app.models import Categoria, Producto, Usuario
    from seed import seed

    monkeypatch.setenv("ADMIN_PASSWORD", "seed-only-test-password")
    seed(app)
    seed(app)
    assert len(db.session.scalars(db.select(Categoria)).all()) == 4
    assert len(db.session.scalars(db.select(Producto)).all()) == 12
    admin = db.session.scalars(db.select(Usuario)).one()
    assert admin.correo == "admin@example.com"
    assert admin.es_admin() and admin.verificar_password("seed-only-test-password")


def test_checkout_rolls_back_earlier_stock_changes(carrito, producto, db):
    from app.models import DomainError, Pedido, Producto

    unavailable = Producto(nombre="Tarta", precio=Decimal("3.00"), stock=0,
                           categoria=producto.categoria)
    db.session.add(unavailable)
    db.session.commit()
    carrito.agregar(unavailable)
    with pytest.raises(DomainError):
        checkout(carrito)
    assert db.session.scalars(db.select(Pedido)).all() == []
    assert producto.stock == 4
