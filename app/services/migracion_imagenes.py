"""Upload existing local product images and store the remote URL.

Products created before Cloudinary support keep a relative path such as
``img/productos/pan.webp`` in ``Producto.imagen``. This service uploads those
files through the configured storage port and replaces the value with the
returned secure URL. It is idempotent: products already holding a URL are
skipped, and a file shared by several products is uploaded only once per run.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import select

from app.domain import Producto
from config import ASSETS_DIR, Config

from .almacenamiento import (
    AlmacenamientoArchivos,
    AlmacenamientoLocal,
    crear_almacenamiento,
)

logger = logging.getLogger(__name__)

CARPETA = "productos"
TIPO = "image"
_TEXTO_ALMACENAMIENTO_LOCAL = (
    "El almacenamiento configurado es local; no se subió ninguna imagen. "
    "Configura CLOUDINARY_URL para usar Cloudinary."
)


# [Funcional] Dataclass frozen que resume el resultado de la migración: sus
# campos no se pueden reasignar. La inmutabilidad es superficial, porque
# `errores` es una lista y su contenido sí podría modificarse.
@dataclass(frozen=True, slots=True)
class ResumenMigracion:
    """Outcome of a migration run."""

    subidas: int = 0
    omitidas: int = 0
    errores: list[str] = field(default_factory=list)
    mensaje: str | None = None


# [Funcional] Predicado puro que detecta si un valor ya es una URL.
def _es_url(valor: str) -> bool:
    texto = valor.strip().lower()
    return texto.startswith("https://") or texto.startswith("http://")


def migrar_imagenes_productos(
    session,
    config: Config,
    *,
    almacenamiento: AlmacenamientoArchivos | None = None,
    assets_dir: str | Path = ASSETS_DIR,
) -> ResumenMigracion:
    """Upload every local product image and store its remote URL.

    ``assets_dir`` is where relative paths resolve from. When the storage is
    local, nothing is uploaded and the returned message explains why.
    """
    almacen = almacenamiento or crear_almacenamiento(config)
    if isinstance(almacen, AlmacenamientoLocal):
        return ResumenMigracion(mensaje=_TEXTO_ALMACENAMIENTO_LOCAL)

    raiz = Path(assets_dir)
    subidas = 0
    omitidas = 0
    errores: list[str] = []
    urls_por_archivo: dict[Path, str] = {}

    for producto in session.scalars(select(Producto).order_by(Producto.id)):
        valor = (producto.imagen or "").strip()
        if not valor or _es_url(valor):
            omitidas += 1
            continue

        ruta = (raiz / valor).resolve()
        if not ruta.is_file():
            omitidas += 1
            continue

        url = urls_por_archivo.get(ruta)
        if url is None:
            resultado = almacen.guardar(ruta, carpeta=CARPETA, tipo=TIPO)
            if resultado.error or not resultado.url_remota:
                detalle = resultado.error or "el almacenamiento no devolvió una URL"
                errores.append(f"{producto.nombre}: {detalle}")
                continue
            url = resultado.url_remota
            urls_por_archivo[ruta] = url

        producto.imagen = url
        subidas += 1

    session.commit()
    return ResumenMigracion(subidas=subidas, omitidas=omitidas, errores=errores)
