import pytest

from app.models import Categoria, Producto


@pytest.fixture
def productos(db):
    panes = Categoria(nombre="Panes")
    tortas = Categoria(nombre="Tortas")
    products = [
        Producto(nombre="Pan francés", precio=2500, stock=4, categoria=panes),
        Producto(nombre="Pan integral", precio=3900, stock=2, categoria=panes),
        Producto(nombre="Tarta de limón", precio=6500, stock=0, categoria=tortas),
        Producto(nombre="Producto oculto", precio=1000, stock=6, categoria=panes, activo=False),
    ]
    db.session.add_all(products)
    db.session.commit()
    return products


def test_catalog_search_filter_and_detail(client, productos):
    pan, integral, tarta, oculto = productos
    home = client.get("/")
    assert home.status_code == 200
    assert "Pan francés" in home.text and "Tarta de limón" in home.text
    assert "Producto oculto" not in home.text
    filtered = client.get("/", query_string={"categoria": pan.categoria_id, "q": "INTEGRAL"})
    assert "Pan integral" in filtered.text
    assert "Pan francés" not in filtered.text and "Tarta de limón" not in filtered.text
    assert client.get("/?q=%25").status_code == 200
    detail = client.get(f"/producto/{pan.id}")
    assert detail.status_code == 200
    assert "Pan francés" in detail.text and "Pan integral" in detail.text
    assert "Tarta de limón" not in detail.text and "Producto oculto" not in detail.text
    assert "Agotado" in client.get(f"/producto/{tarta.id}").text
    assert client.get(f"/producto/{oculto.id}").status_code == 404
    assert client.get("/producto/999").status_code == 404


@pytest.mark.parametrize(("order", "first", "selected"), [
    ("precio_asc", "Pan integral", "precio_asc"),
    ("precio_desc", "Pan francés", "precio_desc"),
    ("nombre", "Pan francés", "nombre"),
    ("unknown", "Pan francés", ""),
])
def test_catalog_sort_keeps_category_search_and_active_filter(client, db, productos, order, first, selected):
    pan, integral, _, _ = productos
    integral.precio = 2000
    db.session.commit()

    response = client.get("/", query_string={"categoria": pan.categoria_id, "q": "Pan", "orden": order})
    assert response.status_code == 200
    html = response.text
    assert html.index(f'aria-label="{first}"') == min(
        html.index(f'aria-label="{product.nombre}"') for product in (pan, integral)
    )
    assert "Tarta de limón" not in html and "Producto oculto" not in html
    assert 'aria-label="Ordenar productos"' in html
    assert f'value="{selected}" selected' in html
    assert f'name="categoria" value="{pan.categoria_id}"' in html
    assert 'name="q" value="Pan"' in html
    assert "lucide-sliders-horizontal" in html
    if selected:
        assert f'href="/?q=Pan&amp;orden={selected}#catalogo"' in html
        assert f'name="orden" value="{selected}"' in html
    else:
        assert "orden=unknown" not in html
    assert db.session.get(Producto, integral.id).precio == 2000
