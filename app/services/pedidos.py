import re
import sqlite3

from sqlalchemy.exc import OperationalError

from app import db
from app.models import (
    Cliente, DetallePedido, DomainError, MetodoPedido, Pedido, Producto, TipoEntrega,
)


def _contact_field(contacto, key, maximum):
    value = contacto.get(key) or ""
    if not isinstance(value, str) or len(value.strip()) > maximum:
        raise DomainError("Los datos de contacto no son válidos.")
    return value.strip()


class ServicioPedidos:
    @staticmethod
    def crear_desde_carrito(carrito, metodo, tipo_entrega, contacto, usuario=None):
        """Commit the order and all stock changes together, or roll them all back."""
        try:
            metodo, tipo_entrega = MetodoPedido(metodo), TipoEntrega(tipo_entrega)
        except ValueError as error:
            raise DomainError("El método de pedido o el tipo de entrega no es válido.") from error

        if not carrito.items:
            raise DomainError("El carrito está vacío.")
        if usuario is not None and not isinstance(usuario, Cliente):
            raise DomainError("El pedido debe pertenecer a un cliente.")
        if metodo is MetodoPedido.WEB and usuario is None:
            raise DomainError("Inicia sesión para hacer un pedido web.")

        contacto = dict(contacto or {})
        if usuario is not None:
            contacto.update(nombre_contacto=usuario.nombre, telefono_contacto=usuario.telefono)
        nombre = _contact_field(contacto, "nombre_contacto", 120)
        telefono = _contact_field(contacto, "telefono_contacto", 30)
        direccion = _contact_field(contacto, "direccion_entrega", 250)
        digits = re.sub(r"[^0-9]", "", telefono)
        if not nombre or not re.fullmatch(r"\+?[0-9 ()-]+", telefono) or not 7 <= len(digits) <= 15:
            raise DomainError("Indica un nombre y un teléfono válidos.")
        if tipo_entrega is TipoEntrega.DOMICILIO and not direccion:
            raise DomainError("Indica la dirección de entrega.")

        pedido = Pedido(
            usuario=usuario, nombre_contacto=nombre, telefono_contacto=telefono,
            metodo=metodo, tipo_entrega=tipo_entrega,
            direccion_entrega=direccion if tipo_entrega is TipoEntrega.DOMICILIO else None,
        )
        try:
            # The stock predicate and price read share one statement, even under concurrent checkout.
            for item in sorted(carrito.items, key=lambda item: item.producto_id):
                checkout = (
                    db.update(Producto)
                    .where(Producto.id == item.producto_id, Producto.activo.is_(True),
                           Producto.stock >= item.cantidad)
                    .values(stock=Producto.stock - item.cantidad)
                    .returning(Producto.precio)
                )
                price = db.session.execute(checkout).scalar_one_or_none()
                if price is None:
                    raise DomainError("El producto no está disponible en la cantidad solicitada.")
                pedido.detalles.append(DetallePedido(
                    producto_id=item.producto_id, cantidad=item.cantidad, precio_unitario=price,
                ))
            pedido.calcular_total()
            db.session.add(pedido)
            db.session.commit()
        except OperationalError as error:
            db.session.rollback()
            if isinstance(error.orig, sqlite3.OperationalError) and (
                getattr(error.orig, "sqlite_errorcode", 0) & 0xFF
            ) in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                raise DomainError("No se pudo confirmar el pedido. Inténtalo de nuevo.") from error
            raise
        except Exception:
            db.session.rollback()
            raise
        return pedido
