import re

import pytest

from app.models import Categoria, Producto


@pytest.fixture
def pan(db):
    product = Producto(nombre="Pan", precio=2500, stock=4, categoria=Categoria(nombre="Panadería"))
    db.session.add(product)
    db.session.commit()
    return product


def test_cart_mutations_and_database_prices(client, app, db, pan):
    payload = dict(producto_id=pan.id, cantidad=2, precio=1)
    saved = client.post("/api/carrito/agregar", json=payload)
    assert saved.status_code == 200
    assert saved.json["count"] == 2
    assert saved.json["total"] == saved.json["items"][0]["subtotal"] == "5000.00"
    assert app.test_client().get("/api/carrito").json["count"] == 0
    assert client.post("/api/carrito/agregar", json=payload | {"cantidad": 3}).status_code == 400
    assert client.post("/api/carrito/actualizar", json=payload | {"cantidad": True}).status_code == 400
    pan.precio = 3000
    db.session.commit()
    assert client.get("/api/carrito").json["total"] == "6000.00"
    response = client.post("/api/carrito/actualizar", json=payload | {"cantidad": 1})
    assert response.status_code == 200 and response.json["total"] == "3000.00"
    assert 'data-cart-count>1<' in client.get("/carrito").text
    removed = client.post("/api/carrito/quitar", json={"producto_id": pan.id})
    assert removed.status_code == 200 and removed.json["items"] == []
    assert client.get("/api/carrito").json["total"] == "0.00"


def test_csrf_rejects_missing_tokens(client, app, pan):
    app.config["WTF_CSRF_ENABLED"] = True
    payload = dict(producto_id=pan.id, cantidad=1)
    assert client.post("/api/carrito/agregar", json=payload).status_code == 400
    assert client.post("/registro", data={}).status_code == 400
    token = re.search(r'name="csrf-token" content="([^"]+)"', client.get("/").text)[1]
    assert client.post("/api/carrito/agregar", json=payload, headers={"X-CSRFToken": token}).status_code == 200


def test_cart_model_checks_stock_and_availability(db, pan):
    from app.models import Carrito, DomainError

    cart = Carrito()
    cart.cambiar_cantidad(pan.id, 3, acumular=True)
    for cantidad, acumular in [(2, True), (5, False)]:
        with pytest.raises(DomainError, match="existencias suficientes"):
            cart.cambiar_cantidad(pan.id, cantidad, acumular=acumular)
        assert cart.to_dict() == {str(pan.id): 3}
    pan.activo = False
    with pytest.raises(DomainError, match="no está disponible"):
        cart.cambiar_cantidad(pan.id, 1, acumular=False)
    assert cart.to_dict() == {str(pan.id): 3}


def test_cart_model_limits_distinct_products(pan):
    from app.models import Carrito, DomainError

    cart = Carrito.from_dict({str(pan.id + i): 1 for i in range(1, 51)})
    with pytest.raises(DomainError, match="50 productos distintos"):
        cart.cambiar_cantidad(pan.id, 1, acumular=True)
    assert len(cart.items) == 50


def test_cart_thumbnail_is_derived_from_product_not_session(client, db, pan):
    picture = "img/productos/pan.webp"
    static_url = f"/static/{picture}"
    pan.imagen = picture
    db.session.commit()
    payload = {"producto_id": pan.id}
    added = client.post("/api/carrito/agregar", json=payload)
    assert added.status_code == 200
    assert added.json["items"][0]["imagen"] == static_url
    updated = client.post("/api/carrito/actualizar", json=payload | {"cantidad": 2})
    assert updated.status_code == 200
    assert updated.json["items"][0]["imagen"] == static_url
    with client.session_transaction() as session:
        assert session["carrito"] == {str(pan.id): 2}

    snapshot = client.get("/api/carrito")
    assert snapshot.status_code == 200
    assert snapshot.json == updated.json
    cart = client.get("/carrito")
    assert cart.status_code == 200
    assert f'src="{static_url}"' in cart.text
    assert "5000.00" in cart.text

    pan.imagen = None
    db.session.commit()
    snapshot = client.get("/api/carrito")
    assert snapshot.status_code == 200
    assert snapshot.json["items"][0]["imagen"] is None
    cart = client.get("/carrito")
    assert cart.status_code == 200
    assert 'src="/static/img/productos/placeholder.svg"' in cart.text
