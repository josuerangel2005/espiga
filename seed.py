import os
from decimal import Decimal

from sqlalchemy import select

from config import Config
from app.domain import Categoria, MovimientoInventario, Producto, TipoMovimiento, Usuario
from app.infrastructure.database import Database

_SAMPLES = {
    "pan": [("Pan campesino", "6000"), ("Baguette", "4500"), ("Pan integral", "5500")],
    "pasteles": [("Pastel de chocolate", "20000"), ("Tarta de limón", "18000"), ("Milhoja", "7000")],
    "galletas": [("Galleta de avena", "2500"), ("Galleta de chocolate", "3000"), ("Polvorosa", "2000")],
    "bebidas": [("Café", "3500"), ("Chocolate caliente", "4500"), ("Jugo de naranja", "5000")],
}
_SAMPLE_IMAGES = {"pan": "masa", "pasteles": "pastel", "galletas": "galleta", "bebidas": "cafe"}
_PRODUCT_IMAGES = {"Baguette": "baguette"}
_DEFAULT_ADMIN_EMAIL = "admin@example.com"


def seed(config: Config | None = None, database: Database | None = None) -> Database:
    config = config or Config.from_env()
    database = database or Database(config.database_url)
    database.create_all()
    with database.session() as session:
        admin_email = os.getenv("ADMIN_EMAIL", _DEFAULT_ADMIN_EMAIL)
        admin = session.scalar(select(Usuario).filter_by(correo=admin_email))
        if admin is None:
            password = os.getenv("ADMIN_PASSWORD")
            if password is None and config.allow_dev_seed_password:
                password = "admin123"
            if not password:
                raise RuntimeError("ADMIN_PASSWORD must be set outside local development.")
            admin = Usuario(nombre="Administrador", correo=admin_email)
            admin.set_password(password)
            session.add(admin)
            session.flush()
        elif not admin.es_admin():
            raise RuntimeError("The seed administrator email belongs to a non-admin user.")

        for name, products in _SAMPLES.items():
            category = session.scalar(select(Categoria).filter_by(nombre=name))
            if category is None:
                category = Categoria(nombre=name)
                session.add(category)
                session.flush()
            for product, price in products:
                exists = session.scalar(
                    select(Producto.id).filter_by(nombre=product, categoria_id=category.id)
                )
                if exists is None:
                    entidad = Producto(
                        nombre=product,
                        precio=Decimal(price),
                        stock=20,
                        categoria=category,
                        imagen=f"img/productos/{_PRODUCT_IMAGES.get(product, _SAMPLE_IMAGES[name])}.webp",
                    )
                    session.add(entidad)
                    session.flush()
                    session.add(
                        MovimientoInventario(
                            producto=entidad,
                            usuario=admin,
                            tipo=TipoMovimiento.ENTRADA,
                            cantidad=20,
                            stock_resultante=20,
                            motivo="Stock inicial",
                        )
                    )
    return database


if __name__ == "__main__":
    seed()
