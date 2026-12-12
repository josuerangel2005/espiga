"""Pure validation helpers shared by services and forms."""

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from app.domain import DomainError

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"\+?[0-9 ()-]+")
MIN_PASSWORD_LENGTH = 8


# [Funcional] Todo el módulo son funciones puras de validación y formato: reciben
# un valor y devuelven uno nuevo (o lanzan DomainError), sin tocar base de datos
# ni interfaz, por lo que son reutilizables y fáciles de probar.
def limpiar(valor: object, maximo: int, *, campo: str = "El campo") -> str:
    """Trim a text value and enforce a maximum length."""
    texto = valor if isinstance(valor, str) else ""
    texto = texto.strip()
    if len(texto) > maximo:
        raise DomainError(f"{campo} supera los {maximo} caracteres.")
    return texto


def requerido(valor: object, maximo: int, *, campo: str = "El campo") -> str:
    texto = limpiar(valor, maximo, campo=campo)
    if not texto:
        raise DomainError(f"{campo} es obligatorio.")
    return texto


def normalizar_correo(valor: object) -> str:
    correo = limpiar(valor, 254, campo="El correo").lower()
    if not EMAIL_RE.fullmatch(correo):
        raise DomainError("Indica un correo electrónico válido.")
    return correo


def telefono_valido(valor: object, *, campo: str = "El teléfono") -> str:
    telefono = limpiar(valor, 30, campo=campo)
    digits = re.sub(r"[^0-9]", "", telefono)
    if not telefono or not PHONE_RE.fullmatch(telefono) or not 7 <= len(digits) <= 15:
        raise DomainError(f"{campo} no es válido.")
    return telefono


def password_valida(valor: object) -> str:
    password = valor if isinstance(valor, str) else ""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise DomainError(
            f"La contraseña debe tener al menos {MIN_PASSWORD_LENGTH} caracteres."
        )
    return password


def confirmar_password(password: str, confirmacion: str | None) -> None:
    if confirmacion is not None and password != confirmacion:
        raise DomainError("Las contraseñas no coinciden.")


def decimal_no_negativo(valor: object, *, campo: str = "El precio") -> Decimal:
    try:
        numero = Decimal(str(valor).strip())
    except (InvalidOperation, ValueError, AttributeError) as error:
        raise DomainError(f"{campo} no es válido.") from error
    if not numero.is_finite() or numero < 0:
        raise DomainError(f"{campo} debe ser un número no negativo.")
    return numero.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def entero_no_negativo(valor: object, *, campo: str = "La cantidad") -> int:
    if isinstance(valor, bool):
        raise DomainError(f"{campo} debe ser un entero no negativo.")
    try:
        numero = int(str(valor).strip())
    except (TypeError, ValueError) as error:
        raise DomainError(f"{campo} debe ser un entero no negativo.") from error
    if numero < 0:
        raise DomainError(f"{campo} debe ser un entero no negativo.")
    return numero


def entero_positivo(valor: object, *, campo: str = "La cantidad") -> int:
    numero = entero_no_negativo(valor, campo=campo)
    if numero <= 0:
        raise DomainError(f"{campo} debe ser mayor que cero.")
    return numero


def formatear_moneda(valor: Decimal | int | float) -> str:
    """Format a COP amount with thousands separators, e.g. ``$ 12.000``."""
    numero = Decimal(str(valor))
    if numero == numero.to_integral_value():
        return "$ " + f"{numero:,.0f}".replace(",", ".")
    texto = f"{numero:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return "$ " + texto
