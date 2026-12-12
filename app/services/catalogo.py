from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.domain import Categoria, DomainError, Producto

from .dto import CategoriaVista, ProductoVista, producto_a_vista

# [Funcional] Diccionario de configuración (orden -> expresión SQL): un mapeo de
# datos sin lógica condicional encadenada.
ORDENES = {
    "nombre": Producto.nombre.asc(),
    "precio_asc": Producto.precio.asc(),
    "precio_desc": Producto.precio.desc(),
}


def _categoria_a_vista(categoria: Categoria, productos: int = 0) -> CategoriaVista:
    return CategoriaVista(id=categoria.id, nombre=categoria.nombre, productos=productos)


# [POO] Servicio con la sesión inyectada que construye las consultas de catálogo
# y devuelve DTOs; las comprensiones de listas aportan un estilo funcional.
class ServicioCatalogo:
    def __init__(self, session: Session) -> None:
        self.session = session

    def categorias(self) -> list[CategoriaVista]:
        consulta = (
            select(Categoria, func.count(Producto.id))
            .outerjoin(
                Producto,
                (Producto.categoria_id == Categoria.id) & Producto.activo.is_(True),
            )
            .group_by(Categoria.id)
            .order_by(Categoria.nombre)
        )
        return [
            _categoria_a_vista(categoria, productos)
            for categoria, productos in self.session.execute(consulta)
        ]

    def buscar(
        self,
        q: object = None,
        categoria_id: object = None,
        orden: str | None = None,
        incluir_inactivos: bool = False,
    ) -> list[ProductoVista]:
        consulta = select(Producto).options(joinedload(Producto.categoria))
        if not incluir_inactivos:
            consulta = consulta.where(Producto.activo.is_(True))
        texto = (q or "").strip()
        if len(texto) > 120:
            raise DomainError("La búsqueda supera los 120 caracteres.")
        if texto:
            patron = f"%{texto.lower()}%"
            consulta = consulta.where(
                func.lower(Producto.nombre).like(patron)
                | func.lower(func.coalesce(Producto.descripcion, "")).like(patron)
            )
        if categoria_id not in (None, "", 0):
            if type(categoria_id) is not int or categoria_id <= 0:
                raise DomainError("La categoría no es válida.")
            consulta = consulta.where(Producto.categoria_id == categoria_id)
        if orden not in (None, ""):
            if orden not in ORDENES:
                raise DomainError("El orden no es válido.")
            consulta = consulta.order_by(ORDENES[orden])
        else:
            consulta = consulta.order_by(Producto.nombre)
        return [producto_a_vista(producto) for producto in self.session.scalars(consulta)]

    def obtener(self, producto_id: int, *, incluir_inactivos: bool = False) -> ProductoVista:
        if type(producto_id) is not int or producto_id <= 0:
            raise DomainError("El producto no es válido.")
        producto = self.session.get(Producto, producto_id)
        if producto is None or (not incluir_inactivos and not producto.activo):
            raise DomainError("El producto no existe o no está disponible.")
        return producto_a_vista(producto)
