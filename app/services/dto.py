"""Immutable view models handed from services to the Tkinter UI."""

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from app.domain import (
    CierreCaja,
    DetalleVenta,
    MovimientoInventario,
    Producto,
    Usuario,
    Venta,
)


# [Funcional] View models inmutables (frozen slots) y funciones puras que mapean
# entidades a DTOs sin efectos secundarios: la UI recibe copias de solo lectura.
@dataclass(frozen=True, slots=True)
class UsuarioVista:
    id: int
    nombre: str
    correo: str
    telefono: str
    es_admin: bool


@dataclass(frozen=True, slots=True)
class ProductoVista:
    id: int
    nombre: str
    descripcion: str
    ingredientes: str
    precio: Decimal
    stock: int
    activo: bool
    categoria_id: int
    categoria: str
    imagen: str
    disponible: bool


@dataclass(frozen=True, slots=True)
class CategoriaVista:
    id: int
    nombre: str
    productos: int = 0


@dataclass(frozen=True, slots=True)
class LineaCarritoVista:
    producto_id: int
    nombre: str
    precio: Decimal
    cantidad: int
    subtotal: Decimal
    stock: int
    imagen: str
    disponible: bool


@dataclass(frozen=True, slots=True)
class CarritoVista:
    lineas: tuple[LineaCarritoVista, ...] = ()
    total: Decimal = Decimal("0.00")
    unidades: int = 0

    @property
    def vacio(self) -> bool:
        return not self.lineas

    @property
    def puede_confirmar(self) -> bool:
        return bool(self.lineas) and all(line.disponible for line in self.lineas)


@dataclass(frozen=True, slots=True)
class LineaVentaVista:
    producto_id: int
    nombre: str
    cantidad: int
    precio_unitario: Decimal
    subtotal: Decimal


@dataclass(frozen=True, slots=True)
class VentaVista:
    id: int
    fecha: datetime
    estado: str
    metodo_pago: str
    total: Decimal
    monto_recibido: Decimal
    cambio: Decimal
    usuario_id: int
    vendedor: str
    fecha_anulacion: datetime | None = None
    motivo_anulacion: str = ""
    lineas: tuple[LineaVentaVista, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class VentaResumenVista:
    id: int
    fecha: datetime
    estado: str
    metodo_pago: str
    total: Decimal
    vendedor: str


@dataclass(frozen=True, slots=True)
class MovimientoVista:
    id: int
    fecha: datetime
    producto_id: int
    producto: str
    tipo: str
    cantidad: int
    stock_resultante: int
    motivo: str
    usuario: str


@dataclass(frozen=True, slots=True)
class PrevisualizacionCajaVista:
    fecha_apertura: datetime | None
    fondo_inicial: Decimal
    ventas_efectivo: Decimal
    numero_ventas: int
    efectivo_esperado: Decimal


@dataclass(frozen=True, slots=True)
class CierreCajaVista:
    id: int
    fecha_apertura: datetime | None
    fecha_cierre: datetime
    usuario_id: int
    vendedor: str
    fondo_inicial: Decimal
    ventas_efectivo: Decimal
    numero_ventas: int
    efectivo_esperado: Decimal
    efectivo_contado: Decimal
    diferencia: Decimal
    notas: str


def _valor_enum(valor: object) -> str:
    return valor.value if hasattr(valor, "value") else str(valor)


def usuario_a_vista(usuario: Usuario) -> UsuarioVista:
    return UsuarioVista(
        id=usuario.id,
        nombre=usuario.nombre,
        correo=usuario.correo,
        telefono=usuario.telefono or "",
        es_admin=usuario.es_admin(),
    )


def producto_a_vista(producto: Producto) -> ProductoVista:
    categoria = producto.categoria.nombre if producto.categoria is not None else ""
    return ProductoVista(
        id=producto.id,
        nombre=producto.nombre,
        descripcion=producto.descripcion or "",
        ingredientes=producto.ingredientes or "",
        precio=producto.precio,
        stock=producto.stock,
        activo=bool(producto.activo),
        categoria_id=producto.categoria_id,
        categoria=categoria,
        imagen=producto.imagen or "",
        disponible=producto.esta_disponible(),
    )


def _linea_venta(detalle: DetalleVenta) -> LineaVentaVista:
    nombre = detalle.producto.nombre if detalle.producto is not None else "Producto"
    return LineaVentaVista(
        producto_id=detalle.producto_id,
        nombre=nombre,
        cantidad=detalle.cantidad,
        precio_unitario=detalle.precio_unitario,
        subtotal=detalle.subtotal(),
    )


def venta_a_vista(venta: Venta) -> VentaVista:
    vendedor = venta.usuario.nombre if venta.usuario is not None else "Sin vendedor"
    return VentaVista(
        id=venta.id,
        fecha=venta.fecha,
        estado=_valor_enum(venta.estado),
        metodo_pago=_valor_enum(venta.metodo_pago),
        total=venta.total,
        monto_recibido=venta.monto_recibido,
        cambio=venta.cambio,
        usuario_id=venta.usuario_id,
        vendedor=vendedor,
        fecha_anulacion=venta.fecha_anulacion,
        motivo_anulacion=venta.motivo_anulacion or "",
        lineas=tuple(_linea_venta(detalle) for detalle in venta.detalles),
    )


def venta_resumen(venta: Venta) -> VentaResumenVista:
    vendedor = venta.usuario.nombre if venta.usuario is not None else "Sin vendedor"
    return VentaResumenVista(
        id=venta.id,
        fecha=venta.fecha,
        estado=_valor_enum(venta.estado),
        metodo_pago=_valor_enum(venta.metodo_pago),
        total=venta.total,
        vendedor=vendedor,
    )


def cierre_a_vista(cierre: CierreCaja) -> CierreCajaVista:
    vendedor = cierre.usuario.nombre if cierre.usuario is not None else "Sin usuario"
    return CierreCajaVista(
        id=cierre.id,
        fecha_apertura=cierre.fecha_apertura,
        fecha_cierre=cierre.fecha_cierre,
        usuario_id=cierre.usuario_id,
        vendedor=vendedor,
        fondo_inicial=cierre.fondo_inicial,
        ventas_efectivo=cierre.ventas_efectivo,
        numero_ventas=cierre.numero_ventas,
        efectivo_esperado=cierre.efectivo_esperado,
        efectivo_contado=cierre.efectivo_contado,
        diferencia=cierre.diferencia,
        notas=cierre.notas or "",
    )


def movimiento_a_vista(movimiento: MovimientoInventario) -> MovimientoVista:
    producto = movimiento.producto.nombre if movimiento.producto is not None else "Producto"
    usuario = movimiento.usuario.nombre if movimiento.usuario is not None else "Sistema"
    return MovimientoVista(
        id=movimiento.id,
        fecha=movimiento.fecha,
        producto_id=movimiento.producto_id,
        producto=producto,
        tipo=_valor_enum(movimiento.tipo),
        cantidad=movimiento.cantidad,
        stock_resultante=movimiento.stock_resultante,
        motivo=movimiento.motivo or "",
        usuario=usuario,
    )
