"""Invoice persistence model."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base

from .usuario import utcnow_naive


# [POO] Entidad ORM con una restricción de unicidad declarativa (prefijo+número)
# y una property de solo lectura que formatea el número de factura.
class Factura(Base):
    """Generated invoice for a sale (PDF + UBL XML)."""

    __tablename__ = "facturas"
    __table_args__ = (
        UniqueConstraint("prefijo", "numero", name="uq_factura_prefijo_numero"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    venta_id: Mapped[int] = mapped_column(
        ForeignKey("ventas.id"), unique=True, nullable=False, index=True
    )
    numero: Mapped[int] = mapped_column(Integer, nullable=False)
    prefijo: Mapped[str] = mapped_column(String(10), nullable=False)
    fecha: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow_naive
    )
    pdf_path: Mapped[str] = mapped_column(String(500), nullable=False)
    xml_path: Mapped[str] = mapped_column(String(500), nullable=False)
    pdf_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    xml_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    @property
    def numero_completo(self) -> str:
        return f"{self.prefijo}-{self.numero:06d}"
