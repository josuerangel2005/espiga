import re
from urllib.parse import quote

from app.models import DomainError


class ServicioWhatsApp:
    def __init__(self, numero):
        self.numero = re.sub(r"[ ()-]", "", numero).removeprefix("+")

    def generar_mensaje(self, pedido):
        lines = [f"Pedido #{pedido.id}"]
        lines.extend(f"{detail.cantidad} × {detail.producto.nombre}" for detail in pedido.detalles)
        lines.append(f"Total: {pedido.total:.2f}")
        lines.append(f"Entrega: {pedido.tipo_entrega}")
        if pedido.direccion_entrega:
            lines.append(f"Dirección: {pedido.direccion_entrega}")
        return "\n".join(lines)

    def generar_enlace(self, pedido):
        if not re.fullmatch(r"[1-9][0-9]{6,14}", self.numero):
            raise DomainError("El número de WhatsApp de la panadería no está configurado.")
        return f"https://wa.me/{self.numero}?text={quote(self.generar_mensaje(pedido), safe='')}"
