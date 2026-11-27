import re

from wtforms import PasswordField, StringField
from wtforms.validators import DataRequired, Email, EqualTo, Length, Optional, ValidationError
from app.forms import CustomerForm


def trim(value):
    return value.strip() if value else value


def telefono_valido(form, field):
    number = field.data
    if not re.fullmatch(r"\+?[0-9 ()-]+", number) or not 7 <= sum(c.isdigit() for c in number) <= 15:
        raise ValidationError("Ingresa un teléfono válido.")


def campo_nombre(label="Nombre"):
    return StringField(label, filters=[trim], validators=[DataRequired(), Length(max=120)])


def campo_telefono(label="Teléfono"):
    return StringField(label, filters=[trim], validators=[DataRequired(), Length(max=30), telefono_valido])


class LoginForm(CustomerForm):
    correo = StringField("Correo electrónico", filters=[trim], validators=[DataRequired(), Length(max=254), Email()])
    password = PasswordField("Contraseña", validators=[DataRequired(), Length(max=128)])


class RegistroForm(LoginForm):
    nombre = campo_nombre()
    telefono = campo_telefono()
    confirmacion = PasswordField("Confirmar contraseña", validators=[
        DataRequired(), EqualTo("password", message="Las contraseñas no coinciden."),
    ])


class PerfilForm(CustomerForm):
    nombre = campo_nombre()
    telefono = campo_telefono()
    direccion = StringField("Dirección", filters=[trim], validators=[Optional(), Length(max=250)])


class PasswordForm(CustomerForm):
    password_actual = PasswordField("Contraseña actual", validators=[DataRequired(), Length(max=128)])
    password = PasswordField("Nueva contraseña", validators=[DataRequired(), Length(max=128)])
    confirmacion = PasswordField("Confirmar contraseña", validators=[
        DataRequired(), EqualTo("password", message="Las contraseñas no coinciden."),
    ])
