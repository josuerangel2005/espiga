from config import Config
from app.domain import Categoria, MovimientoInventario, Producto, Usuario
from app.services import ServicioAutenticacion
from seed import seed


def test_config_de_pruebas_usa_memoria_y_semilla_de_desarrollo():
    config = Config.from_env(testing=True)

    assert config.database_url == "sqlite:///:memory:"
    assert config.allow_dev_seed_password is True


def test_seed_crea_admin_catalogo_y_movimientos(db, tmp_path):
    config = Config.from_env(testing=True)

    seed(config, db)

    with db.session() as session:
        assert session.query(Usuario).count() == 1
        assert session.query(Categoria).count() == 4
        assert session.query(Producto).count() == 12
        assert session.query(MovimientoInventario).count() == 12
        assert ServicioAutenticacion(session).autenticar("admin@example.com", "admin123")


def test_seed_es_idempotente(db, tmp_path):
    config = Config.from_env(testing=True)

    seed(config, db)
    seed(config, db)

    with db.session() as session:
        assert session.query(Usuario).count() == 1
        assert session.query(Categoria).count() == 4
        assert session.query(Producto).count() == 12
        assert session.query(MovimientoInventario).count() == 12
