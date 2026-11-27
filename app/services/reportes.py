from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func

from app import db
from app.models import DetallePedido, DomainError, EstadoPedido, MetodoPedido, Pedido, Producto


class GeneradorReportes:
    _active = Pedido.estado != EstadoPedido.CANCELADO

    def ventas_por_periodo(self, periodo):
        """Return sales since the start of the current UTC day, week, or month."""
        today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)
        starts = {
            "dia": today,
            "semana": today - timedelta(days=today.weekday()),
            "mes": today.replace(day=1),
        }
        if periodo not in starts:
            raise DomainError("El período debe ser dia, semana o mes.")
        return self._sum_sales(Pedido.fecha >= starts[periodo])

    def _sum_sales(self, *filters):
        total = db.session.scalar(db.select(func.sum(Pedido.total)).where(self._active, *filters))
        return total if total is not None else Decimal("0.00")

    def total_ventas(self):
        return self._sum_sales()

    def numero_pedidos(self):
        return db.session.scalar(db.select(func.count(Pedido.id)).where(self._active))

    def comparacion_metodos(self):
        orders = db.session.execute(
            db.select(Pedido.metodo, func.count(Pedido.id)).where(self._active).group_by(Pedido.metodo)
        )
        counts = dict.fromkeys((method.value for method in MetodoPedido), 0)
        counts.update((method.value, count) for method, count in orders)
        return counts

    def productos_mas_vendidos(self, limit=10):
        """Return (product name, units sold) pairs, highest quantity first."""
        if type(limit) is not int or limit < 0:
            raise DomainError("El límite debe ser un entero no negativo.")
        units = func.sum(DetallePedido.cantidad)
        query = (
            db.select(Producto.nombre, units)
            .join(DetallePedido, DetallePedido.producto_id == Producto.id)
            .join(Pedido, Pedido.id == DetallePedido.pedido_id)
            .where(self._active)
            .group_by(Producto.id, Producto.nombre)
            .order_by(units.desc(), Producto.id)
            .limit(limit)
        )
        return [tuple(row) for row in db.session.execute(query)]
