import pytest

from app.models import Usuario
from seed import seed


@pytest.mark.parametrize(
    ("configured_email", "expected_email"),
    [(None, "admin@example.com"), ("bakery-admin@example.com", "bakery-admin@example.com")],
    ids=["default-email", "configured-email"],
)
def test_seeded_admin_can_log_in(app, db, client, monkeypatch, configured_email, expected_email):
    password = "seed-only-test-password"
    monkeypatch.setenv("ADMIN_PASSWORD", password)
    if configured_email is None:
        monkeypatch.delenv("ADMIN_EMAIL", raising=False)
    else:
        monkeypatch.setenv("ADMIN_EMAIL", configured_email)

    seed(app)
    seed(app)

    admin = db.session.scalars(db.select(Usuario)).one()
    assert admin.es_admin()
    response = client.post("/login", data={"correo": admin.correo, "password": password})
    assert response.status_code == 302
    assert client.get("/admin").status_code == 200
    assert admin.correo == expected_email
