from app import db

from .errors import DomainError


class Categoria(db.Model):
    __tablename__ = "categorias"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(80), unique=True, nullable=False)
    productos = db.relationship("Producto", back_populates="categoria")


class Producto(db.Model):
    __tablename__ = "productos"
    __table_args__ = (
        db.CheckConstraint("stock >= 0", name="producto_stock_nonnegative"),
        db.CheckConstraint("precio >= 0", name="producto_price_nonnegative"),
    )

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(120), nullable=False)
    descripcion = db.Column(db.Text)
    ingredientes = db.Column(db.Text)
    precio = db.Column(db.Numeric(10, 2), nullable=False)
    imagen = db.Column(db.String(250))
    stock = db.Column(db.Integer, default=0, nullable=False)
    activo = db.Column(db.Boolean, default=True, nullable=False)
    categoria_id = db.Column(db.Integer, db.ForeignKey("categorias.id"), nullable=False)
    categoria = db.relationship("Categoria", back_populates="productos")

    def esta_disponible(self):
        return self.activo is not False and (self.stock or 0) > 0

    def actualizar_stock(self, cantidad):
        """Set the absolute stock level, not a relative adjustment."""
        if type(cantidad) is not int or cantidad < 0:
            raise DomainError("La cantidad de inventario no es válida.")
        self.stock = cantidad
