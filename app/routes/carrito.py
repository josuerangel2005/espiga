from decimal import Decimal

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required

from app import db
from app.forms.pedidos import PedidoForm, PedidoVisitanteForm
from app.models import Carrito, Cliente, DomainError, MetodoPedido, Pedido, Producto
from app.services.pedidos import ServicioPedidos
from app.services.whatsapp import ServicioWhatsApp

bp = Blueprint("carrito", __name__)


def _cart():
    return Carrito.from_dict(session.get("carrito", {}))


def _snapshot(cart):
    items = []
    total = Decimal("0.00")
    for item in cart.items:
        product = item.producto
        available = product is not None and product.esta_disponible() and product.stock >= item.cantidad
        subtotal = item.subtotal() if product is not None else Decimal("0.00")
        total += subtotal
        items.append(dict(producto_id=item.producto_id, cantidad=item.cantidad,
                          nombre=product.nombre if product is not None else "Producto eliminado",
                          precio=f"{product.precio:.2f}" if product is not None else None,
                          subtotal=f"{subtotal:.2f}", disponible=available))
    return dict(items=items, total=f"{total:.2f}", count=sum(item["cantidad"] for item in items))


@bp.get("/api/carrito")
def api_carrito():
    return _snapshot(_cart())


def _mutate(action):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return {"error": "Envía los datos del producto en formato JSON."}, 400
    identifier = data.get("producto_id")
    if type(identifier) is not int or not 0 < identifier <= 2**31 - 1:
        return {"error": "El identificador del producto no es válido."}, 400
    cart = _cart()
    try:
        if action == "quitar":
            cart.quitar(identifier)
        else:
            product = db.session.get(Producto, identifier)
            if product is None or not product.esta_disponible():
                raise DomainError("El producto no está disponible.")
            if action == "agregar":
                cart.agregar(product, data.get("cantidad", 1))
            else:
                cart.actualizar_cantidad(product, data.get("cantidad"))
            if cart.to_dict()[str(identifier)] > product.stock:
                raise DomainError("No hay existencias suficientes.")
            if len(cart.items) > 50:
                raise DomainError("El carrito admite hasta 50 productos distintos.")
    except DomainError as error:
        return {"error": str(error)}, 400
    session["carrito"] = cart.to_dict()
    return _snapshot(cart)


@bp.post("/api/carrito/agregar")
def agregar():
    return _mutate("agregar")


@bp.post("/api/carrito/actualizar")
def actualizar():
    return _mutate("actualizar")


@bp.post("/api/carrito/quitar")
def quitar():
    return _mutate("quitar")


def _render_cart(*, pedido_form=None, metodo=None, status=200):
    cliente = current_user if isinstance(current_user, Cliente) else None
    default = {"direccion_entrega": cliente.direccion} if cliente else {}
    web = (pedido_form if metodo is MetodoPedido.WEB else PedidoForm(formdata=None, data=default)) if cliente else None
    whatsapp_class = PedidoForm if cliente else PedidoVisitanteForm
    whatsapp = pedido_form if metodo is MetodoPedido.WHATSAPP else whatsapp_class(formdata=None, data=default)
    return render_template("carrito/index.html", carrito=_snapshot(_cart()),
                           web_form=web, whatsapp_form=whatsapp), status


@bp.get("/carrito")
def index():
    return _render_cart()


def _checkout(metodo):
    cliente = current_user._get_current_object() if isinstance(current_user, Cliente) else None
    if current_user.is_authenticated and cliente is None:
        abort(403)
    form = PedidoForm() if cliente else PedidoVisitanteForm()
    if not form.validate_on_submit():
        return _render_cart(pedido_form=form, metodo=metodo, status=400)
    try:
        pedido = ServicioPedidos.crear_desde_carrito(
            _cart(), metodo, form.tipo_entrega.data, form.data, usuario=cliente,
        )
    except DomainError as error:
        flash(str(error), "error")
        return _render_cart(pedido_form=form, metodo=metodo, status=400)

    session.pop("carrito", None)
    if cliente is None:
        session["pedidos_visitante"] = [*session.get("pedidos_visitante", []), pedido.id]
    confirmation = url_for("carrito.confirmado", id=pedido.id)
    if metodo is MetodoPedido.WHATSAPP:
        try:
            return redirect(ServicioWhatsApp(current_app.config["WHATSAPP_NUMERO"]).generar_enlace(pedido))
        except DomainError as error:
            # The order is already committed; prevent a misleading retry.
            flash(str(error), "error")
    return redirect(confirmation)


@bp.post("/pedido/web")
@login_required
def pedido_web():
    return _checkout(MetodoPedido.WEB)


@bp.post("/pedido/whatsapp")
def pedido_whatsapp():
    return _checkout(MetodoPedido.WHATSAPP)


@bp.get("/pedido/<int:id>/confirmado")
def confirmado(id):
    pedido = db.session.get(Pedido, id) if id <= 2**31 - 1 else None
    if pedido is None:
        abort(404)
    if pedido.usuario_id is None:
        if id not in session.get("pedidos_visitante", []):
            abort(404)
    elif not current_user.is_authenticated or pedido.usuario_id != current_user.id:
        abort(404)
    return render_template("pedidos/confirmado.html", pedido=pedido)


@bp.get("/mis-pedidos")
@login_required
def mis_pedidos():
    if not isinstance(current_user, Cliente):
        abort(403)
    pedidos = db.session.scalars(db.select(Pedido).where(
        Pedido.usuario_id == current_user.id,
    ).order_by(Pedido.fecha.desc(), Pedido.id.desc())).all()
    return render_template("pedidos/historial.html", pedidos=pedidos)
