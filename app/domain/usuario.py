from datetime import datetime, timezone

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from werkzeug.security import check_password_hash, generate_password_hash

from app.infrastructure.database import Base

from .errors import DomainError


def utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


# [POO] Entidad que encapsula el estado de la contraseña en un atributo privado
# (_password_hash) y expone métodos para fijarla, verificarla y cambiarla, en
# lugar de manipular el hash desde fuera.
class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120), nullable=False)
    correo: Mapped[str] = mapped_column(String(254), unique=True, nullable=False)
    telefono: Mapped[str | None] = mapped_column(String(30))
    _password_hash: Mapped[str] = mapped_column("password_hash", String(255), nullable=False)
    rol: Mapped[str] = mapped_column(String(20), nullable=False, default="administrador")
    fecha_registro: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow_naive
    )

    ventas = relationship("Venta", back_populates="usuario")
    movimientos = relationship("MovimientoInventario", back_populates="usuario")

    def set_password(self, password: str) -> None:
        if not password:
            raise DomainError("La contraseña no puede estar vacía.")
        self._password_hash = generate_password_hash(password)

    def verificar_password(self, password: str) -> bool:
        return bool(self._password_hash and check_password_hash(self._password_hash, password))

    def cambiar_password(self, current_password: str, new_password: str) -> bool:
        if not self.verificar_password(current_password):
            return False
        self.set_password(new_password)
        return True

    def es_admin(self) -> bool:
        return True
