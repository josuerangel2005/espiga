import csv
import io
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.domain import Venta

from .reportes import GeneradorReportes, inicio_periodo

HEADERS = ("Venta", "Fecha", "Estado", "Método de pago", "Vendedor", "Total")
TOP_HEADERS = ("Producto más vendido", "Unidades", "Ingresos")


# [Funcional] Función pura que neutraliza la inyección de fórmulas en celdas CSV,
# sin efectos secundarios.
def _csv_cell(value: object) -> str:
    texto = "" if value is None else str(value)
    first = next((char for char in texto if char not in ("\t", "\r", " ")), "")
    if texto.startswith("\t") or texto.startswith("\r") or first in {"=", "+", "-", "@"}:
        return "'" + texto
    return texto


# [Funcional] Ensambla el CSV con estilo funcional (writer + comprensiones), pero
# lee de la base de datos, así que no es una función pura.
def generar_csv(session: Session, periodo: str = "mes") -> str:
    desde = inicio_periodo(periodo)
    ventas = session.scalars(
        select(Venta)
        .options(joinedload(Venta.usuario))
        .where(Venta.fecha >= desde)
        .order_by(Venta.fecha, Venta.id)
    )
    salida = io.StringIO()
    writer = csv.writer(salida)
    writer.writerow(HEADERS)
    for venta in ventas:
        vendedor = venta.usuario.nombre if venta.usuario is not None else "Sin vendedor"
        writer.writerow(
            [
                _csv_cell(f"#{venta.id}"),
                _csv_cell(venta.fecha.strftime("%d/%m/%Y %H:%M")),
                _csv_cell(venta.estado.value if hasattr(venta.estado, "value") else venta.estado),
                _csv_cell(
                    venta.metodo_pago.value
                    if hasattr(venta.metodo_pago, "value")
                    else venta.metodo_pago
                ),
                _csv_cell(vendedor),
                _csv_cell(f"{venta.total:.2f}"),
            ]
        )
    writer.writerow([])
    writer.writerow(TOP_HEADERS)
    for producto in GeneradorReportes(session).productos_mas_vendidos(10, desde=desde):
        writer.writerow(
            [
                _csv_cell(producto.nombre),
                _csv_cell(producto.unidades),
                _csv_cell(f"{producto.ingresos:.2f}"),
            ]
        )
    return salida.getvalue()


def guardar_csv(path: str | Path, session: Session, periodo: str = "mes") -> Path:
    destino = Path(path)
    destino.write_text(generar_csv(session, periodo), encoding="utf-8")
    return destino
