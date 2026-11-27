from flask import Flask, render_template
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import CSRFProtect

from config import DevConfig, ProductionConfig, TestConfig

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message = "Inicia sesión para continuar."
csrf = CSRFProtect()


def create_app(config_name="development"):
    config_type = {"development": DevConfig, "testing": TestConfig, "production": ProductionConfig}[config_name]
    app = Flask(__name__)
    app.config.from_object(config_type)
    app.config.update(config_type.settings())
    if not app.secret_key:
        raise RuntimeError("SECRET_KEY must be set.")

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    from app.models import Usuario
    from app.routes import admin, auth, carrito, catalogo

    for route in (catalogo, auth, carrito, admin):
        app.register_blueprint(route.bp)

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template("errors/404.html"), 404

    @login_manager.user_loader
    def load_user(user_id):
        try:
            identifier = int(user_id)
        except (TypeError, ValueError):
            return None
        return db.session.get(Usuario, identifier)

    return app
