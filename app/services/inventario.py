from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.domain import (
    DomainError,
    MovimientoInventario,
    Producto,
    TipoMovimiento,
)

from .dto import MovimientoVista, ProductoVista, movimiento_a_vista, producto_a_vista
from .validacion import entero_no_negativo, requerido


class ServicioInventario:
    def __init__(self, session: Session) -> None:
        self.session = session

    def ajustar(
        self,
        producto_id: int,
        nuevo_stock: object,
        motivo: object,
        *,
        usuario_id: int | None = None,
    ) -> ProductoVista:
        if type(producto_id) is not int or producto_id <= 0:
            raise DomainError("El producto no es válido.")
        producto = self.session.get(Producto, producto_id)
        if producto is None:
            raise DomainError("El producto no existe.")
        stock = entero_no_negativo(nuevo_stock, campo="El stock")
        razon = requerido(motivo, 250, campo="El motivo")
        anterior = producto.stock
        delta = stock - anterior
        if delta == 0:
            return producto_a_vista(producto)
        producto.actualizar_stock(stock)
        self.session.add(
            MovimientoInventario(
                producto=producto,
                usuario_id=usuario_id,
                tipo=TipoMovimiento.AJUSTE,
                cantidad=delta,
                stock_resultante=stock,
                motivo=razon,
            )
        )
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return producto_a_vista(producto)

    def movimientos(
        self,
        producto_id: int | None = None,
        *,
        limit: int | None = None,
    ) -> list[MovimientoVista]:
        consulta = select(MovimientoInventario).options(
            joinedload(MovimientoInventario.producto),
            joinedload(MovimientoInventario.usuario),
        )
        if producto_id is not None:
            if type(producto_id) is not int or producto_id <= 0:
                raise DomainError("El producto no es válido.")
            consulta = consulta.where(MovimientoInventario.producto_id == producto_id)
        consulta = consulta.order_by(
            MovimientoInventario.fecha.desc(), MovimientoInventario.id.desc()
        )
        if limit is not None:
            if type(limit) is not int or limit < 0:
                raise DomainError("El límite debe ser un entero no negativo.")
            consulta = consulta.limit(limit)
        return [movimiento_a_vista(item) for item in self.session.scalars(consulta)]
