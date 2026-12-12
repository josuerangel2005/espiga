from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain import DetalleVenta, DomainError, EstadoVenta, Producto, Venta
from app.domain.usuario import utcnow_naive

from .ventas import _rango_del_dia


# [Funcional] Dataclasses inmutables (frozen) para los resultados de reportes.
@dataclass(frozen=True, slots=True)
class ProductoVendido:
    nombre: str
    unidades: int
    ingresos: Decimal


@dataclass(frozen=True, slots=True)
class VentaDia:
    fecha: date
    total: Decimal
    ventas: int


def _valor_enum(valor: object) -> str:
    return valor.value if hasattr(valor, "value") else str(valor)


# [Funcional] Función casi pura de cálculo de fechas: permite pasar `now` para
# probarla sin depender del reloj y no toca base de datos.
def inicio_periodo(periodo: str, now: datetime | None = None) -> datetime:
    if periodo not in {"dia", "semana", "mes"}:
        raise DomainError("El periodo no es válido.")
    actual = now or utcnow_naive()
    if actual.tzinfo is not None:
        from datetime import timezone

        actual = actual.astimezone(timezone.utc).replace(tzinfo=None)
    if periodo == "dia":
        return actual.replace(hour=0, minute=0, second=0, microsecond=0)
    if periodo == "semana":
        inicio = actual - timedelta(days=actual.weekday())
        return inicio.replace(hour=0, minute=0, second=0, microsecond=0)
    return actual.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


# [POO] Servicio con la sesión inyectada que calcula reportes con agregaciones
# SQL y devuelve dataclasses inmutables.
class GeneradorReportes:
    def __init__(self, session: Session) -> None:
        self.session = session

    def ventas_por_periodo(self, periodo: str) -> Decimal:
        return self._sum_sales(Venta.fecha >= inicio_periodo(periodo))

    def total_ventas(self) -> Decimal:
        return self._sum_sales()

    def numero_ventas(self) -> int:
        return int(
            self.session.scalar(
                select(func.count(Venta.id)).where(Venta.estado == EstadoVenta.COMPLETADA)
            )
            or 0
        )

    def numero_ventas_periodo(self, periodo: str) -> int:
        return int(
            self.session.scalar(
                select(func.count(Venta.id)).where(
                    Venta.estado == EstadoVenta.COMPLETADA,
                    Venta.fecha >= inicio_periodo(periodo),
                )
            )
            or 0
        )

    def ventas_por_dia(
        self, dias: int = 30, now: datetime | None = None
    ) -> tuple[VentaDia, ...]:
        if type(dias) is not int or dias <= 0:
            raise DomainError("El número de días no es válido.")
        base = (now or datetime.now()).date()
        resultado: list[VentaDia] = []
        for offset in range(dias - 1, -1, -1):
            dia = base - timedelta(days=offset)
            _, inicio, fin = _rango_del_dia(dia)
            total = self._sum_sales(Venta.fecha >= inicio, Venta.fecha < fin)
            ventas = int(
                self.session.scalar(
                    select(func.count(Venta.id)).where(
                        Venta.estado == EstadoVenta.COMPLETADA,
                        Venta.fecha >= inicio,
                        Venta.fecha < fin,
                    )
                )
                or 0
            )
            resultado.append(VentaDia(fecha=dia, total=total, ventas=ventas))
        return tuple(resultado)

    def comparacion_metodos(self) -> dict[str, int]:
        consulta = (
            select(Venta.metodo_pago, func.count(Venta.id))
            .where(Venta.estado == EstadoVenta.COMPLETADA)
            .group_by(Venta.metodo_pago)
        )
        return {
            _valor_enum(metodo): int(cantidad)
            for metodo, cantidad in self.session.execute(consulta)
        }

    def productos_mas_vendidos(
        self, limit: int = 10, *, desde: datetime | None = None
    ) -> list[ProductoVendido]:
        if type(limit) is not int or limit < 0:
            raise DomainError("El límite debe ser un entero no negativo.")
        unidades = func.sum(DetalleVenta.cantidad)
        ingresos = func.sum(DetalleVenta.cantidad * DetalleVenta.precio_unitario)
        consulta = (
            select(Producto.nombre, unidades, ingresos)
            .join(DetalleVenta, DetalleVenta.producto_id == Producto.id)
            .join(Venta, Venta.id == DetalleVenta.venta_id)
            .where(Venta.estado == EstadoVenta.COMPLETADA)
            .group_by(Producto.id, Producto.nombre)
            .order_by(unidades.desc(), Producto.nombre)
            .limit(limit)
        )
        if desde is not None:
            consulta = consulta.where(Venta.fecha >= desde)
        return [
            ProductoVendido(
                nombre=nombre,
                unidades=int(cantidad or 0),
                ingresos=Decimal(str(total or 0)).quantize(Decimal("0.01")),
            )
            for nombre, cantidad, total in self.session.execute(consulta)
        ]

    def _sum_sales(self, *filtros) -> Decimal:
        consulta = select(func.coalesce(func.sum(Venta.total), 0)).where(
            Venta.estado == EstadoVenta.COMPLETADA, *filtros
        )
        return Decimal(str(self.session.scalar(consulta) or 0)).quantize(Decimal("0.01"))
