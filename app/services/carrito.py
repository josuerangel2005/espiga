from decimal import Decimal

from sqlalchemy.orm import Session

from app.domain import Carrito, DomainError, Producto

from .dto import CarritoVista, LineaCarritoVista
from .validacion import entero_positivo


# [POO] Servicio que compone la sesión de base de datos con el objeto de dominio
# Carrito: valida el stock contra la base y deja el estado del carrito al dominio.
class ServicioCarrito:
    def __init__(self, session: Session, carrito: Carrito) -> None:
        self.session = session
        self.carrito = carrito

    def agregar(self, producto_id: int, cantidad: int = 1) -> None:
        producto = self._producto(producto_id)
        count = entero_positivo(cantidad)
        total = self.carrito.cantidades.get(producto.id, 0) + count
        if total > producto.stock:
            raise DomainError(
                f"Solo hay {producto.stock} unidades disponibles de {producto.nombre}."
            )
        self.carrito.agregar(producto.id, count)

    def establecer(self, producto_id: int, cantidad: int) -> None:
        producto = self._producto(producto_id)
        count = entero_positivo(cantidad)
        if count > producto.stock:
            raise DomainError(
                f"Solo hay {producto.stock} unidades disponibles de {producto.nombre}."
            )
        self.carrito.establecer(producto.id, count)

    def quitar(self, producto_id: int) -> None:
        if type(producto_id) is not int or producto_id <= 0:
            raise DomainError("El producto no es válido.")
        self.carrito.quitar(producto_id)

    def vaciar(self) -> None:
        self.carrito.vaciar()

    # [Funcional] Los totales se calculan con sum() y generadores, sin acumuladores
    # mutables. Las líneas se arman con un bucle for y consultas a la sesión, así
    # que el método no es una función pura.
    def vista(self) -> CarritoVista:
        lineas: list[LineaCarritoVista] = []
        for item in self.carrito.items:
            producto = self.session.get(Producto, item.producto_id)
            if producto is None:
                lineas.append(
                    LineaCarritoVista(
                        producto_id=item.producto_id,
                        nombre="Producto no disponible",
                        precio=Decimal("0.00"),
                        cantidad=item.cantidad,
                        subtotal=Decimal("0.00"),
                        stock=0,
                        imagen="",
                        disponible=False,
                    )
                )
                continue
            lineas.append(
                LineaCarritoVista(
                    producto_id=producto.id,
                    nombre=producto.nombre,
                    precio=producto.precio,
                    cantidad=item.cantidad,
                    subtotal=item.subtotal(producto.precio),
                    stock=producto.stock,
                    imagen=producto.imagen or "",
                    disponible=producto.esta_disponible()
                    and producto.stock >= item.cantidad,
                )
            )
        return CarritoVista(
            lineas=tuple(lineas),
            total=sum((linea.subtotal for linea in lineas), Decimal("0.00")),
            unidades=sum(linea.cantidad for linea in lineas),
        )

    def _producto(self, producto_id: int) -> Producto:
        if type(producto_id) is not int or producto_id <= 0:
            raise DomainError("El producto no es válido.")
        producto = self.session.get(Producto, producto_id)
        if producto is None or not producto.activo:
            raise DomainError("El producto no existe o no está disponible.")
        return producto
