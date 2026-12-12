from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.domain import Venta

from .admin import ServicioProductos
from .dto import ProductoVista, VentaResumenVista, venta_resumen
from .reportes import GeneradorReportes, ProductoVendido, VentaDia


# [Funcional] Dataclass inmutable (frozen) que agrega en un solo valor de solo
# lectura el resumen del panel que consume la interfaz.
@dataclass(frozen=True, slots=True)
class PanelVista:
    ventas_dia: Decimal
    ventas_semana: Decimal
    ventas_mes: Decimal
    total_vendido: Decimal
    numero_ventas: int
    comparacion: dict[str, int]
    top_productos: tuple[ProductoVendido, ...]
    bajo_stock: tuple[ProductoVista, ...]
    ultimas_ventas: tuple[VentaResumenVista, ...]
    ventas_dia_count: int = 0
    ventas_semana_count: int = 0
    ventas_mes_count: int = 0
    ventas_por_dia: tuple[VentaDia, ...] = ()


# [POO] Servicio que compone otros servicios (reportes y productos) y la sesión
# inyectada para armar el resumen del panel.
class ServicioPanel:
    def __init__(self, session: Session, uploads_dir: Path) -> None:
        self.session = session
        self.uploads_dir = uploads_dir

    def resumen(self, *, bajo_stock_limite: int = 5, top: int = 5) -> PanelVista:
        reportes = GeneradorReportes(self.session)
        productos = ServicioProductos(self.session, self.uploads_dir)
        ultimas = self.session.scalars(
            select(Venta)
            .options(joinedload(Venta.usuario))
            .order_by(Venta.fecha.desc(), Venta.id.desc())
            .limit(5)
        )
        return PanelVista(
            ventas_dia=reportes.ventas_por_periodo("dia"),
            ventas_semana=reportes.ventas_por_periodo("semana"),
            ventas_mes=reportes.ventas_por_periodo("mes"),
            total_vendido=reportes.total_ventas(),
            numero_ventas=reportes.numero_ventas(),
            comparacion=reportes.comparacion_metodos(),
            top_productos=tuple(reportes.productos_mas_vendidos(top)),
            bajo_stock=tuple(productos.bajo_stock(bajo_stock_limite)),
            ultimas_ventas=tuple(venta_resumen(venta) for venta in ultimas),
            ventas_dia_count=reportes.numero_ventas_periodo("dia"),
            ventas_semana_count=reportes.numero_ventas_periodo("semana"),
            ventas_mes_count=reportes.numero_ventas_periodo("mes"),
            ventas_por_dia=reportes.ventas_por_dia(30),
        )


# [Funcional] Construye tuplas de etiquetas y valores con comprensiones; es de
# estilo funcional, aunque lee de la base de datos (no es pura).
def productos_para_grafica(session: Session, top: int = 5) -> tuple[tuple[str, ...], tuple[int, ...]]:
    productos = GeneradorReportes(session).productos_mas_vendidos(top)
    return (
        tuple(producto.nombre for producto in productos),
        tuple(producto.unidades for producto in productos),
    )


def stock_para_grafica(session: Session, threshold: int = 5) -> tuple[tuple[str, ...], tuple[int, ...]]:
    productos = ServicioProductos(session, Path(".")).bajo_stock(threshold)
    return (
        tuple(producto.nombre for producto in productos),
        tuple(producto.stock for producto in productos),
    )
