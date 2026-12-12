"""Invoice service: numbering, local files, uploads and regeneration."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain import Factura
from app.services.almacenamiento import (
    AlmacenamientoArchivos,
    ResultadoAlmacenamiento,
    crear_almacenamiento,
)
from app.services.dto import VentaVista
from app.services.factura_pdf import generar_pdf
from app.services.factura_xml import generar_xml

logger = logging.getLogger(__name__)


# [Funcional] Dataclass inmutable (frozen) con una property de solo lectura que
# formatea el número de factura.
@dataclass(frozen=True, slots=True)
class FacturaVista:
    id: int
    venta_id: int
    numero: int
    prefijo: str
    fecha: object
    pdf_path: str
    xml_path: str
    pdf_url: str | None = None
    xml_url: str | None = None

    @property
    def numero_completo(self) -> str:
        return f"{self.prefijo}-{self.numero:06d}"


def factura_a_vista(factura: Factura) -> FacturaVista:
    return FacturaVista(
        id=factura.id,
        venta_id=factura.venta_id,
        numero=factura.numero,
        prefijo=factura.prefijo,
        fecha=factura.fecha,
        pdf_path=factura.pdf_path,
        xml_path=factura.xml_path,
        pdf_url=factura.pdf_url,
        xml_url=factura.xml_url,
    )


# [Funcional] Apoyo de estilo funcional con efectos secundarios: abre el archivo
# con la aplicación del sistema operativo, así que no se considera pura.
def abrir_archivo(ruta: str | Path) -> bool:
    """Open a file with the operating system's default application."""
    ruta = Path(ruta)
    if not ruta.exists():
        return False
    try:
        if os.name == "nt":
            os.startfile(str(ruta))  # type: ignore[attr-defined]
        else:
            comando = "open" if sys.platform == "darwin" else "xdg-open"
            subprocess.Popen(
                [comando, str(ruta)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        return True
    except OSError:
        logger.exception("No se pudo abrir %s", ruta)
        return False


# [POO] Servicio que recibe la sesión y el puerto de almacenamiento inyectados;
# genera y sube los archivos de la factura apoyándose en funciones de generación.
class ServicioFacturacion:
    """Create and regenerate the invoice PDF/XML for a sale."""

    def __init__(
        self,
        session: Session,
        *,
        config,
        almacenamiento: AlmacenamientoArchivos | None = None,
    ) -> None:
        self.session = session
        self.config = config
        self.almacenamiento = almacenamiento
        self.ultimo_error: str | None = None

    def _almacenamiento(self) -> AlmacenamientoArchivos:
        if self.almacenamiento is None:
            self.almacenamiento = crear_almacenamiento(self.config)
        return self.almacenamiento

    def _siguiente_numero(self, prefijo: str) -> int:
        maximo = self.session.scalar(
            select(func.max(Factura.numero)).where(Factura.prefijo == prefijo)
        )
        return (maximo or 0) + 1

    def _subir(self, ruta: Path, errores: list[str]) -> str | None:
        resultado = self._almacenamiento().guardar(
            ruta, carpeta="facturas", tipo="raw"
        )
        assert isinstance(resultado, ResultadoAlmacenamiento)
        if resultado.error:
            errores.append(resultado.error)
            return None
        return resultado.url_remota

    def generar(self, venta: VentaVista) -> FacturaVista:
        """Generate (or regenerate) the invoice for a sale, never duplicating it."""
        self.ultimo_error = None
        prefijo = self.config.factura_prefijo or "FE"
        factura = self.session.scalar(
            select(Factura).where(Factura.venta_id == venta.id)
        )

        if factura is None:
            numero = self._siguiente_numero(prefijo)
        else:
            numero = factura.numero
            prefijo = factura.prefijo

        directorio = Path(self.config.facturas_dir)
        nombre = f"{prefijo}-{numero:06d}"
        pdf_path = directorio / f"{nombre}.pdf"
        xml_path = directorio / f"{nombre}.xml"

        generar_pdf(pdf_path, venta, self.config, numero=numero, prefijo=prefijo)
        generar_xml(xml_path, venta, self.config, numero=numero, prefijo=prefijo)

        errores: list[str] = []
        pdf_url = self._subir(pdf_path, errores)
        xml_url = self._subir(xml_path, errores)

        if factura is None:
            factura = Factura(
                venta_id=venta.id,
                numero=numero,
                prefijo=prefijo,
                fecha=venta.fecha,
                pdf_path=str(pdf_path),
                xml_path=str(xml_path),
                pdf_url=pdf_url,
                xml_url=xml_url,
            )
            self.session.add(factura)
        else:
            factura.pdf_path = str(pdf_path)
            factura.xml_path = str(xml_path)
            if pdf_url is not None:
                factura.pdf_url = pdf_url
            if xml_url is not None:
                factura.xml_url = xml_url

        self.session.commit()

        if errores:
            self.ultimo_error = " ".join(dict.fromkeys(errores))
            logger.warning("No se pudieron subir los archivos de la factura: %s", self.ultimo_error)

        return factura_a_vista(factura)
