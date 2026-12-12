from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import select

from app.domain import Categoria, Producto
from app.services.almacenamiento import AlmacenamientoLocal, ResultadoAlmacenamiento
from app.services.migracion_imagenes import migrar_imagenes_productos
from config import Config


class AlmacenamientoFalso:
    def __init__(self, *, error: str | None = None) -> None:
        self.error = error
        self.llamadas: list[tuple[Path, str, str]] = []

    def guardar(self, local_path, *, carpeta: str, tipo: str) -> ResultadoAlmacenamiento:
        ruta = Path(local_path)
        self.llamadas.append((ruta, carpeta, tipo))
        if self.error:
            return ResultadoAlmacenamiento(ruta_local=ruta, error=self.error)
        return ResultadoAlmacenamiento(
            ruta_local=ruta, url_remota=f"https://cdn.example/{ruta.name}"
        )


def _config() -> Config:
    return Config(database_url="sqlite:///:memory:")


def _producto(session, categoria, nombre: str, imagen: str | None) -> Producto:
    producto = Producto(
        nombre=nombre,
        precio=Decimal("1000"),
        imagen=imagen,
        categoria_id=categoria.id,
    )
    session.add(producto)
    session.flush()
    return producto


@pytest.fixture
def escenario(db, tmp_path):
    with db.session() as session:
        categoria = Categoria(nombre="Pan")
        session.add(categoria)
        session.flush()
        (tmp_path / "pan.png").write_bytes(b"png")
        (tmp_path / "croissant.png").write_bytes(b"png")
        _producto(session, categoria, "Pan", "pan.png")
        _producto(session, categoria, "Croissant", "croissant.png")
        _producto(session, categoria, "Baguette", "https://cdn.example/baguette.png")
        _producto(session, categoria, "Sin imagen", None)
        yield session, tmp_path


def _imagenes(session) -> dict[str, str | None]:
    session.flush()
    session.expire_all()
    return {p.nombre: p.imagen for p in session.scalars(select(Producto))}


def test_migra_rutas_locales_y_guarda_url(escenario):
    session, assets = escenario
    almacen = AlmacenamientoFalso()

    resumen = migrar_imagenes_productos(
        session, _config(), almacenamiento=almacen, assets_dir=assets
    )

    assert resumen.subidas == 2
    assert resumen.omitidas == 2
    assert resumen.errores == []
    assert {(carpeta, tipo) for _, carpeta, tipo in almacen.llamadas} == {
        ("productos", "image")
    }
    assert _imagenes(session) == {
        "Pan": "https://cdn.example/pan.png",
        "Croissant": "https://cdn.example/croissant.png",
        "Baguette": "https://cdn.example/baguette.png",
        "Sin imagen": None,
    }


def test_archivo_compartido_se_sube_una_sola_vez(db, tmp_path):
    with db.session() as session:
        categoria = Categoria(nombre="Pan")
        session.add(categoria)
        session.flush()
        (tmp_path / "pan.png").write_bytes(b"png")
        _producto(session, categoria, "Pan", "pan.png")
        _producto(session, categoria, "Pan grande", "pan.png")
        almacen = AlmacenamientoFalso()

        resumen = migrar_imagenes_productos(
            session, _config(), almacenamiento=almacen, assets_dir=tmp_path
        )

        assert resumen.subidas == 2
        assert len(almacen.llamadas) == 1
        assert set(_imagenes(session).values()) == {"https://cdn.example/pan.png"}


def test_migracion_es_idempotente(escenario):
    session, assets = escenario
    almacen = AlmacenamientoFalso()

    migrar_imagenes_productos(
        session, _config(), almacenamiento=almacen, assets_dir=assets
    )
    llamadas_primera = len(almacen.llamadas)
    resumen = migrar_imagenes_productos(
        session, _config(), almacenamiento=almacen, assets_dir=assets
    )

    assert resumen.subidas == 0
    assert len(almacen.llamadas) == llamadas_primera


def test_error_deja_la_ruta_local(escenario):
    session, assets = escenario
    almacen = AlmacenamientoFalso(error="falló la subida")

    resumen = migrar_imagenes_productos(
        session, _config(), almacenamiento=almacen, assets_dir=assets
    )

    assert resumen.subidas == 0
    assert len(resumen.errores) == 2
    assert _imagenes(session)["Pan"] == "pan.png"
    assert _imagenes(session)["Croissant"] == "croissant.png"


def test_almacenamiento_local_no_hace_nada(escenario):
    session, assets = escenario

    resumen = migrar_imagenes_productos(
        session, _config(), almacenamiento=AlmacenamientoLocal(), assets_dir=assets
    )

    assert resumen.subidas == 0
    assert resumen.mensaje
    assert _imagenes(session)["Pan"] == "pan.png"


def test_archivo_inexistente_se_omite(db, tmp_path):
    with db.session() as session:
        categoria = Categoria(nombre="Pan")
        session.add(categoria)
        session.flush()
        _producto(session, categoria, "Fantasma", "no-existe.png")
        almacen = AlmacenamientoFalso()

        resumen = migrar_imagenes_productos(
            session, _config(), almacenamiento=almacen, assets_dir=tmp_path
        )

        assert resumen.subidas == 0
        assert resumen.omitidas == 1
        assert almacen.llamadas == []
