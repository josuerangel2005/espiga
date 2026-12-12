"""Storage port with a local implementation and an optional Cloudinary backend.

Every file is written locally first. When Cloudinary is configured the same file
is uploaded and its remote URL is returned; an upload failure always keeps the
local copy so no image or invoice is ever lost.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable
from urllib.parse import unquote, urlparse

from config import Config

logger = logging.getLogger(__name__)

DEFAULT_FOLDER = "espiga"
TIPO_IMAGEN = "image"


# [Funcional] Dataclass inmutable (frozen) que representa el resultado de
# guardar un archivo; se trata como un valor de solo lectura.
@dataclass(frozen=True, slots=True)
class ResultadoAlmacenamiento:
    """Outcome of storing one file."""

    ruta_local: Path
    url_remota: str | None = None
    error: str | None = None


# [POO] Puerto (Protocol) que define el contrato de almacenamiento. Los servicios
# dependen de esta interfaz y no de una implementación concreta: polimorfismo.
@runtime_checkable
class AlmacenamientoArchivos(Protocol):
    """Port used by services that persist files."""

    def guardar(
        self, local_path: str | Path, *, carpeta: str, tipo: str
    ) -> ResultadoAlmacenamiento:
        ...


# [POO] Implementación del puerto que conserva los archivos en disco local.
class AlmacenamientoLocal:
    """Keeps every file in the local directory that already received it."""

    def guardar(
        self, local_path: str | Path, *, carpeta: str, tipo: str
    ) -> ResultadoAlmacenamiento:
        return ResultadoAlmacenamiento(ruta_local=Path(local_path))


# [POO] Otra implementación del mismo puerto que sube a Cloudinary. Al compartir
# la interfaz es intercambiable (patrón estrategia) y guarda estado privado
# inyectado en el constructor.
class AlmacenamientoCloudinary:
    """Uploads a local file to Cloudinary and keeps it on failure."""

    def __init__(self, config: Config, *, uploader=None) -> None:
        self._config = config
        self._uploader = uploader
        self._folder = (
            (config.cloudinary_folder or DEFAULT_FOLDER).strip("/") or DEFAULT_FOLDER
        )

    def guardar(
        self, local_path: str | Path, *, carpeta: str, tipo: str
    ) -> ResultadoAlmacenamiento:
        ruta = Path(local_path)
        uploader = self._resolver_uploader()
        if uploader is None:
            return ResultadoAlmacenamiento(
                ruta_local=ruta,
                error=(
                    "No se pudo configurar Cloudinary; "
                    "se conservó el archivo local."
                ),
            )
        try:
            respuesta = uploader(
                str(ruta),
                resource_type=TIPO_IMAGEN if tipo == TIPO_IMAGEN else "raw",
                folder=self._carpeta(carpeta),
                use_filename=True,
                unique_filename=True,
                overwrite=False,
            )
        except Exception as error:
            logger.warning(
                "Cloudinary upload failed for %s (%s)",
                ruta.name,
                type(error).__name__,
            )
            return ResultadoAlmacenamiento(
                ruta_local=ruta,
                error=(
                    "No se pudo subir el archivo a Cloudinary; "
                    "se conservó el archivo local."
                ),
            )
        url = (respuesta or {}).get("secure_url") or (respuesta or {}).get("url")
        if not url:
            return ResultadoAlmacenamiento(
                ruta_local=ruta,
                error="Cloudinary no devolvió una URL para el archivo.",
            )
        return ResultadoAlmacenamiento(ruta_local=ruta, url_remota=str(url))

    def _carpeta(self, carpeta: str) -> str:
        limpia = str(carpeta or "").strip("/")
        return f"{self._folder}/{limpia}" if limpia else self._folder

    def _resolver_uploader(self):
        if self._uploader is None:
            try:
                self._uploader = _configurar_cloudinary(self._config)
            except Exception as error:
                logger.warning(
                    "Cloudinary configuration failed (%s)", type(error).__name__
                )
                return None
        return self._uploader


# [POO] Fábrica que devuelve una implementación del puerto según la configuración;
# el resto del código no sabe cuál concreta recibió.
def crear_almacenamiento(config: Config, *, uploader=None) -> AlmacenamientoArchivos:
    """Return the Cloudinary backend when configured, otherwise local storage."""
    if _cloudinary_configurado(config):
        return AlmacenamientoCloudinary(config, uploader=uploader)
    return AlmacenamientoLocal()


def _cloudinary_configurado(config: Config) -> bool:
    if (config.cloudinary_url or "").strip():
        return True
    return all(
        (getattr(config, campo) or "").strip()
        for campo in (
            "cloudinary_cloud_name",
            "cloudinary_api_key",
            "cloudinary_api_secret",
        )
    )


def _configurar_cloudinary(config: Config):
    import cloudinary
    import cloudinary.uploader

    url = (config.cloudinary_url or "").strip()
    if url:
        partes = urlparse(url)
        cloud_name = partes.hostname or ""
        api_key = unquote(partes.username or "")
        api_secret = unquote(partes.password or "")
        if not cloud_name or not api_key or not api_secret:
            raise ValueError("CLOUDINARY_URL inválida.")
    else:
        cloud_name = (config.cloudinary_cloud_name or "").strip()
        api_key = (config.cloudinary_api_key or "").strip()
        api_secret = (config.cloudinary_api_secret or "").strip()
        if not (cloud_name and api_key and api_secret):
            raise ValueError("Cloudinary no está configurado.")

    cloudinary.config(
        cloud_name=cloud_name,
        api_key=api_key,
        api_secret=api_secret,
        secure=True,
    )
    return cloudinary.uploader.upload
