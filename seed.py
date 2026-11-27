import os
from decimal import Decimal

from app import create_app, db
from app.models import Administrador, Categoria, Producto, Usuario

_SAMPLES = {
    "pan": [("Pan campesino", "6000"), ("Baguette", "4500"), ("Pan integral", "5500")],
    "pasteles": [("Pastel de chocolate", "20000"), ("Tarta de limón", "18000"), ("Milhoja", "7000")],
    "galletas": [("Galleta de avena", "2500"), ("Galleta de chocolate", "3000"), ("Polvorosa", "2000")],
    "bebidas": [("Café", "3500"), ("Chocolate caliente", "4500"), ("Jugo de naranja", "5000")],
}
_SAMPLE_IMAGES = {"pan": "masa", "pasteles": "pastel", "galletas": "galleta", "bebidas": "cafe"}
_PRODUCT_IMAGES = {"Baguette": "baguette"}
_DEFAULT_ADMIN_EMAIL = "admin@example.com"


def seed(app):
    admin_email = os.getenv("ADMIN_EMAIL", _DEFAULT_ADMIN_EMAIL)
    with app.app_context():
        db.create_all()
        admin = db.session.scalar(db.select(Usuario).filter_by(correo=admin_email))
        if admin is None:
            password = os.getenv("ADMIN_PASSWORD")
            if password is None and app.config.get("ALLOW_DEV_SEED_PASSWORD"):
                password = "admin123"
            if not password:
                raise RuntimeError("ADMIN_PASSWORD must be set outside local development.")
            admin = Administrador(nombre="Administrador", correo=admin_email)
            admin.set_password(password)
            db.session.add(admin)
        elif not admin.es_admin():
            raise RuntimeError("The seed administrator email belongs to a non-admin user.")

        for name, products in _SAMPLES.items():
            category = db.session.scalar(db.select(Categoria).filter_by(nombre=name))
            if category is None:
                category = Categoria(nombre=name)
                db.session.add(category)
                db.session.flush()
            for product, price in products:
                if db.session.scalar(db.select(Producto.id).filter_by(nombre=product, categoria_id=category.id)) is None:
                    db.session.add(Producto(
                        nombre=product, precio=Decimal(price), stock=20,
                        categoria=category,
                        imagen=f"img/productos/{_PRODUCT_IMAGES.get(product, _SAMPLE_IMAGES[name])}.webp",
                    ))
        db.session.commit()


if __name__ == "__main__":
    seed(create_app("development"))
