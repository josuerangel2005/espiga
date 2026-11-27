from app.models import Cliente

REGISTRO = dict(nombre="Ana", correo="ANA@example.com", telefono="3001234567",
                password="original", confirmacion="original")


def test_registration_and_duplicate(client, db):
    missing = client.post("/registro", data={})
    assert missing.status_code == 400 and "Este campo es obligatorio." in missing.text
    assert client.get("/registro").status_code == 200
    assert client.post("/registro", data=REGISTRO | {"confirmacion": "no"}).status_code == 400
    assert client.post("/registro", data=REGISTRO).status_code == 302
    assert client.post("/registro", data=REGISTRO).status_code == 400
    user = db.session.scalars(db.select(Cliente)).one()
    assert user.correo == "ana@example.com"
    assert user._password_hash != REGISTRO["password"]
    assert user.verificar_password(REGISTRO["password"])


def test_login_profile_password_and_logout(client, db):
    client.post("/registro", data=REGISTRO)
    assert client.get("/perfil").location.startswith("/login?")
    credentials = {"correo": "ana@example.com", "password": "original"}
    assert client.post("/login?next=/perfil", data=credentials).location == "/perfil"
    assert client.post("/perfil", data=dict(nombre="Ana María", telefono="3007654321",
                                           direccion="Calle 7")).location == "/perfil"
    assert "Calle 7" in client.get("/perfil").text
    change = dict(password_actual="incorrect", password="nueva123", confirmacion="nueva123")
    assert client.post("/perfil", data=change).status_code == 400
    assert client.post("/perfil", data=change | {"password_actual": "original"}).status_code == 302
    assert db.session.scalars(db.select(Cliente)).one().verificar_password("nueva123")
    assert client.get("/logout").status_code == 405
    assert client.post("/logout").status_code == 302
    assert client.get("/perfil").status_code == 302
    assert client.post("/login", data=credentials).status_code == 400
    assert client.post("/login?next=//example.com", data=credentials | {"password": "nueva123"}).location == "/"
