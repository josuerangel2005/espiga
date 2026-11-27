"""Smoke tests for the v0-adapted admin pages (T4b).

Each page group is rendered once and checked for a landmark from the new markup.
These complement the behavioral tests in test_admin*.py.
"""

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
def admin_client(client, admin_usuario):
    with client.session_transaction() as session:
        session["_user_id"] = str(admin_usuario.id)
        session["_fresh"] = True
    return client


@pytest.fixture
def producto(db):
    from app.models import Categoria, Producto

    product = Producto(
        nombre="Pan campesino",
        precio=Decimal("10.00"),
        stock=2,
        categoria=Categoria(nombre="Pan"),
    )
    db.session.add(product)
    db.session.commit()
    return product


def crear_pedido(db, producto, *, metodo="WHATSAPP", cantidad=1, nombre="Visitante"):
    from app.models import Carrito
    from app.services.pedidos import ServicioPedidos

    carrito = Carrito()
    carrito.agregar(producto, cantidad)
    contacto = {"nombre_contacto": nombre, "telefono_contacto": "3001234567"}
    return ServicioPedidos.crear_desde_carrito(
        carrito, metodo, "RECOGIDA", contacto, usuario=None,
    )


def test_dashboard_landmarks(admin_client):
    response = admin_client.get("/admin")

    assert response.status_code == 200
    text = response.text
    assert "Panel general" in text
    assert "Productos más populares" in text
    assert "Exportar CSV" in text
    assert "#admin-dashboard" not in text  # id is rendered without a hash
    assert 'id="admin-dashboard"' in text


def test_pedidos_list_landmarks(admin_client, producto, db):
    crear_pedido(db, producto)

    response = admin_client.get("/admin/pedidos")

    assert response.status_code == 200
    text = response.text
    assert "Pedidos" in text
    assert "Método" in text
    assert "Actualizar" in text


def test_pedido_detail_landmarks(admin_client, producto, db):
    pedido = crear_pedido(db, producto)
    db.session.commit()

    response = admin_client.get(f"/admin/pedidos/{pedido.id}")

    assert response.status_code == 200
    text = response.text
    assert f"Pedido #{pedido.id}" in text
    assert "Cambiar estado" in text
    assert "Subtotal" in text


def test_productos_list_landmarks(admin_client, producto):
    response = admin_client.get("/admin/productos")

    assert response.status_code == 200
    text = response.text
    assert "Nuevo producto" in text
    assert "¡Bajo stock!" in text
    assert "Activo: Pan campesino" in text


def test_producto_nuevo_form_landmarks(admin_client):
    response = admin_client.get("/admin/productos/nuevo")

    assert response.status_code == 200
    text = response.text
    assert "Nuevo producto" in text
    assert "Guardar producto" in text
    assert 'id="imagen-preview"' in text


def test_categorias_landmarks(admin_client):
    response = admin_client.get("/admin/categorias")

    assert response.status_code == 200
    text = response.text
    assert "Nueva categoría" in text
    assert "Crear" in text


def test_categorias_inline_edit_landmark(admin_client, producto):
    response = admin_client.get("/admin/categorias")

    assert response.status_code == 200
    text = response.text
    assert "Editar" in text
    assert 'name="nombre"' in text


def test_clientes_landmarks(admin_client, db):
    from app.models import Cliente

    cliente = Cliente(nombre="Ana", correo="ana@test.local", telefono="3001234567")
    cliente.set_password("ana-pass")
    db.session.add(cliente)
    db.session.commit()

    response = admin_client.get("/admin/clientes")

    assert response.status_code == 200
    text = response.text
    assert "Clientes" in text
    assert "Fecha de registro" in text
    assert "ana@test.local" in text
