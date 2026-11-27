import os
from pathlib import Path
from secrets import token_hex

from dotenv import load_dotenv


class Config:
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    UPLOAD_FOLDER = str(Path(__file__).resolve().parent / "app/static/img/productos/uploads")
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024

    @classmethod
    def settings(cls):
        load_dotenv()
        return {
            "SECRET_KEY": os.getenv("SECRET_KEY"),
            "SQLALCHEMY_DATABASE_URI": os.getenv("SQLALCHEMY_DATABASE_URI", "sqlite:///panaderia.db"),
            "WHATSAPP_NUMERO": os.getenv("WHATSAPP_NUMERO", ""),
        }


class DevConfig(Config):
    ALLOW_DEV_SEED_PASSWORD = True

    @classmethod
    def settings(cls):
        settings = super().settings()
        settings["SECRET_KEY"] = settings["SECRET_KEY"] or token_hex(32)
        settings["WHATSAPP_NUMERO"] = settings["WHATSAPP_NUMERO"] or "573001234567"
        return settings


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
