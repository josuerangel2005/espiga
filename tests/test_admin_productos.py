"""Admin product and category management (RF-14)."""

import io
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
def categoria(db):
    from app.models import Categoria

    category = Categoria(nombre="Pan")
    db.session.add(category)
    db.session.commit()
    return category


@pytest.fixture
def producto(db, categoria):
    from app.models import Producto

    product = Producto(nombre="Pan campesino", precio=Decimal("10.00"), stock=100,
                       categoria=categoria)
    db.session.add(product)
    db.session.commit()
    return product


def _datos(categoria, **overrides):
    data = {
        "nombre": "Baguette",
        "descripcion": "Crujiente",
        "ingredientes": "Harina, agua",
        "precio": "3.50",
        "stock": "7",
        "categoria_id": str(categoria.id),
    }
    data.update(overrides)
    return data


def _png(extra=64):
    return b"\x89PNG\r\n\x1a\n" + b"0" * extra


def test_products_list_highlights_low_stock(admin_client, producto, categoria, db):
    producto.stock = 2
    db.session.commit()

    response = admin_client.get("/admin/productos")
    assert response.status_code == 200
    text = response.text
    assert "Pan campesino" in text
    assert "Pan" in text
    assert "¡Bajo stock!" in text


def test_create_product(admin_client, categoria, db):
    from app.models import Producto

    response = admin_client.post("/admin/productos/nuevo", data=_datos(categoria))
    assert response.status_code == 302

    creado = db.session.scalar(db.select(Producto).filter_by(nombre="Baguette"))
    assert creado is not None
    assert creado.precio == Decimal("3.50")
    assert creado.stock == 7
    assert creado.categoria_id == categoria.id
    assert creado.activo is True
    assert creado.imagen == "img/productos/placeholder.svg"


def test_create_product_requires_valid_fields(admin_client, categoria, db):
    from app.models import Producto

    response = admin_client.post("/admin/productos/nuevo", data=_datos(categoria, nombre="", precio="-1"))
    assert response.status_code == 200
    assert db.session.scalar(db.select(Producto).filter_by(nombre="")) is None


def test_edit_product(admin_client, producto, categoria, db):
    from app.models import Producto

    response = admin_client.post(
        f"/admin/productos/{producto.id}/editar",
        data=_datos(categoria, nombre="Pan integral", precio="12.00", stock="5"),
    )
    assert response.status_code == 302

    db.session.expire_all()
    actualizado = db.session.get(Producto, producto.id)
    assert actualizado.nombre == "Pan integral"
    assert actualizado.precio == Decimal("12.00")
    assert actualizado.stock == 5


def test_toggle_product(admin_client, producto, db):
    from app.models import Producto

    response = admin_client.post(f"/admin/productos/{producto.id}/toggle")
    assert response.status_code == 302
    db.session.expire_all()
    assert db.session.get(Producto, producto.id).activo is False

    admin_client.post(f"/admin/productos/{producto.id}/toggle")
    db.session.expire_all()
    assert db.session.get(Producto, producto.id).activo is True


def test_delete_product_without_history(admin_client, producto, db):
    from app.models import Producto

    response = admin_client.post(f"/admin/productos/{producto.id}/eliminar")
    assert response.status_code == 302
    db.session.expire_all()
    assert db.session.get(Producto, producto.id) is None


def test_delete_product_with_order_history_deactivates(admin_client, producto, db):
    from app.models import Carrito, Producto
    from app.services.pedidos import ServicioPedidos

    carrito = Carrito()
    carrito.agregar(producto, 1)
    ServicioPedidos.crear_desde_carrito(
        carrito, "WHATSAPP", "RECOGIDA",
        {"nombre_contacto": "Ana", "telefono_contacto": "3001234567"},
    )

    response = admin_client.post(
        f"/admin/productos/{producto.id}/eliminar", follow_redirects=True,
    )
    assert response.status_code == 200
    assert "desactivó" in response.text
    db.session.expire_all()
    conservado = db.session.get(Producto, producto.id)
    assert conservado is not None and conservado.activo is False


