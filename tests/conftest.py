from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.domain import Categoria, Producto, Usuario
from app.infrastructure.database import Database
from app.services.dto import usuario_a_vista


@pytest.fixture
def db():
    database = Database("sqlite:///:memory:")
    database.create_all()
    try:
        yield database
    finally:
        database.drop_all()


@pytest.fixture
def admin(db):
    with db.session() as session:
        usuario = Usuario(
            nombre="Administrador",
            correo="admin@example.com",
            telefono="3001234567",
        )
        usuario.set_password("admin123")
        session.add(usuario)
        session.flush()
        return usuario_a_vista(usuario)


@pytest.fixture
def negocio(db):
    with db.session() as session:
        categoria = Categoria(nombre="Pan")
        session.add(categoria)
        session.flush()
        producto = Producto(
            nombre="Pan campesino",
            precio=Decimal("1000.00"),
            stock=10,
            activo=True,
            categoria_id=categoria.id,
        )
        session.add(producto)
        session.flush()
        return SimpleNamespace(categoria_id=categoria.id, producto_id=producto.id)
