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
