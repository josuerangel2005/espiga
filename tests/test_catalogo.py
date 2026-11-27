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
