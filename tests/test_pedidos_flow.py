from urllib.parse import parse_qs, urlsplit

import pytest

from app.models import Categoria, Cliente, Pedido, Producto


@pytest.fixture
def cart(client, db):
    pan = Producto(nombre="Croissant café", precio=4500, stock=3, categoria=Categoria(nombre="Pan"))
    db.session.add(pan)
    db.session.commit()
    client.post("/api/carrito/agregar", json={"producto_id": pan.id, "cantidad": 2})
    return pan


def login(client, db, correo="ana@example.com"):
    user = Cliente(nombre="Ana", correo=correo, telefono="3001234567", direccion="Calle 7")
    user.set_password("original")
    db.session.add(user)
    db.session.commit()
    client.post("/login", data={"correo": correo, "password": "original"})
    return user


def test_web_checkout_and_history(client, app, db, cart):
    assert client.get("/mis-pedidos").location.startswith("/login?")
    assert client.post("/pedido/web", data={"tipo_entrega": "RECOGIDA"}).location.startswith("/login?")
    user = login(client, db)
    assert "Calle 7" in client.get("/carrito").text
    assert client.post("/pedido/web", data={"tipo_entrega": "DOMICILIO"}).status_code == 400
    assert db.session.scalars(db.select(Pedido)).all() == []
    response = client.post("/pedido/web", data={"tipo_entrega": "DOMICILIO", "direccion_entrega": "Calle 7"})
    order = db.session.scalars(db.select(Pedido)).one()
    assert response.location == f"/pedido/{order.id}/confirmado"
    assert order.usuario_id == user.id and order.metodo == "WEB" and order.estado == "PENDIENTE"
    assert order.direccion_entrega == "Calle 7" and order.total == 9000 and cart.stock == 1
    confirmation = client.get(response.location)
    assert confirmation.status_code == 200
    assert f"Pedido #{order.id} confirmado" in confirmation.text
    assert "Pago contra entrega o en tienda" in confirmation.text
    assert response.location in client.get("/mis-pedidos").text
    other = app.test_client()
    with app.app_context():
        login(other, db, correo="other@example.com")
        assert other.get(response.location).status_code == 404
        assert response.location not in other.get("/mis-pedidos").text
    assert client.get("/api/carrito").json["count"] == 0


@pytest.mark.parametrize("authenticated", [False, True])
def test_whatsapp_checkout(client, app, db, cart, authenticated):
    user = login(client, db) if authenticated else None
    data = {"tipo_entrega": "RECOGIDA", "nombre_contacto": "Visitante", "telefono_contacto": "3007654321"}
    if not authenticated:
        invalid = client.post("/pedido/whatsapp", data=data | {"telefono_contacto": "bad"})
        assert invalid.status_code == 400
        assert 'aria-labelledby="pedido-whatsapp-title" data-reopen' in invalid.text
        assert db.session.scalars(db.select(Pedido)).all() == []
    response = client.post("/pedido/whatsapp", data=data)
    order = db.session.scalars(db.select(Pedido)).one()
    assert response.status_code == 302
    assert order.metodo == "WHATSAPP" and order.estado == "PENDIENTE"
    assert order.usuario_id == (user.id if user else None)
    assert order.nombre_contacto == ("Ana" if user else "Visitante")
    assert order.telefono_contacto == ("3001234567" if user else "3007654321")
    url = urlsplit(response.location)
    assert url.netloc == "wa.me" and url.path == "/573001234567"
    message = parse_qs(url.query)["text"][0]
    assert f"#{order.id}" in message and "Croissant café" in message and "9000.00" in message
    confirmation = f"/pedido/{order.id}/confirmado"
    assert client.get(confirmation).status_code == 200
    # The shared database fixture holds an app context, so isolate Flask-Login
    # request-local state when switching browser sessions.
    with app.app_context():
        assert app.test_client().get(confirmation).status_code == 404
    assert client.get("/api/carrito").json["count"] == 0
