"""Admin dashboard, access control, clients and CSV export (RF-16..RF-19)."""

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
    pedido = ServicioPedidos.crear_desde_carrito(
        carrito, metodo, "RECOGIDA", contacto, usuario=usuario,
    )
    return pedido


def test_anonymous_is_redirected_to_login(client):
    response = client.get("/admin")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_logged_in_non_admin_gets_403(client, cliente_usuario):
    with client.session_transaction() as session:
        session["_user_id"] = str(cliente_usuario.id)
        session["_fresh"] = True
    assert client.get("/admin").status_code == 403
    assert client.get("/admin/pedidos").status_code == 403


def test_dashboard_shows_kpis_and_top_products(admin_client, cliente_usuario, producto, db):
    from app.models import EstadoPedido

    crear_pedido(db, producto, usuario=cliente_usuario, metodo="WEB", cantidad=2)
    crear_pedido(db, producto, cantidad=1, nombre="Visitante")
    cancelado = crear_pedido(db, producto, cantidad=1)
    cancelado.cambiar_estado(EstadoPedido.CANCELADO)
    db.session.commit()

    response = admin_client.get("/admin?periodo=dia")
    assert response.status_code == 200
    text = response.text
    assert "Panel de administración" in text
    # 2 x 10.00 + 1 x 10.00; the cancelled order is excluded.
    assert "30.00" in text
    assert "Pan campesino" in text
    assert "unidades" in text
    assert "Web: <strong>1</strong>" in text or "Web:" in text


def test_dashboard_charts_payload(admin_client, cliente_usuario, producto, db):
    crear_pedido(db, producto, usuario=cliente_usuario, metodo="WEB", cantidad=2)
    crear_pedido(db, producto, cantidad=1, nombre="Visitante")

    response = admin_client.get("/admin/api/graficas?periodo=dia")
    assert response.status_code == 200
    data = response.get_json()
    assert data["periodo"] == "dia"
    assert data["metodos"] == {"labels": ["Web", "WhatsApp"], "values": [1, 1]}
    assert data["productos"] == {"labels": ["Pan campesino"], "values": [3]}
    assert data["ventas"]["dia"] == 30.0
    assert data["total"] == 30.0
    assert data["numero_pedidos"] == 2


def test_charts_require_admin(client):
    assert client.get("/admin/api/graficas").status_code == 302


def test_clients_list_shows_orders_count(admin_client, cliente_usuario, producto, db):
    from app.models import Cliente

    sin_pedidos = Cliente(nombre="Beto", correo="beto@test.local", telefono="3009999999")
    sin_pedidos.set_password("beto-pass")
    db.session.add(sin_pedidos)
    db.session.commit()
    crear_pedido(db, producto, usuario=cliente_usuario, metodo="WEB")

    response = admin_client.get("/admin/clientes")
    assert response.status_code == 200
    text = response.text
    assert "ana@test.local" in text
    assert "beto@test.local" in text
    assert "admin@panaderia.local" not in text
    fila_ana = text.split("ana@test.local", 1)[1].split("</tr>", 1)[0]
    fila_beto = text.split("beto@test.local", 1)[1].split("</tr>", 1)[0]
    assert ">1<" in fila_ana
    assert ">0<" in fila_beto


def test_csv_export_includes_orders_and_top_products(admin_client, producto, db):
    crear_pedido(db, producto, cantidad=2, nombre="=SUM(A1)")

    response = admin_client.get("/admin/reportes.csv?periodo=mes")
    assert response.status_code == 200
    assert response.headers["Content-Type"].startswith("text/csv")
    assert "attachment" in response.headers["Content-Disposition"]
    assert "reporte-mes.csv" in response.headers["Content-Disposition"]
    text = response.get_data(as_text=True)
    assert "Pedido" in text and "Total" in text
    assert "Pan campesino" in text
    assert "Producto más vendido" in text
    # CSV formula injection is neutralized.
    assert "'=SUM(A1)" in text
    assert "\n=SUM(A1)" not in text


def test_csv_export_requires_admin(client):
    assert client.get("/admin/reportes.csv").status_code == 302


@pytest.mark.parametrize("value", ["  =1", "\x01+1", "\u2003-1", " \x7f@name", "\ttext", "\rtext", " Plain"])
def test_csv_export_sanitizes_cell_prefixes(admin_client, producto, db, value):
    import csv
    import io

    producto.nombre = value
    crear_pedido(db, producto)
    response = admin_client.get("/admin/reportes.csv?periodo=mes")
    assert response.status_code == 200
    rows = list(csv.reader(io.StringIO(response.text, newline="")))
    assert rows[-1] == [value if value == " Plain" else "'" + value, "1", "10.00"]


def test_csv_top_products_include_revenue(admin_client, producto, db):
    import csv
    import io

    crear_pedido(db, producto, cantidad=3)

    response = admin_client.get("/admin/reportes.csv?periodo=mes")
    assert response.status_code == 200
    rows = list(csv.reader(io.StringIO(response.text, newline="")))
    header_index = rows.index(["Producto más vendido", "Unidades", "Ingresos"])
    assert rows[header_index + 1] == ["Pan campesino", "3", "30.00"]


def test_dashboard_ranking_shows_revenue(admin_client, producto, db):
    crear_pedido(db, producto, cantidad=2)

    response = admin_client.get("/admin?periodo=dia")
    assert response.status_code == 200
    text = response.text
    assert "Ingresos" in text
    ranking = text.split("Productos más populares", 1)[1]
    assert "$20.00" in ranking
