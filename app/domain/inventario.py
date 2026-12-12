from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database import Base

from .usuario import utcnow_naive


# [POO] Enumeración tipada (StrEnum) que restringe los tipos de movimiento a un
# conjunto cerrado de valores válidos.
class TipoMovimiento(StrEnum):
    ENTRADA = "ENTRADA"
    AJUSTE = "AJUSTE"
    VENTA = "VENTA"
    ANULACION = "ANULACION"


# [POO] Entidad ORM (hereda de Base) que mapea cada movimiento de inventario y
# lo relaciona con su producto y usuario mediante relationship.
class MovimientoInventario(Base):
    __tablename__ = "movimientos_inventario"

    id: Mapped[int] = mapped_column(primary_key=True)
    producto_id: Mapped[int] = mapped_column(ForeignKey("productos.id"), index=True, nullable=False)
    producto = relationship("Producto")
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), index=True)
    usuario = relationship("Usuario", back_populates="movimientos")
    tipo: Mapped[TipoMovimiento] = mapped_column(
        Enum(TipoMovimiento, validate_strings=True), nullable=False
    )
    cantidad: Mapped[int] = mapped_column(Integer, nullable=False)
    stock_resultante: Mapped[int] = mapped_column(Integer, nullable=False)
    motivo: Mapped[str | None] = mapped_column(String(250))
    fecha: Mapped[datetime] = mapped_column(
        DateTime, index=True, nullable=False, default=utcnow_naive
    )
