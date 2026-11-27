from flask import Blueprint, abort, current_app, render_template, request, session

from app import db
from app.models import Carrito, Categoria, Producto

bp = Blueprint("catalogo", __name__)


@bp.app_context_processor
def navigation():
    categories = db.session.scalars(db.select(Categoria).order_by(Categoria.nombre)).all()
    cart = Carrito.from_dict(session.get("carrito", {}))
    return dict(nav_categorias=categories, cart_count=sum(item.cantidad for item in cart.items),
                admin_dashboard="admin.dashboard" in current_app.view_functions)


def _active_products():
    return db.select(Producto).where(Producto.activo.is_(True)).order_by(Producto.nombre, Producto.id)


@bp.get("/")
def index():
    categoria = request.args.get("categoria", type=int)
    if categoria is not None and not 0 < categoria <= 2**31 - 1:
        categoria = None
    q = request.args.get("q", "").strip()[:120]
    query = _active_products()
    if categoria is not None:
        query = query.where(Producto.categoria_id == categoria)
    if q:
        query = query.where(Producto.nombre.icontains(q, autoescape=True))
    return render_template("catalogo/index.html", productos=db.session.scalars(query).all(),
                           categoria=categoria, q=q)


@bp.get("/producto/<int:id>")
def detalle(id):
    producto = db.session.get(Producto, id) if id <= 2**31 - 1 else None
    if producto is None or not producto.activo:
        abort(404)
    relacionados = db.session.scalars(_active_products().where(
        Producto.categoria_id == producto.categoria_id, Producto.id != producto.id,
    ).limit(4)).all()
    return render_template("catalogo/detalle.html", producto=producto, relacionados=relacionados)