def test_upload_product_image(app, admin_client, categoria, db, tmp_path):
    from app.models import Producto

    app.config["UPLOAD_FOLDER"] = str(tmp_path)
    data = _datos(categoria)
    data["imagen"] = (io.BytesIO(_png()), "pan.png")

    response = admin_client.post(
        "/admin/productos/nuevo", data=data, content_type="multipart/form-data",
    )
    assert response.status_code == 302

    creado = db.session.scalar(db.select(Producto).filter_by(nombre="Baguette"))
    assert creado.imagen.startswith("img/productos/uploads/")
    archivos = list(tmp_path.iterdir())
    assert len(archivos) == 1
    assert creado.imagen.endswith(archivos[0].name)
    assert archivos[0].read_bytes() == _png()


def test_upload_rejects_fake_image(admin_client, categoria, db):
    from app.models import Producto

    data = _datos(categoria)
    data["imagen"] = (io.BytesIO(b"this is not an image"), "pan.png")

    response = admin_client.post(
        "/admin/productos/nuevo", data=data, content_type="multipart/form-data",
    )
    assert response.status_code == 200
    assert "no es una imagen" in response.text
    assert db.session.scalar(db.select(Producto).filter_by(nombre="Baguette")) is None


def test_upload_rejects_bad_extension(admin_client, categoria, db):
    from app.models import Producto

    data = _datos(categoria)
    data["imagen"] = (io.BytesIO(_png()), "pan.txt")

    response = admin_client.post(
        "/admin/productos/nuevo", data=data, content_type="multipart/form-data",
    )
    assert response.status_code == 200
    assert "Formato de imagen no permitido" in response.text
    assert db.session.scalar(db.select(Producto).filter_by(nombre="Baguette")) is None


def test_upload_rejects_oversized_image(admin_client, categoria, db):
    from app.models import Producto

    oversized = _png(2 * 1024 * 1024)
    data = _datos(categoria)
    data["imagen"] = (io.BytesIO(oversized), "pan.png")

    response = admin_client.post(
        "/admin/productos/nuevo", data=data, content_type="multipart/form-data",
    )
    assert response.status_code in (200, 413)
    assert db.session.scalar(db.select(Producto).filter_by(nombre="Baguette")) is None


def test_create_category(admin_client, db):
    from app.models import Categoria

    response = admin_client.post("/admin/categorias", data={"nombre": "Tortas"})
    assert response.status_code == 302
    assert db.session.scalar(db.select(Categoria).filter_by(nombre="Tortas")) is not None


def test_create_duplicate_category_is_refused(admin_client, categoria, db):
    from app.models import Categoria

    response = admin_client.post("/admin/categorias", data={"nombre": "pan"})
    assert response.status_code == 200
    assert "Ya existe una categoría" in response.text
    assert len(db.session.scalars(db.select(Categoria)).all()) == 1


def test_edit_category(admin_client, categoria, db):
    from app.models import Categoria

    response = admin_client.post(
        f"/admin/categorias/{categoria.id}/editar", data={"nombre": "Panes"},
    )
    assert response.status_code == 302
    db.session.expire_all()
    assert db.session.get(Categoria, categoria.id).nombre == "Panes"


def test_delete_category_with_products_is_refused(admin_client, categoria, producto, db):
    from app.models import Categoria

    response = admin_client.post(
        f"/admin/categorias/{categoria.id}/eliminar", follow_redirects=True,
    )
    assert response.status_code == 200
    assert "No se puede eliminar" in response.text
    db.session.expire_all()
    assert db.session.get(Categoria, categoria.id) is not None


def test_delete_empty_category(admin_client, categoria, db):
    from app.models import Categoria

    response = admin_client.post(f"/admin/categorias/{categoria.id}/eliminar")
    assert response.status_code == 302
    db.session.expire_all()
    assert db.session.get(Categoria, categoria.id) is None
