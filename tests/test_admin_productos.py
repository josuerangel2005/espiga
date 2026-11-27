"""Admin product and category management (RF-14)."""

import io
from decimal import Decimal

import pytest
from PIL import Image, PngImagePlugin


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


def _png(size=(2, 2)):
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text("Comment", "Remove this metadata")
    stream = io.BytesIO()
    Image.new("RGB", size, "red").save(stream, format="PNG", pnginfo=metadata)
    return stream.getvalue()


@pytest.fixture
def uploads(app, tmp_path):
    app.config["UPLOAD_FOLDER"] = str(tmp_path)
    return tmp_path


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


def test_upload_product_image(admin_client, categoria, db, uploads):
    from app.models import Producto

    data = _datos(categoria)
    data["imagen"] = (io.BytesIO(_png()), "pan.png")

    response = admin_client.post(
        "/admin/productos/nuevo", data=data, content_type="multipart/form-data",
    )
    assert response.status_code == 302

    creado = db.session.scalar(db.select(Producto).filter_by(nombre="Baguette"))
    assert creado.imagen.startswith("img/productos/uploads/")
    archivos = list(uploads.iterdir())
    assert len(archivos) == 1
    assert creado.imagen.endswith(archivos[0].name)
    assert archivos[0].name != "pan.png"
    with Image.open(archivos[0]) as image:
        assert image.format == "PNG"
        assert image.size == (2, 2)
        assert image.getpixel((0, 0)) == (255, 0, 0)
        assert not image.info


@pytest.mark.parametrize("payload", [
    b"this is not an image",
    b"\x89PNG\r\n\x1a\n" + b"not decodable",
])
def test_upload_rejects_fake_image(admin_client, categoria, db, uploads, payload):
    from app.models import Producto

    data = _datos(categoria)
    data["imagen"] = (io.BytesIO(payload), "pan.png")

    response = admin_client.post(
        "/admin/productos/nuevo", data=data, content_type="multipart/form-data",
    )
    assert response.status_code == 200
    assert "no es una imagen" in response.text
    assert db.session.scalar(db.select(Producto).filter_by(nombre="Baguette")) is None
    assert list(uploads.iterdir()) == []


def test_upload_rejects_bad_extension(admin_client, categoria, db, uploads):
    from app.models import Producto

    data = _datos(categoria)
    data["imagen"] = (io.BytesIO(_png()), "pan.txt")

    response = admin_client.post(
        "/admin/productos/nuevo", data=data, content_type="multipart/form-data",
    )
    assert response.status_code == 200
    assert "Formato de imagen no permitido" in response.text
    assert db.session.scalar(db.select(Producto).filter_by(nombre="Baguette")) is None
    assert list(uploads.iterdir()) == []


@pytest.mark.parametrize("limit", ["bytes", "pixels"])
def test_upload_rejects_oversized_image(admin_client, categoria, db, uploads, app, limit):
    from app.models import Producto

    # Allow the multipart envelope through so the image byte limit is tested directly.
    app.config["MAX_CONTENT_LENGTH"] = 3 * 1024 * 1024
    oversized = _png() + b"0" * (2 * 1024 * 1024) if limit == "bytes" else _png((4001, 1))
    data = _datos(categoria)
    data["imagen"] = (io.BytesIO(oversized), "pan.png")

    response = admin_client.post(
        "/admin/productos/nuevo", data=data, content_type="multipart/form-data",
    )
    assert response.status_code == 200
    assert "límite" in response.text
    assert db.session.scalar(db.select(Producto).filter_by(nombre="Baguette")) is None
    assert list(uploads.iterdir()) == []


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


def _activo_input(html):
    """Return the rendered <input> tag for the activo field."""
    marker = 'name="activo"'
    position = html.index(marker)
    start = html.rfind("<input", 0, position)
    end = html.index(">", position)
    return html[start:end]


def test_new_product_form_renders_activo_checked(admin_client):
    response = admin_client.get("/admin/productos/nuevo")
    assert response.status_code == 200
    activo = _activo_input(response.text)
    assert "checked" in activo


def test_create_product_active_when_checked(admin_client, categoria, db):
    from app.models import Producto

    response = admin_client.post(
        "/admin/productos/nuevo", data=_datos(categoria, activo="y")
    )
    assert response.status_code == 302
    creado = db.session.scalar(db.select(Producto).filter_by(nombre="Baguette"))
    assert creado.activo is True


def test_create_product_inactive_when_unchecked(admin_client, categoria, db):
    from app.models import Producto

    response = admin_client.post(
        "/admin/productos/nuevo", data=_datos(categoria, activo="0")
    )
    assert response.status_code == 302
    creado = db.session.scalar(db.select(Producto).filter_by(nombre="Baguette"))
    assert creado.activo is False


def test_edit_product_can_deactivate(admin_client, producto, categoria, db):
    from app.models import Producto

    response = admin_client.post(
        f"/admin/productos/{producto.id}/editar",
        data=_datos(categoria, activo="0"),
    )
    assert response.status_code == 302
    db.session.expire_all()
    assert db.session.get(Producto, producto.id).activo is False


def test_edit_form_reflects_inactive_state(admin_client, producto, db):
    producto.activo = False
    db.session.commit()

    response = admin_client.get(f"/admin/productos/{producto.id}/editar")
    assert response.status_code == 200
    assert "checked" not in _activo_input(response.text)


def test_edit_form_reflects_active_state(admin_client, producto):
    response = admin_client.get(f"/admin/productos/{producto.id}/editar")
    assert response.status_code == 200
    assert "checked" in _activo_input(response.text)
