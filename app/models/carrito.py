from dataclasses import dataclass
from decimal import Decimal

from app import db

from .errors import DomainError
from .producto import Producto


@dataclass(frozen=True)
class ItemCarrito:
    producto_id: int
    cantidad: int

    @property
    def producto(self):
        return db.session.get(Producto, self.producto_id)

    def esta_disponible(self):
        producto = self.producto
        return producto is not None and producto.esta_disponible() and producto.stock >= self.cantidad

    def subtotal(self):
        producto = self.producto
        if producto is None:
            raise DomainError("El producto ya no existe.")
        return producto.precio * self.cantidad


def _product_id(producto):
    identifier = producto.id if isinstance(producto, Producto) else producto
    if type(identifier) is not int or identifier <= 0:
        raise DomainError("El identificador del producto no es válido.")
    return identifier


def _quantity(cantidad):
    if type(cantidad) is not int or cantidad <= 0:
        raise DomainError("La cantidad debe ser un entero positivo.")
    return cantidad


class Carrito:
    def __init__(self):
        self._items = {}

    @property
    def items(self):
        return tuple(self._items.values())

    def agregar(self, producto, cantidad=1):
        identifier = _product_id(producto)
        count = _quantity(cantidad)
        current = self._items.get(identifier)
        self._items[identifier] = ItemCarrito(identifier, count + (current.cantidad if current else 0))

    def quitar(self, producto):
        self._items.pop(_product_id(producto), None)

    def actualizar_cantidad(self, producto, cantidad):
        identifier = _product_id(producto)
        if identifier not in self._items:
            raise DomainError("El producto no está en el carrito.")
        self._items[identifier] = ItemCarrito(identifier, _quantity(cantidad))

    def cambiar_cantidad(self, producto_id, cantidad, *, acumular):
        identifier = _product_id(producto_id)
        producto = db.session.get(Producto, identifier)
        if producto is None or not producto.esta_disponible():
            raise DomainError("El producto no está disponible.")
        current = self._items.get(identifier)
        if not acumular and current is None:
            raise DomainError("El producto no está en el carrito.")
        total = _quantity(cantidad) + (current.cantidad if acumular and current else 0)
        if total > producto.stock:
            raise DomainError("No hay existencias suficientes.")
        if len(self._items) + (current is None) > 50:
            raise DomainError("El carrito admite hasta 50 productos distintos.")
        self._items[identifier] = ItemCarrito(identifier, total)

    def vaciar(self):
        self._items.clear()

    def calcular_total(self):
        return sum((item.subtotal() for item in self.items), Decimal("0.00"))

    def to_dict(self):
        return {str(item.producto_id): item.cantidad for item in self.items}

    @classmethod
    def from_dict(cls, state):
        cart = cls()
        for identifier, cantidad in state.items():
            cart.agregar(int(identifier), cantidad)
        return cart
