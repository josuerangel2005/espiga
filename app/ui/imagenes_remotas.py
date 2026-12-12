"""Resolve product image sources for previews.

Local relative paths keep working as before. Remote URLs (for example a
Cloudinary secure URL stored in ``Producto.imagen``) are downloaded once into a
local cache so the existing path-based thumbnail code can render them.
"""

from __future__ import annotations

import hashlib
import logging
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen

from PIL import Image

from config import ASSETS_DIR

logger = logging.getLogger(__name__)

TIMEOUT_SEGUNDOS = 5
MAX_BYTES = 5 * 1024 * 1024
EXTENSIONES = {".png", ".jpg", ".jpeg", ".webp"}
CACHE_DIR = ASSETS_DIR / "img/productos/uploads/cache"

# URLs that already failed once. Retrying them on every repaint would freeze the
# UI while the timeout expires, so they fall back to the placeholder this session.
_FALLOS: set[str] = set()


# [Funcional] Predicado puro que decide si un valor es una URL http(s).
def es_url(fuente: object) -> bool:
    texto = str(fuente or "").strip().lower()
    return texto.startswith("https://") or texto.startswith("http://")


def ruta_imagen_producto(
    valor: object, cache_dir: str | Path | None = None
) -> Path | None:
    """Resolve ``Producto.imagen`` to a local path or ``None``.

    Relative values map to ``ASSETS_DIR``. Remote URLs are downloaded once into
    ``cache_dir`` (the shared cache by default); a failed download returns
    ``None`` and is remembered for the rest of the session.
    """
    if valor is None:
        return None
    texto = str(valor).strip()
    if not texto:
        return None
    if not es_url(texto):
        return ASSETS_DIR / texto
    if texto in _FALLOS:
        return None
    ruta = resolver_imagen_local(texto, cache_dir or CACHE_DIR)
    if ruta is None:
        _FALLOS.add(texto)
    return ruta


# [Funcional] Resolución de estilo funcional con efectos secundarios: descarga y
# guarda en caché la imagen remota, por lo que no es una función pura.
def resolver_imagen_local(
    fuente: str | Path | None, cache_dir: str | Path
) -> Path | None:
    """Return a local path for ``fuente``, downloading remote images once."""
    if fuente is None:
        return None
    texto = str(fuente).strip()
    if not texto:
        return None
    if not es_url(texto):
        return Path(texto)

    cache = Path(cache_dir)
    extension = Path(urlparse(texto).path).suffix.lower()
    if extension not in EXTENSIONES:
        extension = ".img"
    nombre = hashlib.sha256(texto.encode("utf-8")).hexdigest()[:32] + extension
    destino = cache / nombre
    if destino.is_file() and destino.stat().st_size > 0:
        return destino

    try:
        cache.mkdir(parents=True, exist_ok=True)
        with urlopen(texto, timeout=TIMEOUT_SEGUNDOS) as respuesta:
            datos = respuesta.read(MAX_BYTES + 1)
    except Exception as error:
        logger.warning(
            "No se pudo descargar la imagen remota %s (%s)",
            urlparse(texto).hostname or "desconocido",
            type(error).__name__,
        )
        return None
    if not datos or len(datos) > MAX_BYTES:
        return None
    try:
        with Image.open(BytesIO(datos)) as imagen:
            imagen.verify()
    except Exception:
        logger.warning("La imagen remota no es válida: %s", destino.name)
        return None

    temporal = destino.with_name(destino.name + ".tmp")
    temporal.write_bytes(datos)
    temporal.replace(destino)
    return destino
