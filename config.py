import logging
import os
from pathlib import Path

from dotenv import load_dotenv

logger = logging.getLogger(__name__)


class Config:
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    UPLOAD_FOLDER = str(Path(__file__).resolve().parent / "app/static/img/productos/uploads")
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024
    PANADERIA_DIRECCION = ""
    PANADERIA_HORARIO = ""
    PANADERIA_INSTAGRAM = ""
    PANADERIA_FACEBOOK = ""

    @classmethod
    def settings(cls):
        load_dotenv()
        return {
            "SECRET_KEY": os.getenv("SECRET_KEY"),
            "SQLALCHEMY_DATABASE_URI": (
                os.getenv("SQLALCHEMY_DATABASE_URI") or os.getenv("DATABASE_URL") or "sqlite:///panaderia.db"
            ),
            "WHATSAPP_NUMERO": os.getenv("WHATSAPP_NUMERO", ""),
            "PANADERIA_DIRECCION": os.getenv("PANADERIA_DIRECCION", ""),
            "PANADERIA_HORARIO": os.getenv("PANADERIA_HORARIO", ""),
            "PANADERIA_INSTAGRAM": os.getenv("PANADERIA_INSTAGRAM", ""),
            "PANADERIA_FACEBOOK": os.getenv("PANADERIA_FACEBOOK", ""),
        }


class DevConfig(Config):
    ALLOW_DEV_SEED_PASSWORD = True

    @classmethod
    def settings(cls):
        settings = super().settings()
        if not settings["SECRET_KEY"]:
            logger.warning("SECRET_KEY is unset; using the development-only default.")
            settings["SECRET_KEY"] = "panaderia-development-only"
        settings["WHATSAPP_NUMERO"] = settings["WHATSAPP_NUMERO"] or "573001234567"
        return settings


class ProductionConfig(Config):
    SESSION_COOKIE_SECURE = True
    REMEMBER_COOKIE_SECURE = True


class TestConfig(Config):
    TESTING = True
    WTF_CSRF_ENABLED = False

    @classmethod
    def settings(cls):
        return {
            "SECRET_KEY": "test-only",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "WHATSAPP_NUMERO": "573001234567",
        }
