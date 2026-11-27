"""Request forms for the administration panel."""

from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField
from wtforms import (
    BooleanField, DecimalField, IntegerField, SelectField, StringField, TextAreaField,
)
from wtforms.validators import DataRequired, InputRequired, Length, NumberRange, Optional

from app.models import EstadoPedido

ALLOWED_IMAGE_EXTENSIONS = ("png", "jpg", "jpeg", "webp")
_REQUIRED = "Este campo es obligatorio."


def _trim(value):
    return value.strip() if isinstance(value, str) else value


class DefaultCheckedBooleanField(BooleanField):
    """Checkbox that stays checked when a form omits the field entirely.

    WTForms' ``BooleanField`` treats a missing value as unchecked. The product
    form renders a hidden ``activo=0`` fallback, so a real browser always sends
    the field; keeping the default here avoids deactivating a product when the
    field is absent from the request (for example, older API clients).
    """

    def process_formdata(self, valuelist):
        if not valuelist:
            self.data = True
        elif valuelist[0] in self.false_values:
            self.data = False
        else:
            self.data = True


class ProductoForm(FlaskForm):
    nombre = StringField("Nombre", filters=[_trim], validators=[
        DataRequired(message=_REQUIRED), Length(max=120, message="Máximo 120 caracteres."),
    ])
    descripcion = TextAreaField("Descripción", filters=[_trim], validators=[
        Optional(), Length(max=2000, message="Máximo 2000 caracteres."),
    ])
    ingredientes = TextAreaField("Ingredientes", filters=[_trim], validators=[
        Optional(), Length(max=2000, message="Máximo 2000 caracteres."),
    ])
    precio = DecimalField("Precio", places=2, validators=[
        InputRequired(message=_REQUIRED), NumberRange(min=0, message="El precio no puede ser negativo."),
    ])
    stock = IntegerField("Inventario", validators=[
        InputRequired(message=_REQUIRED), NumberRange(min=0, message="El inventario no puede ser negativo."),
    ])
    categoria_id = SelectField("Categoría", coerce=int, validators=[DataRequired(message=_REQUIRED)])
    activo = DefaultCheckedBooleanField("Activo", default=True, false_values=("0", "false", ""))
    imagen = FileField("Imagen", validators=[
        Optional(),
        FileAllowed(ALLOWED_IMAGE_EXTENSIONS, "Formato de imagen no permitido (png, jpg, jpeg, webp)."),
    ])


class CategoriaForm(FlaskForm):
    nombre = StringField("Nombre", filters=[_trim], validators=[
        DataRequired(message=_REQUIRED), Length(max=80, message="Máximo 80 caracteres."),
    ])


class PedidoEstadoForm(FlaskForm):
    estado = SelectField("Estado", choices=[(estado.value, estado.value) for estado in EstadoPedido],
                         validators=[DataRequired(message=_REQUIRED)])
