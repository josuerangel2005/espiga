from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database import Base

from .usuario import utcnow_naive


# [POO] Entidad ORM que hereda de Base: representa un arqueo de caja como una
# "foto" persistente (solo columnas mapeadas, con su relación a Usuario).
class CierreCaja(Base):
    """Snapshot of the cash register at the moment a shift is closed."""

    __tablename__ = "cierres_caja"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True, nullable=False)
    usuario = relationship("Usuario")
    fecha_apertura: Mapped[datetime | None] = mapped_column(DateTime)
    fecha_cierre: Mapped[datetime] = mapped_column(
        DateTime, index=True, nullable=False, default=utcnow_naive
    )
    fondo_inicial: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    ventas_efectivo: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    numero_ventas: Mapped[int] = mapped_column(Integer, nullable=False)
    efectivo_esperado: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    efectivo_contado: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    diferencia: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    notas: Mapped[str | None] = mapped_column(String(250))
