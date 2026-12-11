"""Tests for the storage port and its Cloudinary backend."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from app.domain import Producto
from app.services import ServicioProductos
from app.services.almacenamiento import (
    AlmacenamientoCloudinary,
    AlmacenamientoLocal,
    crear_almacenamiento,
)
from app.ui.imagenes_remotas import es_url, resolver_imagen_local
from config import Config

URL_REMOTA = (
    "https://res.cloudinary.com/demo/image/upload/v1/espiga/productos/foto.png"
)


def _config(**overrides) -> Config:
    return Config(database_url="sqlite:///:memory:", **overrides)


def _imagen(directorio: Path) -> Path:
    ruta = directorio / "foto.png"
    Image.new("RGB", (8, 8), "red").save(ruta)
    return ruta


class _UploaderFalso:
    def __init__(self, *, respuesta=None, error: Exception | None = None) -> None:
        self.respuesta = respuesta if respuesta is not None else {"secure_url": URL_REMOTA}
        self.error = error
        self.llamadas: list[tuple[str, dict]] = []

    def __call__(self, archivo: str, **opciones):
        self.llamadas.append((archivo, opciones))
        if self.error is not None:
            raise self.error
        return self.respuesta


def test_factory_sin_configuracion_usa_almacenamiento_local():
    assert isinstance(crear_almacenamiento(_config()), AlmacenamientoLocal)


@pytest.mark.parametrize(
    "config",
    [
        _config(cloudinary_url="cloudinary://api:secret@demo"),
        _config(
            cloudinary_cloud_name="demo",
            cloudinary_api_key="api",
            cloudinary_api_secret="secret",
        ),
    ],
)
def test_factory_con_configuracion_usa_cloudinary(config):
    assert isinstance(crear_almacenamiento(config), AlmacenamientoCloudinary)


def test_almacenamiento_local_conserva_la_ruta_sin_url(tmp_path):
    archivo = _imagen(tmp_path)

    resultado = AlmacenamientoLocal().guardar(
        archivo, carpeta="productos", tipo="image"
    )

    assert resultado.ruta_local == archivo
    assert resultado.url_remota is None
    assert resultado.error is None


def test_cloudinary_sube_la_imagen_y_devuelve_la_url(tmp_path):
    archivo = _imagen(tmp_path)
    uploader = _UploaderFalso()
    almacenamiento = AlmacenamientoCloudinary(_config(), uploader=uploader)

    resultado = almacenamiento.guardar(archivo, carpeta="productos", tipo="image")

    assert resultado.url_remota == URL_REMOTA
    assert resultado.error is None
    archivo_enviado, opciones = uploader.llamadas[0]
    assert archivo_enviado == str(archivo)
    assert opciones["resource_type"] == "image"
    assert opciones["folder"] == "espiga/productos"


def test_cloudinary_usa_raw_para_pdf_y_xml(tmp_path):
    archivo = tmp_path / "factura.pdf"
    archivo.write_bytes(b"%PDF-1.4")
    uploader = _UploaderFalso()
    almacenamiento = AlmacenamientoCloudinary(_config(), uploader=uploader)

    resultado = almacenamiento.guardar(archivo, carpeta="facturas", tipo="raw")

    assert resultado.url_remota == URL_REMOTA
    _archivo, opciones = uploader.llamadas[0]
    assert opciones["resource_type"] == "raw"
    assert opciones["folder"] == "espiga/facturas"


def test_cloudinary_falla_y_conserva_el_archivo_local(tmp_path):
    archivo = _imagen(tmp_path)
    uploader = _UploaderFalso(error=RuntimeError("sin conexión"))
    almacenamiento = AlmacenamientoCloudinary(_config(), uploader=uploader)

    resultado = almacenamiento.guardar(archivo, carpeta="productos", tipo="image")

    assert resultado.url_remota is None
    assert resultado.error
    assert resultado.ruta_local == archivo
    assert archivo.is_file()


def test_crear_producto_con_imagen_guarda_la_url_remota(admin, negocio, db, tmp_path):
    origen = _imagen(tmp_path)
    uploader = _UploaderFalso()
    almacenamiento = AlmacenamientoCloudinary(_config(), uploader=uploader)
    uploads = tmp_path / "uploads"

    with db.session() as session:
        producto = ServicioProductos(
            session, uploads, almacenamiento=almacenamiento
        ).crear(
            nombre="Galleta remota",
            categoria_id=negocio.categoria_id,
            precio="2500",
            stock=3,
            imagen_origen=str(origen),
            usuario_id=admin.id,
        )
        fila = session.get(Producto, producto.id)

    assert producto.imagen == URL_REMOTA
    assert fila.imagen == URL_REMOTA
    assert uploader.llamadas
    assert Path(uploader.llamadas[0][0]).is_file()


def test_crear_producto_sin_cloudinary_conserva_ruta_local(admin, negocio, db, tmp_path):
    origen = _imagen(tmp_path)
    uploads = tmp_path / "uploads"

    with db.session() as session:
        producto = ServicioProductos(session, uploads).crear(
            nombre="Galleta local",
            categoria_id=negocio.categoria_id,
            precio="2500",
            stock=3,
            imagen_origen=str(origen),
            usuario_id=admin.id,
        )

    assert producto.imagen.startswith("img/productos/uploads/")
    assert (uploads / Path(producto.imagen).name).is_file()


def test_fallo_de_subida_conserva_la_imagen_local_y_avisa(admin, negocio, db, tmp_path):
    origen = _imagen(tmp_path)
    uploader = _UploaderFalso(error=RuntimeError("sin conexión"))
    almacenamiento = AlmacenamientoCloudinary(_config(), uploader=uploader)
    uploads = tmp_path / "uploads"

    with db.session() as session:
        servicio = ServicioProductos(session, uploads, almacenamiento=almacenamiento)
        producto = servicio.crear(
            nombre="Galleta sin red",
            categoria_id=negocio.categoria_id,
            precio="2500",
            stock=3,
            imagen_origen=str(origen),
            usuario_id=admin.id,
        )

    assert producto.imagen.startswith("img/productos/uploads/")
    assert (uploads / Path(producto.imagen).name).is_file()
    assert servicio.ultimo_error_almacenamiento


def test_es_url_solo_acepta_http_y_https():
    assert es_url("https://res.cloudinary.com/demo/foto.png")
    assert es_url("http://localhost/foto.png")
    assert not es_url("img/productos/uploads/foto.png")
    assert not es_url(None)


def test_resolver_imagen_local_no_descarga_rutas_locales(tmp_path):
    archivo = _imagen(tmp_path)
    cache = tmp_path / "cache"

    assert resolver_imagen_local(archivo, cache) == archivo
    assert resolver_imagen_local("", cache) is None
    assert not cache.exists()
