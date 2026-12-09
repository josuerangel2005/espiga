"""In-memory application session shared by every Tkinter screen."""

from dataclasses import dataclass, field

from app.domain import Carrito
from app.services.dto import UsuarioVista


@dataclass
class Sesion:
    carrito: Carrito = field(default_factory=Carrito)
    usuario: UsuarioVista | None = None

    @property
    def autenticado(self) -> bool:
        return self.usuario is not None

    @property
    def es_admin(self) -> bool:
        return self.usuario is not None and self.usuario.es_admin

    @property
    def usuario_id(self) -> int | None:
        return self.usuario.id if self.usuario is not None else None

    def iniciar(self, usuario: UsuarioVista) -> None:
        self.usuario = usuario

    def actualizar(self, usuario: UsuarioVista) -> None:
        self.usuario = usuario

    def cerrar(self) -> None:
        self.usuario = None
        self.carrito.vaciar()
