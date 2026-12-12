"""Cash closing use cases: preview, register and history."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import joinedload

from app.domain import CierreCaja, DomainError, EstadoVenta, Usuario, Venta

from .dto import (
    CierreCajaVista,
    PrevisualizacionCajaVista,
    cierre_a_vista,
)
from .validacion import decimal_no_negativo, limpiar


# [POO] Servicio con la sesión inyectada que agrupa los casos de uso del cierre
# de caja y apoya los totales en funciones de agregación SQL (coalesce/sum/count).
class ServicioCaja:
    """Arqueo del efectivo entre dos cierres consecutivos."""

    def __init__(self, session) -> None:
        self.session = session

    def previsualizar(self, *, fondo_inicial: object) -> PrevisualizacionCajaVista:
        fondo = decimal_no_negativo(fondo_inicial, campo="El fondo inicial")
        apertura, ventas_efectivo, numero_ventas = self._ventana()
        esperado = fondo + ventas_efectivo
        return PrevisualizacionCajaVista(
            fecha_apertura=apertura,
            fondo_inicial=fondo,
            ventas_efectivo=ventas_efectivo,
            numero_ventas=numero_ventas,
            efectivo_esperado=esperado,
        )

    def cerrar(
        self,
        *,
        fondo_inicial: object,
        efectivo_contado: object,
        usuario_id: int,
        notas: object = None,
    ) -> CierreCajaVista:
        fondo = decimal_no_negativo(fondo_inicial, campo="El fondo inicial")
        contado = decimal_no_negativo(efectivo_contado, campo="El efectivo contado")
        notas_limpias = limpiar(notas, 250, campo="Las notas")

        usuario = self.session.get(Usuario, usuario_id)
        if usuario is None:
            raise DomainError("El usuario no existe.")

        apertura, ventas_efectivo, numero_ventas = self._ventana()
        esperado = fondo + ventas_efectivo
        cierre = CierreCaja(
            usuario_id=usuario.id,
            fecha_apertura=apertura,
            fondo_inicial=fondo,
            ventas_efectivo=ventas_efectivo,
            numero_ventas=numero_ventas,
            efectivo_esperado=esperado,
            efectivo_contado=contado,
            diferencia=contado - esperado,
            notas=notas_limpias,
        )
        self.session.add(cierre)
        self.session.commit()
        return cierre_a_vista(cierre)

    def historial(self) -> list[CierreCajaVista]:
        consulta = (
            select(CierreCaja)
            .options(joinedload(CierreCaja.usuario))
            .order_by(CierreCaja.fecha_cierre.desc(), CierreCaja.id.desc())
        )
        return [cierre_a_vista(cierre) for cierre in self.session.scalars(consulta)]

    def _ventana(self) -> tuple[object, Decimal, int]:
        ultimo = self.session.scalars(
            select(CierreCaja)
            .order_by(CierreCaja.fecha_cierre.desc(), CierreCaja.id.desc())
            .limit(1)
        ).first()
        apertura = ultimo.fecha_cierre if ultimo is not None else None

        consulta = select(
            func.coalesce(func.sum(Venta.total), 0),
            func.count(Venta.id),
        ).where(Venta.estado == EstadoVenta.COMPLETADA)
        if apertura is not None:
            consulta = consulta.where(Venta.fecha > apertura)

        total, cantidad = self.session.execute(consulta).one()
        ventas_efectivo = Decimal(str(total or 0)).quantize(Decimal("0.01"))
        return apertura, ventas_efectivo, int(cantidad or 0)
