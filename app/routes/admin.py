"""Administration panel routes (RF-14..RF-19).

All the business rules live in the models and services built in T1. These
controllers only translate HTTP requests into calls on ``GeneradorReportes``,
``Pedido.cambiar_estado`` and the SQLAlchemy models, then render provisional
templates documented in ``docs/ui-contract-admin.md``.
"""

import csv
import io
import os
import secrets
from datetime import datetime, timedelta, timezone

from flask import (
    Blueprint, Response, abort, current_app, flash, jsonify, redirect,
    render_template, request, url_for,
)
from sqlalchemy import func
from werkzeug.utils import secure_filename

from app import db
from app.forms.admin import CategoriaForm, ProductoForm
from app.models import (
    Categoria, Cliente, DetallePedido, DomainError, EstadoPedido, MetodoPedido,
    Pedido, Producto,
)
from app.security import admin_required
from app.services.reportes import GeneradorReportes

bp = Blueprint("admin", __name__, url_prefix="/admin")

PERIODOS = ("dia", "semana", "mes")
PERIODO_POR_DEFECTO = "dia"
LOW_STOCK_THRESHOLD = 5
MAX_IMAGE_BYTES = 2 * 1024 * 1024
IMAGE_SIGNATURES = {
    ".png": lambda data: data.startswith(b"\x89PNG\r\n\x1a\n"),
    ".jpg": lambda data: data.startswith(b"\xff\xd8\xff"),
    ".jpeg": lambda data: data.startswith(b"\xff\xd8\xff"),
    ".webp": lambda data: len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP",
}


# --------------------------------------------------------------------------- helpers
def _periodo():
    periodo = request.args.get("periodo", PERIODO_POR_DEFECTO)
    return periodo if periodo in PERIODOS else PERIODO_POR_DEFECTO


def _period_start(periodo):
    """Start of the current UTC day/week/month, mirroring ``GeneradorReportes``."""
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)
    return {
        "dia": today,
        "semana": today - timedelta(days=today.weekday()),
        "mes": today.replace(day=1),
    }[periodo]


def _resumen(periodo):
    reportes = GeneradorReportes()
    return {
        "periodo": periodo,
        "ventas_periodo": reportes.ventas_por_periodo(periodo),
        "ventas_dia": reportes.ventas_por_periodo("dia"),
        "ventas_semana": reportes.ventas_por_periodo("semana"),
        "ventas_mes": reportes.ventas_por_periodo("mes"),
        "total_vendido": reportes.total_ventas(),
        "numero_pedidos": reportes.numero_pedidos() or 0,
        "comparacion": reportes.comparacion_metodos(),
        "top_productos": reportes.productos_mas_vendidos(5),
    }


def _enum_filter(enum_type, value):
    if not value:
        return None
    try:
        return enum_type(value)
    except ValueError:
        return None


def _get_producto(producto_id):
    producto = db.session.get(Producto, producto_id)
    if producto is None:
        abort(404)
    return producto


def _categorias():
    return db.session.scalars(db.select(Categoria).order_by(Categoria.nombre)).all()


def _fill_categoria_choices(form):
    form.categoria_id.choices = [(categoria.id, categoria.nombre) for categoria in _categorias()]


def _es_imagen(extension, data):
    check = IMAGE_SIGNATURES.get(extension)
    return bool(check and check(data))


def _guardar_imagen(archivo):
    """Validate and persist an uploaded product image, returning its static path."""
    if archivo is None or not getattr(archivo, "filename", ""):
        return None
    nombre_seguro = secure_filename(archivo.filename)
    extension = f".{nombre_seguro.rsplit('.', 1)[-1].lower()}" if "." in nombre_seguro else ""
    if extension not in IMAGE_SIGNATURES:
        raise DomainError("Formato de imagen no permitido (png, jpg, jpeg, webp).")
    data = archivo.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise DomainError("La imagen supera el límite de 2 MB.")
    if not _es_imagen(extension, data):
        raise DomainError("El archivo no es una imagen válida.")
    nombre = f"{secrets.token_hex(16)}{extension}"
    carpeta = current_app.config.get("UPLOAD_FOLDER") or os.path.join(
        current_app.static_folder, "img", "productos", "uploads")
    os.makedirs(carpeta, exist_ok=True)
    with open(os.path.join(carpeta, nombre), "wb") as salida:
        salida.write(data)
    return f"img/productos/uploads/{nombre}"


def _wants_json():
    return bool(request.is_json) or request.headers.get("X-Requested-With") == "XMLHttpRequest"


