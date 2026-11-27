from wtforms import SelectField, StringField
from wtforms.validators import DataRequired, Length

from app.forms import CustomerForm
from app.forms.auth import campo_nombre, campo_telefono, trim
from app.models import TipoEntrega


class PedidoForm(CustomerForm):
    tipo_entrega = SelectField("Tipo de entrega", choices=[
        (TipoEntrega.RECOGIDA.value, "Recogida en tienda"),
        (TipoEntrega.DOMICILIO.value, "Entrega a domicilio"),
    ], validators=[DataRequired()])
    direccion_entrega = StringField("Dirección de entrega", filters=[trim], validators=[Length(max=250)])


class PedidoVisitanteForm(PedidoForm):
    nombre_contacto = campo_nombre("Nombre de contacto")
    telefono_contacto = campo_telefono("Teléfono de contacto")
