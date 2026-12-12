from dataclasses import dataclass
from decimal import Decimal
from typing import Mapping

from .errors import DomainError
from .producto import Producto


# [Funcional] Dataclass inmutable (frozen): ItemCarrito es un valor de solo
# lectura y su subtotal() es una función pura sin efectos secundarios.
@dataclass(frozen=True)
class ItemCarrito:
    producto_id: int
    cantidad: int

    def subtotal(self, precio_unitario: Decimal) -> Decimal:
        return precio_unitario * self.cantidad


# [Funcional] Validador puro: normaliza el identificador y lanza DomainError si
# no es válido, sin depender de estado externo.
def _product_id(producto: Producto | int) -> int:
    identifier = producto.id if isinstance(producto, Producto) else producto
    if type(identifier) is not int or identifier <= 0:
        raise DomainError("El identificador del producto no es válido.")
    return identifier


# [Funcional] Validador puro de la cantidad (entero positivo), reutilizado por
# los métodos del carrito.
def _quantity(cantidad: int) -> int:
    if type(cantidad) is not int or cantidad <= 0:
        raise DomainError("La cantidad debe ser un entero positivo.")
    return cantidad


# [POO] Clase que encapsula el diccionario interno (_items) y hace cumplir sus
# invariantes (máximo de productos distintos), exponiendo solo operaciones
# seguras sobre la colección.
class Carrito:
    """Pure in-memory cart; prices and stock are resolved by the services."""

    MAX_DISTINTOS = 50

    def __init__(self) -> None:
        self._items: dict[int, ItemCarrito] = {}

    @property
    def items(self) -> tuple[ItemCarrito, ...]:
        return tuple(self._items.values())

    @property
    def cantidades(self) -> dict[int, int]:
        return {item.producto_id: item.cantidad for item in self.items}

    def agregar(self, producto: Producto | int, cantidad: int = 1) -> None:
        identifier = _product_id(producto)
        count = _quantity(cantidad)
        current = self._items.get(identifier)
        self._set(identifier, count + (current.cantidad if current else 0))

    def quitar(self, producto: Producto | int) -> None:
        self._items.pop(_product_id(producto), None)

    def actualizar_cantidad(self, producto: Producto | int, cantidad: int) -> None:
        identifier = _product_id(producto)
        if identifier not in self._items:
            raise DomainError("El producto no está en el carrito.")
        self._set(identifier, _quantity(cantidad))

    def establecer(self, producto_id: int, cantidad: int) -> None:
        """Replace a line quantity after the caller has validated stock."""
        self._set(_product_id(producto_id), _quantity(cantidad))

    def _set(self, identifier: int, cantidad: int) -> None:
        is_new = identifier not in self._items
        if is_new and len(self._items) >= self.MAX_DISTINTOS:
            raise DomainError("El carrito admite hasta 50 productos distintos.")
        self._items[identifier] = ItemCarrito(identifier, cantidad)

    def vaciar(self) -> None:
        self._items.clear()

    def calcular_total(self, precios: Mapping[int, Decimal]) -> Decimal:
        total = Decimal("0.00")
        for item in self.items:
            precio = precios.get(item.producto_id)
            if precio is None:
                raise DomainError("El producto ya no existe.")
            total += item.subtotal(precio)
        return total

    def to_dict(self) -> dict[str, int]:
        return {str(item.producto_id): item.cantidad for item in self.items}

    @classmethod
    def from_dict(cls, state: Mapping[str, int]) -> "Carrito":
        cart = cls()
        for identifier, cantidad in state.items():
            cart.agregar(int(identifier), cantidad)
        return cart
