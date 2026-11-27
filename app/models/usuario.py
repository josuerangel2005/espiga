from abc import ABCMeta, abstractmethod
from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app import db


class AbstractModelMeta(type(db.Model), ABCMeta):
    """Combine SQLAlchemy's model mapping with Python's abstract-method checks."""


class Usuario(UserMixin, db.Model, metaclass=AbstractModelMeta):
    __tablename__ = "usuarios"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(120), nullable=False)
    correo = db.Column(db.String(254), unique=True, nullable=False)
    telefono = db.Column(db.String(30))
    _password_hash = db.Column("password_hash", db.String(255), nullable=False)
    rol = db.Column(db.String(20), nullable=False)
    fecha_registro = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))

    __mapper_args__ = {"polymorphic_on": rol, "polymorphic_abstract": True}

    def set_password(self, password):
        if not password:
            raise ValueError("Password cannot be empty.")
        self._password_hash = generate_password_hash(password)

    def verificar_password(self, password):
        return bool(self._password_hash and check_password_hash(self._password_hash, password))

    def cambiar_password(self, current_password, new_password):
        if not self.verificar_password(current_password):
            return False
        self.set_password(new_password)
        return True

    @abstractmethod
    def es_admin(self):
        """Return whether this user has the administrator role."""


class Cliente(Usuario):
    direccion = db.Column(db.String(250))
    __mapper_args__ = {"polymorphic_identity": "cliente"}

    def es_admin(self):
        return False


class Administrador(Usuario):
    __mapper_args__ = {"polymorphic_identity": "administrador"}

    def es_admin(self):
        return True
