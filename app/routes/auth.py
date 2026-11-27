from urllib.parse import unquote, urlsplit

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError

from app import db
from app.forms.auth import LoginForm, PasswordForm, PerfilForm, RegistroForm
from app.models import Cliente, Usuario

bp = Blueprint("auth", __name__)


def _user_by_email(correo):
    return db.session.scalar(db.select(Usuario).where(db.func.lower(Usuario.correo) == correo.lower()))


def _safe_next(target):
    decoded = unquote(target)
    if not decoded.startswith("/") or decoded.startswith("//"):
        return None
    if "\\" in decoded or any(ord(char) < 32 or ord(char) == 127 for char in decoded):
        return None
    if urlsplit(decoded).path == url_for("carrito.pedido_web"):
        return url_for("carrito.index")
    return target


@bp.route("/registro", methods=["GET", "POST"])
def registro():
    form = RegistroForm()
    if form.validate_on_submit():
        if not _user_by_email(form.correo.data):
            cliente = Cliente(nombre=form.nombre.data, correo=form.correo.data.lower(),
                              telefono=form.telefono.data)
            cliente.set_password(form.password.data)
            db.session.add(cliente)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                if not _user_by_email(form.correo.data):
                    raise
            else:
                flash("Cuenta creada. Inicia sesión para continuar.")
                return redirect(url_for("auth.login"))
        form.correo.errors.append("Ya existe una cuenta con este correo.")
    return render_template("auth/registro.html", form=form), 400 if request.method == "POST" else 200


@bp.route("/login", methods=["GET", "POST"])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = _user_by_email(form.correo.data)
        if user and user.verificar_password(form.password.data):
            login_user(user)
            return redirect(_safe_next(request.args.get("next", "")) or url_for("catalogo.index"))
        form.password.errors.append("El correo o la contraseña no son correctos.")
    return render_template("auth/login.html", form=form), 400 if request.method == "POST" else 200


@bp.post("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("catalogo.index"))


@bp.route("/perfil", methods=["GET", "POST"])
@login_required
def perfil():
    if not isinstance(current_user, Cliente):
        abort(403)
    changing_password = "password_actual" in request.form
    form = PerfilForm(formdata=request.form if request.method == "POST" and not changing_password else None, obj=current_user)
    password_form = PasswordForm(formdata=request.form if changing_password else None)
    if request.method == "POST":
        if changing_password and password_form.validate():
            if current_user.cambiar_password(password_form.password_actual.data, password_form.password.data):
                db.session.commit()
                flash("Contraseña actualizada.")
                return redirect(url_for("auth.perfil"))
            password_form.password_actual.errors.append("La contraseña actual no es correcta.")
        elif not changing_password and form.validate():
            current_user.nombre = form.nombre.data
            current_user.telefono = form.telefono.data
            current_user.direccion = form.direccion.data
            db.session.commit()
            flash("Perfil actualizado.")
            return redirect(url_for("auth.perfil"))
    return render_template("auth/perfil.html", form=form, password_form=password_form), 400 if request.method == "POST" else 200
