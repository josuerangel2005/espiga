from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database import Base

from .errors import DomainError
from .usuario import utcnow_naive


class MetodoPago(StrEnum):
    EFECTIVO = "EFECTIVO"


class EstadoVenta(StrEnum):
    COMPLETADA = "COMPLETADA"
    ANULADA = "ANULADA"


# [POO] Entidad que concentra el estado y las reglas de una venta: asigna el
# estado por defecto en el constructor, calcula total y cambio, y valida la
# anulación lanzando DomainError cuando se rompe la regla.
class Venta(Base):
    __tablename__ = "ventas"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True, nullable=False)
    usuario = relationship("Usuario", back_populates="ventas")
    fecha: Mapped[datetime] = mapped_column(
        DateTime, index=True, nullable=False, default=utcnow_naive
    )
    metodo_pago: Mapped[MetodoPago] = mapped_column(
        Enum(MetodoPago, validate_strings=True), nullable=False
    )
    total: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    monto_recibido: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    cambio: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    estado: Mapped[EstadoVenta] = mapped_column(
        Enum(EstadoVenta, validate_strings=True), nullable=False
    )
    fecha_anulacion: Mapped[datetime | None] = mapped_column(DateTime)
    motivo_anulacion: Mapped[str | None] = mapped_column(String(250))
    detalles: Mapped[list["DetalleVenta"]] = relationship(
        back_populates="venta",
        cascade="all, delete-orphan",
        order_by="DetalleVenta.id",
    )

    def __init__(self, **kwargs) -> None:
        kwargs.setdefault("estado", EstadoVenta.COMPLETADA)
        super().__init__(**kwargs)

    # [Funcional] calcular_total recorre un generador dentro de sum(); la
    # entidad sigue siendo POO, pero el cálculo interno usa estilo funcional.
    def calcular_total(self) -> Decimal:
        self.total = sum((detalle.subtotal() for detalle in self.detalles), Decimal("0.00"))
        return self.total

    def calcular_cambio(self) -> Decimal:
        self.cambio = self.monto_recibido - self.total
        return self.cambio

    def anular(self, motivo: str) -> None:
        if self.estado is EstadoVenta.ANULADA:
            raise DomainError("La venta ya está anulada.")
        motivo = (motivo or "").strip()
        if not motivo:
            raise DomainError("Indica el motivo de la anulación.")
        self.estado = EstadoVenta.ANULADA
        self.fecha_anulacion = utcnow_naive()
        self.motivo_anulacion = motivo


# [POO] Entidad de línea de venta que expone subtotal() como comportamiento
# propio sobre sus datos (precio unitario por cantidad).
class DetalleVenta(Base):
    __tablename__ = "detalle_venta"

    id: Mapped[int] = mapped_column(primary_key=True)
    venta_id: Mapped[int] = mapped_column(ForeignKey("ventas.id"), nullable=False, index=True)
    producto_id: Mapped[int] = mapped_column(ForeignKey("productos.id"), nullable=False)
    venta = relationship("Venta", back_populates="detalles")
    producto = relationship("Producto")
    cantidad: Mapped[int] = mapped_column(Integer, nullable=False)
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)

    def subtotal(self) -> Decimal:
        return self.precio_unitario * self.cantidad
