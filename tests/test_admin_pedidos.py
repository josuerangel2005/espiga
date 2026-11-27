"""Admin order listing, filtering, detail and state changes (RF-15)."""

from decimal import Decimal

import pytest


@pytest.fixture
def admin_usuario(db):
    from app.models import Administrador

    user = Administrador(nombre="Admin", correo="admin@panaderia.local")
    user.set_password("admin-pass")
    db.session.add(user)
    db.session.commit()
    return user


@pytest.fixture
def cliente_usuario(db):
    from app.models import Cliente

    user = Cliente(nombre="Ana", correo="ana@test.local", telefono="3001234567")
    user.set_password("ana-pass")
    db.session.add(user)
    db.session.commit()
    return user


@pytest.fixture
def admin_client(client, admin_usuario):
    with client.session_transaction() as session:
        session["_user_id"] = str(admin_usuario.id)
        session["_fresh"] = True
    return client


@pytest.fixture
def producto(db):
    from app.models import Categoria, Producto

    product = Producto(nombre="Pan campesino", precio=Decimal("10.00"), stock=100,
                       categoria=Categoria(nombre="Pan"))
    db.session.add(product)
    db.session.commit()
    return product


def crear_pedido(db, producto, *, usuario=None, metodo="WHATSAPP", cantidad=1, nombre="Visitante"):
    from app.models import Carrito
    from app.services.pedidos import ServicioPedidos

    carrito = Carrito()
    carrito.agregar(producto, cantidad)
    contacto = {"nombre_contacto": nombre, "telefono_contacto": "3001234567"}
    return ServicioPedidos.crear_desde_carrito(
        carrito, metodo, "RECOGIDA", contacto, usuario=usuario,
    )


def fijar_estado(db, pedido, objetivo):
    from app.models import EstadoPedido

    for estado in (EstadoPedido.EN_PREPARACION, EstadoPedido.LISTO, EstadoPedido.ENTREGADO):
        pedido.cambiar_estado(estado)
        if estado is objetivo:
            break
    db.session.commit()
    return pedido


def test_lists_web_and_whatsapp_orders(admin_client, cliente_usuario, producto, db):
    crear_pedido(db, producto, usuario=cliente_usuario, metodo="WEB", nombre="Cliente Web")
    crear_pedido(db, producto, metodo="WHATSAPP", nombre="Visitante WA")

    response = admin_client.get("/admin/pedidos")
    assert response.status_code == 200
    text = response.text
    # Logged-in clients appear with their profile name; visitors with their contact name.
    assert "Ana" in text
    assert "Visitante WA" in text
    assert "WEB" in text and "WHATSAPP" in text


def test_filter_by_metodo(admin_client, cliente_usuario, producto, db):
    crear_pedido(db, producto, usuario=cliente_usuario, metodo="WEB", nombre="Cliente Web")
    crear_pedido(db, producto, metodo="WHATSAPP", nombre="Visitante WA")

    response = admin_client.get("/admin/pedidos?metodo=WEB")
    assert response.status_code == 200
    assert "Ana" in response.text
    assert "Visitante WA" not in response.text

    response = admin_client.get("/admin/pedidos?metodo=WHATSAPP")
    assert "Visitante WA" in response.text
    assert "Ana" not in response.text


def test_filter_by_estado_and_ignore_invalid(admin_client, cliente_usuario, producto, db):
    from app.models import EstadoPedido

    web = crear_pedido(db, producto, usuario=cliente_usuario, metodo="WEB", nombre="Cliente Web")
    crear_pedido(db, producto, metodo="WHATSAPP", nombre="Visitante WA")
    fijar_estado(db, web, EstadoPedido.LISTO)

    response = admin_client.get("/admin/pedidos?estado=LISTO")
    assert response.status_code == 200
    assert "Ana" in response.text
    assert "Visitante WA" not in response.text

    response = admin_client.get("/admin/pedidos?metodo=INVALIDO&estado=INVALIDO")
    assert response.status_code == 200
    assert "Ana" in response.text and "Visitante WA" in response.text


def test_order_detail(admin_client, cliente_usuario, producto, db):
    pedido = crear_pedido(db, producto, usuario=cliente_usuario, metodo="WEB", cantidad=2)

    response = admin_client.get(f"/admin/pedidos/{pedido.id}")
    assert response.status_code == 200
    text = response.text
    assert f"Pedido #{pedido.id}" in text
    assert "Pan campesino" in text
    assert "20.00" in text
    assert "3001234567" in text

    assert admin_client.get("/admin/pedidos/999999").status_code == 404


def test_change_state_valid(admin_client, producto, db):
    from app.models import EstadoPedido, Pedido

    pedido = crear_pedido(db, producto)

    response = admin_client.post(
        f"/admin/pedidos/{pedido.id}/estado", data={"estado": "EN_PREPARACION"},
    )
    assert response.status_code == 302
    db.session.expire_all()
    assert db.session.get(Pedido, pedido.id).estado is EstadoPedido.EN_PREPARACION


def test_change_state_invalid_leaves_order_untouched(admin_client, producto, db):
    from app.models import EstadoPedido, Pedido

    pedido = crear_pedido(db, producto)

    response = admin_client.post(
        f"/admin/pedidos/{pedido.id}/estado", data={"estado": "ENTREGADO"}, follow_redirects=True,
    )
    assert response.status_code == 200
    assert "No se puede cambiar" in response.text
    db.session.expire_all()
    assert db.session.get(Pedido, pedido.id).estado is EstadoPedido.PENDIENTE


def test_change_state_json(admin_client, producto, db):
    from app.models import EstadoPedido, Pedido

    pedido = crear_pedido(db, producto)

    response = admin_client.post(
        f"/admin/pedidos/{pedido.id}/estado",
        json={"estado": "EN_PREPARACION"},
        headers={"X-Requested-With": "XMLHttpRequest"},
    )
    assert response.status_code == 200
    assert response.get_json() == {"ok": True, "estado": "EN_PREPARACION"}
    db.session.expire_all()
    assert db.session.get(Pedido, pedido.id).estado is EstadoPedido.EN_PREPARACION

    response = admin_client.post(
        f"/admin/pedidos/{pedido.id}/estado",
        json={"estado": "ENTREGADO"},
        headers={"X-Requested-With": "XMLHttpRequest"},
    )
    assert response.status_code == 400
    assert response.get_json()["ok"] is False
    db.session.expire_all()
    assert db.session.get(Pedido, pedido.id).estado is EstadoPedido.EN_PREPARACION


def test_cancel_pending_order(admin_client, producto, db):
    from app.models import EstadoPedido, Pedido

    pedido = crear_pedido(db, producto)
    response = admin_client.post(
        f"/admin/pedidos/{pedido.id}/estado", data={"estado": "CANCELADO"},
    )
    assert response.status_code == 302
    db.session.expire_all()
    assert db.session.get(Pedido, pedido.id).estado is EstadoPedido.CANCELADO


def test_guest_order_detail_shows_visitor(admin_client, producto, db):
    pedido = crear_pedido(db, producto, nombre="Visitante WA")

    response = admin_client.get(f"/admin/pedidos/{pedido.id}")
    assert response.status_code == 200
    assert "Visitante" in response.text
    assert "Visitante WA" in response.text


def test_orders_require_admin(client):
    assert client.get("/admin/pedidos").status_code == 302
    assert client.post("/admin/pedidos/1/estado", data={"estado": "LISTO"}).status_code == 302
