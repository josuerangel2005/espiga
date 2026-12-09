import pytest

from app.domain import DomainError
from app.services import ServicioAutenticacion


def test_autentica_admin_sin_distinguir_mayusculas(admin, db):
    with db.session() as session:
        usuario = ServicioAutenticacion(session).autenticar("ADMIN@example.com", "admin123")

    assert usuario.id == admin.id
    assert usuario.es_admin


def test_rechaza_password_incorrecta(admin, db):
    with db.session() as session:
        with pytest.raises(DomainError):
            ServicioAutenticacion(session).autenticar("admin@example.com", "incorrecta")


def test_actualiza_perfil(admin, db):
    with db.session() as session:
        servicio = ServicioAutenticacion(session)
        servicio.actualizar_perfil(admin.id, "Administradora", "3119876543")
        usuario = servicio.obtener(admin.id)

    assert usuario.nombre == "Administradora"
    assert usuario.telefono == "3119876543"


def test_cambia_password_y_permite_nuevo_acceso(admin, db):
    with db.session() as session:
        servicio = ServicioAutenticacion(session)
        servicio.cambiar_password(admin.id, "admin123", "clave12345", "clave12345")

    with db.session() as session:
        assert ServicioAutenticacion(session).autenticar("admin@example.com", "clave12345")

    with db.session() as session:
        with pytest.raises(DomainError):
            ServicioAutenticacion(session).autenticar("admin@example.com", "admin123")


def test_rechaza_password_actual_incorrecta(admin, db):
    with db.session() as session:
        with pytest.raises(DomainError):
            ServicioAutenticacion(session).cambiar_password(
                admin.id, "incorrecta", "clave12345", "clave12345"
            )
