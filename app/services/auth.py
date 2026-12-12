from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain import DomainError, Usuario

from .dto import UsuarioVista, usuario_a_vista
from .validacion import (
    confirmar_password,
    normalizar_correo,
    password_valida,
    requerido,
    telefono_valido,
)


# [POO] Clase de servicio con la sesión inyectada (composición): agrupa los casos
# de uso de autenticación y delega la validación en funciones puras.
class ServicioAutenticacion:
    def __init__(self, session: Session) -> None:
        self.session = session

    def autenticar(self, correo: object, password: object) -> UsuarioVista:
        try:
            correo_normalizado = normalizar_correo(correo)
        except DomainError as error:
            raise DomainError("Correo o contraseña incorrectos.") from error
        usuario = self.session.scalar(
            select(Usuario).where(Usuario.correo == correo_normalizado)
        )
        if (
            usuario is None
            or not usuario.es_admin()
            or not usuario.verificar_password(password if isinstance(password, str) else "")
        ):
            raise DomainError("Correo o contraseña incorrectos.")
        return usuario_a_vista(usuario)

    def obtener(self, usuario_id: int) -> UsuarioVista:
        if type(usuario_id) is not int or usuario_id <= 0:
            raise DomainError("La cuenta no es válida.")
        usuario = self.session.get(Usuario, usuario_id)
        if usuario is None:
            raise DomainError("La cuenta ya no existe.")
        return usuario_a_vista(usuario)

    def actualizar_perfil(
        self, usuario_id: int, nombre: object, telefono: object
    ) -> UsuarioVista:
        usuario = self._entidad(usuario_id)
        usuario.nombre = requerido(nombre, 120, campo="El nombre")
        usuario.telefono = telefono_valido(telefono)
        self.session.commit()
        return usuario_a_vista(usuario)

    def cambiar_password(
        self,
        usuario_id: int,
        actual: object,
        nueva: object,
        confirmacion: object,
    ) -> None:
        usuario = self._entidad(usuario_id)
        if not usuario.verificar_password(actual if isinstance(actual, str) else ""):
            raise DomainError("La contraseña actual no es correcta.")
        nueva_password = password_valida(nueva)
        confirmar_password(nueva_password, confirmacion if isinstance(confirmacion, str) else None)
        usuario.set_password(nueva_password)
        self.session.commit()

    def _entidad(self, usuario_id: int) -> Usuario:
        if type(usuario_id) is not int or usuario_id <= 0:
            raise DomainError("La cuenta no es válida.")
        usuario = self.session.get(Usuario, usuario_id)
        if usuario is None:
            raise DomainError("La cuenta ya no existe.")
        return usuario
