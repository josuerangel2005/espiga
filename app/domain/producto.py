from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database import Base

from .errors import DomainError


# [POO] Entidad ORM (hereda de Base) con relación uno-a-muchos hacia Producto.
class Categoria(Base):
    __tablename__ = "categorias"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    productos = relationship("Producto", back_populates="categoria")


# [POO] Entidad que reúne datos y reglas: CheckConstraint declara la integridad
# en la base de datos, y esta_disponible() y actualizar_stock() concentran el
# comportamiento del stock. Los atributos siguen siendo públicos (ORM).
class Producto(Base):
    __tablename__ = "productos"
    __table_args__ = (
        CheckConstraint("stock >= 0", name="producto_stock_nonnegative"),
        CheckConstraint("precio >= 0", name="producto_price_nonnegative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120), nullable=False)
    descripcion: Mapped[str | None] = mapped_column(Text)
    ingredientes: Mapped[str | None] = mapped_column(Text)
    precio: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    imagen: Mapped[str | None] = mapped_column(String(250))
    stock: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    activo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    categoria_id: Mapped[int] = mapped_column(ForeignKey("categorias.id"), nullable=False)
    categoria: Mapped[Categoria] = relationship(back_populates="productos")

    def esta_disponible(self) -> bool:
        return self.activo is not False and (self.stock or 0) > 0

    def actualizar_stock(self, cantidad: int) -> None:
        """Set the absolute stock level, not a relative adjustment."""
        if type(cantidad) is not int or cantidad < 0:
            raise DomainError("La cantidad de inventario no es válida.")
        self.stock = cantidad
