import logging

import pytest

from app import create_app


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    monkeypatch.setattr("config.load_dotenv", lambda: None)
    for name in ("SECRET_KEY", "DATABASE_URL", "SQLALCHEMY_DATABASE_URI"):
        monkeypatch.delenv(name, raising=False)


def test_development_fallback_is_stable_and_warns(caplog):
    with caplog.at_level(logging.WARNING):
        first = create_app("development")
        second = create_app("development")
    assert first.secret_key == second.secret_key
    assert "SECRET_KEY" in caplog.text


def test_production_requires_secret_key():
    with pytest.raises(RuntimeError, match="SECRET_KEY must be set"):
        create_app("production")


def test_production_cookie_settings(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "configured-test-key")
    app = create_app("production")
    assert app.secret_key == "configured-test-key"
    assert app.config["SESSION_COOKIE_SECURE"] is True
    assert app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert app.config["SESSION_COOKIE_SAMESITE"] == "Lax"
    assert app.config["REMEMBER_COOKIE_SECURE"] is True


def test_database_url_alias_and_canonical_precedence(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///fallback.db")
    assert create_app().config["SQLALCHEMY_DATABASE_URI"] == "sqlite:///fallback.db"
    monkeypatch.setenv("SQLALCHEMY_DATABASE_URI", "sqlite:///preferred.db")
    assert create_app().config["SQLALCHEMY_DATABASE_URI"] == "sqlite:///preferred.db"


@pytest.mark.parametrize("configured", [False, True])
def test_storefront_footer_settings(monkeypatch, configured):
    from app import db

    settings = {
        "PANADERIA_DIRECCION": "<Calle 8>",
        "PANADERIA_HORARIO": "Lunes a sábado",
        "PANADERIA_INSTAGRAM": "https://instagram.example/bakery",
        "PANADERIA_FACEBOOK": "javascript:alert(1)",
    }
    for name, value in settings.items():
        if configured:
            monkeypatch.setenv(name, value)
        else:
            monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("SQLALCHEMY_DATABASE_URI", "sqlite:///:memory:")
    app = create_app()
    for name, value in settings.items():
        assert app.config[name] == (value if configured else "")
    with app.app_context():
        db.create_all()
        response = app.test_client().get("/")
    assert response.status_code == 200
    footer = response.text.split("<footer", 1)[1].split("</footer>", 1)[0]
    assert "javascript:" not in footer and "Facebook" not in footer
    assert "<Calle 8>" not in footer
    assert ("&lt;Calle 8&gt;" in footer) is configured
    assert ("Lunes a sábado" in footer) is configured
    assert ('href="https://instagram.example/bakery"' in footer) is configured
    assert ('rel="noopener noreferrer"' in footer) is configured
    assert "Tu panadería de barrio." in footer
