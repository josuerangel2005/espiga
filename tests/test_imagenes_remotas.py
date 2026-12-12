from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

from app.ui import imagenes_remotas


def _png_bytes() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (4, 4), "red").save(buffer, format="PNG")
    return buffer.getvalue()


class _RespuestaFalsa:
    def __init__(self, datos: bytes) -> None:
        self._datos = datos

    def __enter__(self) -> "_RespuestaFalsa":
        return self

    def __exit__(self, *exc) -> None:
        return None

    def read(self, limite: int | None = None) -> bytes:
        if limite is None:
            return self._datos
        return self._datos[:limite]


@pytest.fixture(autouse=True)
def _fallos_limpios(monkeypatch):
    monkeypatch.setattr(imagenes_remotas, "_FALLOS", set())


def test_ruta_imagen_producto_resuelve_ruta_relativa_en_assets():
    ruta = imagenes_remotas.ruta_imagen_producto("img/productos/pan.webp")

    assert ruta == imagenes_remotas.ASSETS_DIR / "img/productos/pan.webp"


@pytest.mark.parametrize("valor", [None, "", "   "])
def test_ruta_imagen_producto_vacio_es_none(valor):
    assert imagenes_remotas.ruta_imagen_producto(valor) is None


def test_ruta_imagen_producto_descarga_url_una_sola_vez(tmp_path, monkeypatch):
    datos = _png_bytes()
    llamadas = []

    def urlopen_falso(url, timeout=None):
        llamadas.append((url, timeout))
        return _RespuestaFalsa(datos)

    monkeypatch.setattr(imagenes_remotas, "urlopen", urlopen_falso)
    url = "https://cdn.example/pan.png"

    primera = imagenes_remotas.ruta_imagen_producto(url, tmp_path)
    segunda = imagenes_remotas.ruta_imagen_producto(url, tmp_path)

    assert primera is not None
    assert primera == segunda
    assert primera.is_file()
    assert len(llamadas) == 1
    assert llamadas[0][0] == url


def test_ruta_imagen_producto_recuerda_fallos_de_descarga(tmp_path, monkeypatch):
    llamadas = []

    def urlopen_falso(url, timeout=None):
        llamadas.append(url)
        raise OSError("sin red")

    monkeypatch.setattr(imagenes_remotas, "urlopen", urlopen_falso)
    url = "https://cdn.example/roto.png"

    assert imagenes_remotas.ruta_imagen_producto(url, tmp_path) is None
    assert imagenes_remotas.ruta_imagen_producto(url, tmp_path) is None
    assert len(llamadas) == 1
