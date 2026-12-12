import logging
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, joinedload

from app.domain import (
    Categoria,
    DetalleVenta,
    DomainError,
    MovimientoInventario,
    Producto,
    TipoMovimiento,
)

from .almacenamiento import AlmacenamientoArchivos, AlmacenamientoLocal
from .dto import CategoriaVista, ProductoVista, producto_a_vista
from .imagenes import guardar_imagen
from .validacion import (
    decimal_no_negativo,
    entero_no_negativo,
    limpiar,
    requerido,
)

logger = logging.getLogger(__name__)

PLACEHOLDER = "img/productos/placeholder.svg"


def _categoria_a_vista(categoria: Categoria, productos: int = 0) -> CategoriaVista:
    return CategoriaVista(id=categoria.id, nombre=categoria.nombre, productos=productos)


# [POO] Servicio con sesión y almacenamiento inyectados (composición/estrategia):
# agrupa la administración de productos y delega las imágenes al puerto de
# almacenamiento.
class ServicioProductos:
    def __init__(
        self,
        session: Session,
        uploads_dir: Path,
        *,
        almacenamiento: AlmacenamientoArchivos | None = None,
    ) -> None:
        self.session = session
        self.uploads_dir = uploads_dir
        self.almacenamiento = almacenamiento or AlmacenamientoLocal()
        self.ultimo_error_almacenamiento: str | None = None

    def listar(self) -> list[ProductoVista]:
        consulta = (
            select(Producto)
            .options(joinedload(Producto.categoria))
            .order_by(Producto.categoria_id, Producto.nombre)
        )
        return [producto_a_vista(producto) for producto in self.session.scalars(consulta)]

    def crear(
        self,
        *,
        nombre: object,
        categoria_id: object,
        precio: object,
        stock: object,
        descripcion: object = "",
        ingredientes: object = "",
        activo: bool = True,
        imagen_origen: str | Path | None = None,
        usuario_id: int | None = None,
    ) -> ProductoVista:
        self.ultimo_error_almacenamiento = None
        categoria = self._categoria(categoria_id)
        producto = Producto(
            nombre=requerido(nombre, 120, campo="El nombre"),
            categoria=categoria,
            precio=decimal_no_negativo(precio, campo="El precio"),
            stock=entero_no_negativo(stock, campo="El stock"),
            descripcion=limpiar(descripcion, 2000, campo="La descripción"),
            ingredientes=limpiar(ingredientes, 2000, campo="Los ingredientes"),
            activo=bool(activo),
            imagen=PLACEHOLDER,
        )
        if imagen_origen is not None:
            producto.imagen = self._procesar_imagen(str(imagen_origen))
        self.session.add(producto)
        try:
            self.session.flush()
            if producto.stock:
                self.session.add(
                    MovimientoInventario(
                        producto=producto,
                        usuario_id=usuario_id,
                        tipo=TipoMovimiento.ENTRADA,
                        cantidad=producto.stock,
                        stock_resultante=producto.stock,
                        motivo="Stock inicial",
                    )
                )
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return producto_a_vista(producto)

    def actualizar(
        self,
        producto_id: int,
        *,
        nombre: object,
        categoria_id: object,
        precio: object,
        stock: object,
        descripcion: object = "",
        ingredientes: object = "",
        activo: bool = True,
        imagen_origen: str | Path | None = None,
        usuario_id: int | None = None,
    ) -> ProductoVista:
        self.ultimo_error_almacenamiento = None
        producto = self._producto(producto_id)
        categoria = self._categoria(categoria_id)
        anterior = producto.stock
        producto.nombre = requerido(nombre, 120, campo="El nombre")
        producto.categoria = categoria
        producto.precio = decimal_no_negativo(precio, campo="El precio")
        producto.stock = entero_no_negativo(stock, campo="El stock")
        producto.descripcion = limpiar(descripcion, 2000, campo="La descripción")
        producto.ingredientes = limpiar(ingredientes, 2000, campo="Los ingredientes")
        producto.activo = bool(activo)
        if imagen_origen is not None:
            producto.imagen = self._procesar_imagen(str(imagen_origen))
        if producto.stock != anterior:
            self.session.add(
                MovimientoInventario(
                    producto=producto,
                    usuario_id=usuario_id,
                    tipo=TipoMovimiento.AJUSTE,
                    cantidad=producto.stock - anterior,
                    stock_resultante=producto.stock,
                    motivo="Ajuste desde edición de producto",
                )
            )
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return producto_a_vista(producto)

    def alternar_activo(self, producto_id: int) -> ProductoVista:
        producto = self._producto(producto_id)
        producto.activo = not producto.activo
        self.session.commit()
        return producto_a_vista(producto)

    def eliminar(self, producto_id: int) -> str:
        producto = self._producto(producto_id)
        tiene_ventas = self.session.scalar(
            select(DetalleVenta.id).where(DetalleVenta.producto_id == producto.id).limit(1)
        )
        if tiene_ventas is not None:
            producto.activo = False
            self.session.commit()
            return "desactivado"
        self.session.execute(
            delete(MovimientoInventario).where(
                MovimientoInventario.producto_id == producto.id
            )
        )
        self.session.delete(producto)
        self.session.commit()
        return "eliminado"

    def bajo_stock(self, threshold: int = 5) -> list[ProductoVista]:
        limite = entero_no_negativo(threshold, campo="El umbral")
        consulta = (
            select(Producto)
            .options(joinedload(Producto.categoria))
            .where(Producto.activo.is_(True), Producto.stock <= limite)
            .order_by(Producto.stock, Producto.nombre)
        )
        return [producto_a_vista(producto) for producto in self.session.scalars(consulta)]

    def _procesar_imagen(self, origen: str) -> str | None:
        """Store the image locally and upload it when remote storage is configured."""
        relativa = guardar_imagen(origen, self.uploads_dir)
        if relativa is None:
            return None
        archivo = Path(self.uploads_dir) / Path(relativa).name
        resultado = self.almacenamiento.guardar(
            archivo, carpeta="productos", tipo="image"
        )
        if resultado.error:
            logger.warning(
                "No se pudo subir la imagen %s a Cloudinary: %s",
                archivo.name,
                resultado.error,
            )
            self.ultimo_error_almacenamiento = resultado.error
            return relativa
        return resultado.url_remota or relativa

    def _producto(self, producto_id: int) -> Producto:
        if type(producto_id) is not int or producto_id <= 0:
            raise DomainError("El producto no es válido.")
        producto = self.session.get(Producto, producto_id)
        if producto is None:
            raise DomainError("El producto no existe.")
        return producto

    def _categoria(self, categoria_id: object) -> Categoria:
        if type(categoria_id) is not int or categoria_id <= 0:
            raise DomainError("La categoría no es válida.")
        categoria = self.session.get(Categoria, categoria_id)
        if categoria is None:
            raise DomainError("La categoría no existe.")
        return categoria


