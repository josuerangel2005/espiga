import logging
import sqlite3
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import or_, select, update
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.domain import (
    Carrito,
    DetalleVenta,
    DomainError,
    EstadoVenta,
    MetodoPago,
    MovimientoInventario,
    Producto,
    TipoMovimiento,
    Usuario,
    Venta,
)

from .dto import VentaResumenVista, VentaVista, venta_a_vista, venta_resumen
from .validacion import decimal_no_negativo, entero_positivo, limpiar

logger = logging.getLogger(__name__)


# [Funcional] Transformación casi pura: convierte una fecha en el rango UTC de su
# día sin tocar base de datos ni interfaz, por lo que es fácil de probar.
def _rango_del_dia(valor: date | datetime) -> tuple[date, datetime, datetime]:
    """Return the local day and its inclusive [start, end) range as naive UTC."""
    if isinstance(valor, datetime):
        dia = valor.date()
    elif isinstance(valor, date):
        dia = valor
    else:
        raise DomainError("La fecha del filtro no es válida.")
    inicio = datetime.combine(dia, time.min).astimezone(timezone.utc).replace(tzinfo=None)
    fin = (
        datetime.combine(dia + timedelta(days=1), time.min)
        .astimezone(timezone.utc)
        .replace(tzinfo=None)
    )
    return dia, inicio, fin


# [Funcional] Función pura que escapa los comodines de LIKE para que el texto
# del usuario se compare de forma literal.
def _escapar_like(termino: str) -> str:
    """Escape SQL LIKE wildcards so user text is matched literally."""
    return termino.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


