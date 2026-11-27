from datetime import datetime, timezone
from decimal import Decimal
from enum import StrEnum

from app import db

from .errors import DomainError


class EstadoPedido(StrEnum):
    PENDIENTE = "PENDIENTE"
    EN_PREPARACION = "EN_PREPARACION"
    LISTO = "LISTO"
    ENTREGADO = "ENTREGADO"
    CANCELADO = "CANCELADO"


class MetodoPedido(StrEnum):
    WEB = "WEB"
    WHATSAPP = "WHATSAPP"


class TipoEntrega(StrEnum):
    RECOGIDA = "RECOGIDA"
    DOMICILIO = "DOMICILIO"


_NEXT_STATE = {
    EstadoPedido.PENDIENTE: EstadoPedido.EN_PREPARACION,
    EstadoPedido.EN_PREPARACION: EstadoPedido.LISTO,
    EstadoPedido.LISTO: EstadoPedido.ENTREGADO,
}


class Pedido(db.Model):
    __tablename__ = "pedidos"

    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"), index=True)
    usuario = db.relationship("Usuario", backref="pedidos")
    nombre_contacto = db.Column(db.String(120), nullable=False)
    telefono_contacto = db.Column(db.String(30), nullable=False)
    fecha = db.Column(db.DateTime, index=True, nullable=False,
                      default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    estado = db.Column(db.Enum(EstadoPedido, validate_strings=True), nullable=False)
    total = db.Column(db.Numeric(10, 2), nullable=False)
    metodo = db.Column(db.Enum(MetodoPedido, validate_strings=True), nullable=False)
    tipo_entrega = db.Column(db.Enum(TipoEntrega, validate_strings=True), nullable=False)
    direccion_entrega = db.Column(db.String(250))
    detalles = db.relationship("DetallePedido", back_populates="pedido",
                               cascade="all, delete-orphan", order_by="DetallePedido.id")

    def __init__(self, **kwargs):
        kwargs.setdefault("estado", EstadoPedido.PENDIENTE)
        super().__init__(**kwargs)

    def cambiar_estado(self, estado):
        try:
            target = EstadoPedido(estado)
        except ValueError as error:
            raise DomainError("Estado de pedido no válido.") from error
        next_state = _NEXT_STATE.get(self.estado)
        if next_state is None or target not in (next_state, EstadoPedido.CANCELADO):
            raise DomainError(f"No se puede cambiar de {self.estado} a {target}.")
        self.estado = target

    def calcular_total(self):
        self.total = sum((detail.subtotal() for detail in self.detalles), Decimal("0.00"))
        return self.total


class DetallePedido(db.Model):
    __tablename__ = "detalle_pedido"

    id = db.Column(db.Integer, primary_key=True)
    pedido_id = db.Column(db.Integer, db.ForeignKey("pedidos.id"), nullable=False, index=True)
    producto_id = db.Column(db.Integer, db.ForeignKey("productos.id"), nullable=False)
    pedido = db.relationship("Pedido", back_populates="detalles")
    producto = db.relationship("Producto")
    cantidad = db.Column(db.Integer, nullable=False)
    precio_unitario = db.Column(db.Numeric(10, 2), nullable=False)

    def subtotal(self):
        return self.precio_unitario * self.cantidad