# [POO] Servicio con la sesión inyectada para gestionar categorías, incluidas las
# reglas de unicidad y de "categoría sin productos".
class ServicioCategorias:
    def __init__(self, session: Session) -> None:
        self.session = session

    def listar(self) -> list[CategoriaVista]:
        consulta = (
            select(Categoria, func.count(Producto.id))
            .outerjoin(Producto, Producto.categoria_id == Categoria.id)
            .group_by(Categoria.id)
            .order_by(Categoria.nombre)
        )
        return [
            _categoria_a_vista(categoria, productos)
            for categoria, productos in self.session.execute(consulta)
        ]

    def crear(self, nombre: object) -> CategoriaVista:
        limpio = requerido(nombre, 80, campo="El nombre")
        self._nombre_unico(limpio)
        categoria = Categoria(nombre=limpio)
        self.session.add(categoria)
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return _categoria_a_vista(categoria)

    def renombrar(self, categoria_id: int, nombre: object) -> CategoriaVista:
        categoria = self._entidad(categoria_id)
        limpio = requerido(nombre, 80, campo="El nombre")
        self._nombre_unico(limpio, excluir_id=categoria.id)
        categoria.nombre = limpio
        self.session.commit()
        return _categoria_a_vista(categoria)

    def eliminar(self, categoria_id: int) -> None:
        categoria = self._entidad(categoria_id)
        productos = self.session.scalar(
            select(func.count(Producto.id)).where(Producto.categoria_id == categoria.id)
        )
        if productos:
            raise DomainError("La categoría tiene productos asignados.")
        self.session.delete(categoria)
        self.session.commit()

    def _entidad(self, categoria_id: int) -> Categoria:
        if type(categoria_id) is not int or categoria_id <= 0:
            raise DomainError("La categoría no es válida.")
        categoria = self.session.get(Categoria, categoria_id)
        if categoria is None:
            raise DomainError("La categoría no existe.")
        return categoria

    def _nombre_unico(self, nombre: str, *, excluir_id: int | None = None) -> None:
        consulta = select(Categoria).where(
            func.lower(Categoria.nombre) == nombre.lower()
        )
        if excluir_id is not None:
            consulta = consulta.where(Categoria.id != excluir_id)
        if self.session.scalar(consulta) is not None:
            raise DomainError("Ya existe una categoría con ese nombre.")