# [POO] Servicio que orquesta el caso de uso completo con dependencias inyectadas
# (sesión, config, almacenamiento) y coordina entidades del dominio dentro de una
# transacción.
class ServicioVentas:
    def __init__(self, session: Session, *, config=None, almacenamiento=None) -> None:
        self.session = session
        self.config = config
        self.almacenamiento = almacenamiento
        self.ultimo_error_factura: str | None = None

    def registrar(
        self,
        carrito: Carrito,
        *,
        monto_recibido: object,
        usuario_id: int,
        metodo_pago: str | MetodoPago = MetodoPago.EFECTIVO,
    ) -> VentaVista:
        if not carrito.items:
            raise DomainError("La venta está vacía.")
        usuario = self.session.get(Usuario, usuario_id)
        if usuario is None or not usuario.es_admin():
            raise DomainError("La cuenta no puede registrar ventas.")
        try:
            metodo = MetodoPago(metodo_pago)
        except ValueError as error:
            raise DomainError("El método de pago no es válido.") from error
        recibido = decimal_no_negativo(monto_recibido, campo="El monto recibido")
        venta = Venta(
            usuario=usuario,
            metodo_pago=metodo,
            total=Decimal("0.00"),
            monto_recibido=recibido,
            cambio=Decimal("0.00"),
        )
        self.session.add(venta)
        try:
            # [Funcional] sorted() con una lambda de clave ordena las líneas de
            # forma estable antes de aplicar los UPDATE condicionales.
            for item in sorted(carrito.items, key=lambda linea: linea.producto_id):
                cantidad = entero_positivo(item.cantidad, campo="La cantidad")
                checkout = (
                    update(Producto)
                    .where(
                        Producto.id == item.producto_id,
                        Producto.activo.is_(True),
                        Producto.stock >= cantidad,
                    )
                    .values(stock=Producto.stock - cantidad)
                    .returning(Producto.precio, Producto.stock)
                )
                resultado = self.session.execute(checkout).one_or_none()
                if resultado is None:
                    raise DomainError(
                        "El producto no está disponible en la cantidad solicitada."
                    )
                precio, stock_resultante = resultado
                venta.detalles.append(
                    DetalleVenta(
                        producto_id=item.producto_id,
                        cantidad=cantidad,
                        precio_unitario=precio,
                    )
                )
                self.session.add(
                    MovimientoInventario(
                        producto_id=item.producto_id,
                        usuario=usuario,
                        tipo=TipoMovimiento.VENTA,
                        cantidad=-cantidad,
                        stock_resultante=stock_resultante,
                        motivo="Venta en caja",
                    )
                )
            venta.calcular_total()
            if venta.total <= 0:
                raise DomainError("La venta debe tener un total mayor que cero.")
            if venta.monto_recibido < venta.total:
                raise DomainError("El monto recibido no cubre el total de la venta.")
            venta.calcular_cambio()
            self.session.commit()
        except OperationalError as error:
            self.session.rollback()
            if isinstance(error.orig, sqlite3.OperationalError) and (
                getattr(error.orig, "sqlite_errorcode", 0) & 0xFF
            ) in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                raise DomainError("No se pudo registrar la venta. Inténtalo de nuevo.") from error
            raise
        except Exception:
            self.session.rollback()
            raise
        vista = self.obtener(venta.id)
        self._generar_factura(vista)
        return vista

    def anular(self, venta_id: int, motivo: object, *, usuario_id: int | None = None) -> VentaVista:
        venta = self._entidad(venta_id)
        venta.anular(motivo if isinstance(motivo, str) else "")
        for detalle in venta.detalles:
            restauracion = (
                update(Producto)
                .where(Producto.id == detalle.producto_id)
                .values(stock=Producto.stock + detalle.cantidad)
                .returning(Producto.stock)
            )
            stock_resultante = self.session.execute(restauracion).scalar_one_or_none()
            if stock_resultante is None:
                self.session.rollback()
                raise DomainError("El producto de la venta ya no existe.")
            self.session.add(
                MovimientoInventario(
                    producto_id=detalle.producto_id,
                    usuario_id=usuario_id,
                    tipo=TipoMovimiento.ANULACION,
                    cantidad=detalle.cantidad,
                    stock_resultante=stock_resultante,
                    motivo=f"Anulación de venta #{venta.id}: {venta.motivo_anulacion}",
                )
            )
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        vista = self.obtener(venta.id)
        self._generar_factura(vista)
        return vista

    def _generar_factura(self, venta: VentaVista) -> None:
        """Generate the invoice after the sale is committed; never undo the sale."""
        if self.config is None:
            return
        self.ultimo_error_factura = None
        try:
            from .facturacion import ServicioFacturacion

            servicio = ServicioFacturacion(
                self.session,
                config=self.config,
                almacenamiento=self.almacenamiento,
            )
            servicio.generar(venta)
            if servicio.ultimo_error:
                self.ultimo_error_factura = servicio.ultimo_error
        except Exception:
            self.session.rollback()
            self.ultimo_error_factura = (
                f"No se pudo generar la factura de la venta #{venta.id}. "
                "La venta quedó registrada."
            )
            logger.exception("No se pudo generar la factura de la venta %s", venta.id)

    def obtener(self, venta_id: int) -> VentaVista:
        venta = self._entidad(venta_id)
        return venta_a_vista(venta)

    def listar(
        self,
        *,
        estado: str | None = None,
        limit: int | None = None,
        desde: date | datetime | None = None,
        hasta: date | datetime | None = None,
        texto: str | None = None,
    ) -> list[VentaResumenVista]:
        consulta = select(Venta).options(joinedload(Venta.usuario))
        if estado:
            try:
                consulta = consulta.where(Venta.estado == EstadoVenta(estado))
            except ValueError as error:
                raise DomainError("El estado de la venta no es válido.") from error

        rango_desde = _rango_del_dia(desde) if desde is not None else None
        rango_hasta = _rango_del_dia(hasta) if hasta is not None else None
        if rango_desde and rango_hasta and rango_desde[0] > rango_hasta[0]:
            raise DomainError(
                "La fecha inicial no puede ser posterior a la fecha final."
            )
        if rango_desde:
            consulta = consulta.where(Venta.fecha >= rango_desde[1])
        if rango_hasta:
            consulta = consulta.where(Venta.fecha < rango_hasta[2])

        if texto is not None:
            termino = limpiar(texto, 120, campo="La búsqueda")
            if termino.startswith("#"):
                termino = termino[1:].strip()
            if termino:
                patron = f"%{_escapar_like(termino)}%"
                criterios = [
                    Venta.usuario.has(Usuario.nombre.ilike(patron, escape="\\"))
                ]
                if termino.isdigit():
                    criterios.append(Venta.id == int(termino))
                consulta = consulta.where(or_(*criterios))

        consulta = consulta.order_by(Venta.fecha.desc(), Venta.id.desc())
        if limit is not None:
            if type(limit) is not int or limit < 0:
                raise DomainError("El límite debe ser un entero no negativo.")
            consulta = consulta.limit(limit)
        return [venta_resumen(venta) for venta in self.session.scalars(consulta)]

    def _entidad(self, venta_id: int) -> Venta:
        if type(venta_id) is not int or venta_id <= 0:
            raise DomainError("La venta no es válida.")
        consulta = (
            select(Venta)
            .options(
                joinedload(Venta.usuario),
                selectinload(Venta.detalles).joinedload(DetalleVenta.producto),
            )
            .where(Venta.id == venta_id)
        )
        venta = self.session.scalar(consulta)
        if venta is None:
            raise DomainError("La venta no existe.")
        return venta
