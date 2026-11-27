import pytest

from app.models import Categoria, Cliente, Producto


@pytest.mark.parametrize(("path", "status", "landmark"), [
    ("/", 200, 'id="catalogo"'),
    ("/carrito", 200, "Tu carrito está vacío"),
    ("/login", 200, "¿No tienes cuenta?"),
    ("/registro", 200, "¿Ya tienes cuenta?"),
    ("/pagina-inexistente", 404, "ERROR 404"),
])
def test_public_pages_use_the_storefront_shell(client, path, status, landmark):
    response = client.get(path)
    assert response.status_code == status
    assert landmark in response.text
    assert "/static/css/app.css" in response.text
    assert "/static/js/main.js" in response.text
    assert 'id="cart-count"' in response.text


def test_product_and_cart_landmarks(client, db):
    product = Producto(nombre="Baguette", precio=4500, stock=3, categoria=Categoria(nombre="Pan"))
    db.session.add(product)
    db.session.commit()
    detail = client.get(f"/producto/{product.id}")
    assert detail.status_code == 200
    assert "Volver al catálogo" in detail.text
    assert client.post("/api/carrito/agregar", json={"producto_id": product.id}).status_code == 200
    cart = client.get("/carrito")
    assert cart.status_code == 200
    assert "Resumen del pedido" in cart.text
    assert 'data-modal-open="pedido-whatsapp"' in cart.text
    assert 'name="tipo_entrega"' in cart.text


def test_customer_pages_and_forbidden_error(client, db):
    user = Cliente(nombre="Ana", correo="ana@example.com", telefono="3001234567")
    user.set_password("original")
    db.session.add(user)
    db.session.commit()
    assert client.post("/login", data={"correo": user.correo, "password": "original"}).status_code == 302
    for path, status, landmark in [
        ("/perfil", 200, "Cambiar contraseña"),
        ("/mis-pedidos", 200, "Aún no tienes pedidos"),
        ("/admin", 403, "ERROR 403"),
    ]:
        response = client.get(path)
        assert response.status_code == status
        assert landmark in response.text