def _csv_cell(value):
    """Neutralize spreadsheet formula injection without altering real values."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@"):
        return "'" + value
    return value


# --------------------------------------------------------------------------- dashboard
@bp.get("")
@admin_required
def dashboard():
    periodo = _periodo()
    return render_template(
        "admin/dashboard.html", periodos=PERIODOS, periodo=periodo, resumen=_resumen(periodo),
    )


@bp.get("/api/graficas")
@admin_required
def datos_graficas():
    periodo = _periodo()
    resumen = _resumen(periodo)
    top = resumen["top_productos"]
    return jsonify({
        "periodo": periodo,
        "metodos": {
            "labels": ["Web", "WhatsApp"],
            "values": [resumen["comparacion"]["WEB"], resumen["comparacion"]["WHATSAPP"]],
        },
        "productos": {
            "labels": [nombre for nombre, _ in top],
            "values": [int(unidades) for _, unidades in top],
        },
        "ventas": {
            "dia": float(resumen["ventas_dia"]),
            "semana": float(resumen["ventas_semana"]),
            "mes": float(resumen["ventas_mes"]),
        },
        "total": float(resumen["total_vendido"]),
        "numero_pedidos": resumen["numero_pedidos"],
    })


# --------------------------------------------------------------------------- orders
@bp.get("/pedidos")
@admin_required
def pedidos():
    metodo = request.args.get("metodo", "")
    estado = request.args.get("estado", "")
    query = db.select(Pedido).order_by(Pedido.fecha.desc(), Pedido.id.desc())
    metodo_filtro = _enum_filter(MetodoPedido, metodo)
    estado_filtro = _enum_filter(EstadoPedido, estado)
    if metodo_filtro is not None:
        query = query.where(Pedido.metodo == metodo_filtro)
    if estado_filtro is not None:
        query = query.where(Pedido.estado == estado_filtro)
    return render_template(
        "admin/pedidos.html",
        pedidos=db.session.scalars(query).all(),
        metodo_filtro=metodo if metodo_filtro is not None else "",
        estado_filtro=estado if estado_filtro is not None else "",
        metodos=list(MetodoPedido),
        estados=list(EstadoPedido),
    )


@bp.get("/pedidos/<int:pedido_id>")
@admin_required
def pedido_detalle(pedido_id):
    pedido = db.session.get(Pedido, pedido_id)
    if pedido is None:
        abort(404)
    return render_template("admin/pedido_detalle.html", pedido=pedido, estados=list(EstadoPedido))


@bp.post("/pedidos/<int:pedido_id>/estado")
@admin_required
def pedido_estado(pedido_id):
    pedido = db.session.get(Pedido, pedido_id)
    if pedido is None:
        abort(404)
    datos = request.get_json(silent=True) or {}
    estado = request.form.get("estado") or datos.get("estado")
    try:
        pedido.cambiar_estado(estado)
        db.session.commit()
    except DomainError as error:
        db.session.rollback()
        if _wants_json():
            return jsonify({"ok": False, "error": str(error)}), 400
        flash(str(error), "error")
        return redirect(url_for("admin.pedidos"))
    if _wants_json():
        return jsonify({"ok": True, "estado": pedido.estado.value})
    flash("Estado del pedido actualizado.", "success")
    return redirect(url_for("admin.pedido_detalle", pedido_id=pedido.id))


# --------------------------------------------------------------------------- products
@bp.get("/productos")
@admin_required
def productos():
    items = db.session.scalars(
        db.select(Producto).order_by(Producto.categoria_id, Producto.nombre)
    ).all()
    return render_template("admin/productos.html", productos=items, low_stock=LOW_STOCK_THRESHOLD)


@bp.route("/productos/nuevo", methods=["GET", "POST"])
@admin_required
def producto_nuevo():
    form = ProductoForm()
    _fill_categoria_choices(form)
    if form.validate_on_submit():
        try:
            imagen = _guardar_imagen(form.imagen.data)
        except DomainError as error:
            flash(str(error), "error")
            return render_template("admin/producto_form.html", form=form, producto=None, categorias=_categorias())
        producto = Producto(
            nombre=form.nombre.data,
            descripcion=form.descripcion.data or None,
            ingredientes=form.ingredientes.data or None,
            precio=form.precio.data,
            stock=form.stock.data,
            categoria_id=form.categoria_id.data,
            imagen=imagen or "img/productos/placeholder.svg",
        )
        db.session.add(producto)
        db.session.commit()
        flash("Producto creado.", "success")
        return redirect(url_for("admin.productos"))
    return render_template("admin/producto_form.html", form=form, producto=None, categorias=_categorias())


@bp.route("/productos/<int:producto_id>/editar", methods=["GET", "POST"])
@admin_required
def producto_editar(producto_id):
    producto = _get_producto(producto_id)
    form = ProductoForm(obj=producto)
    _fill_categoria_choices(form)
    if form.validate_on_submit():
        try:
            imagen = _guardar_imagen(form.imagen.data)
        except DomainError as error:
            flash(str(error), "error")
            return render_template("admin/producto_form.html", form=form, producto=producto,
                                   categorias=_categorias())
        producto.nombre = form.nombre.data
        producto.descripcion = form.descripcion.data or None
        producto.ingredientes = form.ingredientes.data or None
        producto.precio = form.precio.data
        producto.actualizar_stock(form.stock.data)
        producto.categoria_id = form.categoria_id.data
        if imagen:
            producto.imagen = imagen
        db.session.commit()
        flash("Producto actualizado.", "success")
        return redirect(url_for("admin.productos"))
    return render_template("admin/producto_form.html", form=form, producto=producto,
                           categorias=_categorias())


@bp.post("/productos/<int:producto_id>/toggle")
@admin_required
def producto_toggle(producto_id):
    producto = _get_producto(producto_id)
    producto.activo = not producto.activo
    db.session.commit()
    flash("Producto activado." if producto.activo else "Producto desactivado.", "success")
    return redirect(url_for("admin.productos"))


@bp.post("/productos/<int:producto_id>/eliminar")
@admin_required
def producto_eliminar(producto_id):
    producto = _get_producto(producto_id)
    en_pedidos = db.session.scalar(
        db.select(func.count(DetallePedido.id)).where(DetallePedido.producto_id == producto.id)
    ) or 0
    if en_pedidos:
        producto.activo = False
        db.session.commit()
        flash("El producto tiene pedidos registrados; se desactivó para conservar el historial.", "error")
    else:
        db.session.delete(producto)
        db.session.commit()
        flash("Producto eliminado.", "success")
    return redirect(url_for("admin.productos"))


# --------------------------------------------------------------------------- categories
@bp.route("/categorias", methods=["GET", "POST"])
@admin_required
def categorias():
    form = CategoriaForm()
    if form.validate_on_submit():
        nombre = form.nombre.data
        duplicate = db.session.scalar(
            db.select(Categoria).where(func.lower(Categoria.nombre) == nombre.lower())
        )
        if duplicate is not None:
            flash("Ya existe una categoría con ese nombre.", "error")
        else:
            db.session.add(Categoria(nombre=nombre))
            db.session.commit()
            flash("Categoría creada.", "success")
            return redirect(url_for("admin.categorias"))
    items = _categorias()
    return render_template("admin/categorias.html", categorias=items, form=form)


@bp.route("/categorias/<int:categoria_id>/editar", methods=["GET", "POST"])
@admin_required
def categoria_editar(categoria_id):
    categoria = db.session.get(Categoria, categoria_id)
    if categoria is None:
        abort(404)
    form = CategoriaForm(obj=categoria)
    if form.validate_on_submit():
        nombre = form.nombre.data
        duplicate = db.session.scalar(
            db.select(Categoria).where(
                func.lower(Categoria.nombre) == nombre.lower(), Categoria.id != categoria.id,
            )
        )
        if duplicate is not None:
            flash("Ya existe una categoría con ese nombre.", "error")
        else:
            categoria.nombre = nombre
            db.session.commit()
            flash("Categoría actualizada.", "success")
            return redirect(url_for("admin.categorias"))
    return render_template("admin/categoria_form.html", form=form, categoria=categoria)


@bp.post("/categorias/<int:categoria_id>/eliminar")
@admin_required
def categoria_eliminar(categoria_id):
    categoria = db.session.get(Categoria, categoria_id)
    if categoria is None:
        abort(404)
    if categoria.productos:
        flash("No se puede eliminar una categoría que todavía tiene productos.", "error")
    else:
        db.session.delete(categoria)
        db.session.commit()
        flash("Categoría eliminada.", "success")
    return redirect(url_for("admin.categorias"))


# --------------------------------------------------------------------------- clients
@bp.get("/clientes")
@admin_required
def clientes():
    pedidos_por_cliente = func.count(Pedido.id)
    rows = db.session.execute(
        db.select(Cliente, pedidos_por_cliente.label("pedidos"))
        .outerjoin(Pedido, Pedido.usuario_id == Cliente.id)
        .group_by(Cliente.id)
        .order_by(Cliente.nombre)
    ).all()
    return render_template("admin/clientes.html", clientes=rows)


# --------------------------------------------------------------------------- CSV report
@bp.get("/reportes.csv")
@admin_required
def exportar_csv():
    periodo = _periodo()
    start = _period_start(periodo)
    pedidos = db.session.scalars(
        db.select(Pedido).where(Pedido.fecha >= start).order_by(Pedido.fecha, Pedido.id)
    ).all()
    top = GeneradorReportes().productos_mas_vendidos(10)

    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow([_csv_cell(cell) for cell in (
        "Pedido", "Fecha", "Estado", "Método", "Entrega", "Cliente", "Contacto", "Teléfono", "Total",
    )])
    for pedido in pedidos:
        writer.writerow([_csv_cell(cell) for cell in (
            pedido.id,
            pedido.fecha.strftime("%Y-%m-%d %H:%M") if pedido.fecha else "",
            pedido.estado.value,
            pedido.metodo.value,
            pedido.tipo_entrega.value,
            pedido.usuario.nombre if pedido.usuario else "Visitante",
            pedido.nombre_contacto,
            pedido.telefono_contacto,
            f"{pedido.total:.2f}",
        )])
    writer.writerow([])
    writer.writerow(["Producto más vendido", "Unidades"])
    for nombre, unidades in top:
        writer.writerow([_csv_cell(nombre), unidades])

    return Response(
        buffer.getvalue(),
        content_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="reporte-{periodo}.csv"'},
    )
