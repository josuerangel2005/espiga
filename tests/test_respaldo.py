from __future__ import annotations

import hashlib
import os
import re
import sqlite3
import subprocess
import sys
import textwrap
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.domain import Categoria, DomainError, Producto
from app.infrastructure.database import Database
from app.services.respaldo import ServicioRespaldo
from config import BASE_DIR, Config


def _base_de_archivo(ruta):
    database = Database(f"sqlite:///{ruta.as_posix()}")
    database.create_all()
    return database


def _sembrar(database, nombres):
    with database.session() as session:
        categoria = Categoria(nombre="Pan")
        session.add(categoria)
        session.flush()
        for indice, nombre in enumerate(nombres):
            session.add(
                Producto(
                    nombre=nombre,
                    precio=Decimal("10.00"),
                    stock=indice + 1,
                    activo=True,
                    categoria_id=categoria.id,
                )
            )
        session.flush()


def _agregar_producto(database, nombre):
    with database.session() as session:
        categoria = session.query(Categoria).first()
        session.add(
            Producto(
                nombre=nombre,
                precio=Decimal("5.00"),
                stock=1,
                activo=True,
                categoria_id=categoria.id,
            )
        )
        session.flush()


def _productos(ruta):
    conn = sqlite3.connect(ruta)
    try:
        filas = conn.execute("SELECT nombre FROM productos ORDER BY nombre").fetchall()
        return [fila[0] for fila in filas]
    finally:
        conn.close()


def _integridad_ok(ruta):
    conn = sqlite3.connect(ruta)
    try:
        return conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        conn.close()


def test_config_expone_carpeta_de_respaldos_sin_cambiar_comportamiento():
    config = Config.from_env(testing=True)

    assert config.database_url == "sqlite:///:memory:"
    assert config.allow_dev_seed_password is True
    assert config.backups_dir == BASE_DIR / "respaldos"


def test_crear_genera_copia_valida_con_las_mismas_filas(tmp_path):
    live_path = tmp_path / "live.db"
    live = _base_de_archivo(live_path)
    _sembrar(live, ["Uno", "Dos", "Tres"])
    destino = tmp_path / "copia.db"

    ruta = ServicioRespaldo(live, backups_dir=tmp_path / "respaldos").crear(destino)

    assert ruta == destino
    assert destino.exists()
    assert _productos(destino) == ["Dos", "Tres", "Uno"]
    assert _integridad_ok(destino)


def test_crear_usa_carpeta_y_nombre_por_defecto(tmp_path):
    live_path = tmp_path / "live.db"
    live = _base_de_archivo(live_path)
    _sembrar(live, ["Uno"])
    respaldos = tmp_path / "respaldos"

    ruta = ServicioRespaldo(live, backups_dir=respaldos).crear()

    assert ruta.parent == respaldos
    assert re.fullmatch(r"panaderia-\d{8}-\d{6}\.db", ruta.name)
    assert ruta.exists()


def test_restaurar_reemplaza_los_datos_y_crea_respaldo_previo(tmp_path):
    live_path = tmp_path / "live.db"
    respaldos = tmp_path / "respaldos"
    live = _base_de_archivo(live_path)
    _sembrar(live, ["Original"])
    origen = tmp_path / "respaldo.db"
    ServicioRespaldo(live, backups_dir=respaldos).crear(origen)

    _agregar_producto(live, "Extra")
    assert _productos(live_path) == ["Extra", "Original"]

    ServicioRespaldo(live, backups_dir=respaldos).restaurar(origen)

    assert _productos(live_path) == ["Original"]
    seguridad = list(respaldos.glob("*-antes-de-restaurar.db"))
    assert len(seguridad) == 1
    assert _productos(seguridad[0]) == ["Extra", "Original"]


def test_restaurar_archivo_inexistente_lanza_domainerror_y_conserva_datos(tmp_path):
    live_path = tmp_path / "live.db"
    live = _base_de_archivo(live_path)
    _sembrar(live, ["Original"])

    with pytest.raises(DomainError):
        ServicioRespaldo(live, backups_dir=tmp_path / "respaldos").restaurar(
            tmp_path / "no-existe.db"
        )

    assert _productos(live_path) == ["Original"]


def test_restaurar_archivo_no_sqlite_lanza_domainerror_y_conserva_datos(tmp_path):
    live_path = tmp_path / "live.db"
    live = _base_de_archivo(live_path)
    _sembrar(live, ["Original"])
    basura = tmp_path / "basura.db"
    basura.write_text("esto no es una base de datos", encoding="utf-8")

    with pytest.raises(DomainError):
        ServicioRespaldo(live, backups_dir=tmp_path / "respaldos").restaurar(basura)

    assert _productos(live_path) == ["Original"]


def test_restaurar_sqlite_sin_tablas_lanza_domainerror_y_conserva_datos(tmp_path):
    live_path = tmp_path / "live.db"
    live = _base_de_archivo(live_path)
    _sembrar(live, ["Original"])
    vacia = tmp_path / "vacia.db"
    conn = sqlite3.connect(vacia)
    try:
        conn.execute("CREATE TABLE otra (id INTEGER)")
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(DomainError):
        ServicioRespaldo(live, backups_dir=tmp_path / "respaldos").restaurar(vacia)

    assert _productos(live_path) == ["Original"]


def test_base_en_memoria_lanza_domainerror(tmp_path):
    memoria = Database("sqlite:///:memory:")
    memoria.create_all()
    servicio = ServicioRespaldo(memoria, backups_dir=tmp_path / "respaldos")
    origen = tmp_path / "algo.db"
    sqlite3.connect(origen).close()

    with pytest.raises(DomainError):
        servicio.crear()
    with pytest.raises(DomainError):
        servicio.restaurar(origen)


def test_url_sqlite_sin_archivo_lanza_domainerror(tmp_path):
    database = Database("sqlite://")

    with pytest.raises(DomainError):
        ServicioRespaldo(database, backups_dir=tmp_path / "respaldos").crear()


def test_backend_no_sqlite_lanza_domainerror(tmp_path):
    from sqlalchemy.engine import URL

    falso = SimpleNamespace(
        engine=SimpleNamespace(url=URL.create("postgresql"), dispose=lambda: None)
    )

    with pytest.raises(DomainError):
        ServicioRespaldo(falso, backups_dir=tmp_path / "respaldos").crear()


# ---------------------------------------------------------------------------
# Regression tests for the correction batch (B1, B2, B3, N1, N2).
#
# Any case that could hang if the bug returns runs in a subprocess with a
# timeout, so the suite itself can never block.
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parents[1]


def _run_with_timeout(code, *args, timeout=20):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT)
    return subprocess.run(
        [sys.executable, "-c", textwrap.dedent(code), *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
    )


_BOOTSTRAP = """
import hashlib, sqlite3, sys
from decimal import Decimal
from pathlib import Path

from app.domain import Categoria, DomainError, Producto
from app.infrastructure.database import Database
from app.services.respaldo import ServicioRespaldo


def build(path, nombres):
    database = Database(f"sqlite:///{path.as_posix()}")
    database.create_all()
    with database.session() as session:
        categoria = Categoria(nombre="Pan")
        session.add(categoria)
        session.flush()
        for indice, nombre in enumerate(nombres):
            session.add(
                Producto(
                    nombre=nombre,
                    precio=Decimal("1.00"),
                    stock=indice + 1,
                    activo=True,
                    categoria_id=categoria.id,
                )
            )
        session.flush()
    return database
"""


def test_restaurar_sobre_el_archivo_vivo_falla_sin_modificarlo(tmp_path):
    code = (
        _BOOTSTRAP
        + """
live_path = Path(sys.argv[1])
database = build(live_path, ["orig"])
before = hashlib.sha256(live_path.read_bytes()).hexdigest()
servicio = ServicioRespaldo(database, backups_dir=live_path.parent / "respaldos")
try:
    servicio.restaurar(live_path)
except DomainError:
    pass
else:
    print("NO_DOMAIN_ERROR")
    raise SystemExit(2)
after = hashlib.sha256(live_path.read_bytes()).hexdigest()
if before != after:
    print("LIVE_MODIFIED")
    raise SystemExit(3)
print("OK")
"""
    )
    result = _run_with_timeout(code, str(tmp_path / "live.db"))
    assert result.returncode == 0, result.stdout + result.stderr
    assert "OK" in result.stdout


def test_crear_sobre_el_archivo_vivo_falla_sin_modificarlo(tmp_path):
    code = (
        _BOOTSTRAP
        + """
live_path = Path(sys.argv[1])
database = build(live_path, ["orig"])
before = hashlib.sha256(live_path.read_bytes()).hexdigest()
servicio = ServicioRespaldo(database, backups_dir=live_path.parent / "respaldos")
try:
    servicio.crear(live_path)
except DomainError:
    pass
else:
    print("NO_DOMAIN_ERROR")
    raise SystemExit(2)
after = hashlib.sha256(live_path.read_bytes()).hexdigest()
if before != after:
    print("LIVE_MODIFIED")
    raise SystemExit(3)
print("OK")
"""
    )
    result = _run_with_timeout(code, str(tmp_path / "live.db"))
    assert result.returncode == 0, result.stdout + result.stderr
    assert "OK" in result.stdout


def test_restaurar_con_ruta_relativa_funciona(tmp_path, monkeypatch):
    live_path = tmp_path / "live.db"
    live = _base_de_archivo(live_path)
    _sembrar(live, ["Original"])
    otro = tmp_path / "b.db"
    otro_db = _base_de_archivo(otro)
    _sembrar(otro_db, ["Relativo"])

    monkeypatch.chdir(tmp_path)
    ServicioRespaldo(live, backups_dir=tmp_path / "respaldos").restaurar("b.db")

    assert _productos(live_path) == ["Relativo"]


def test_dos_restauraciones_en_el_mismo_segundo_conservan_el_original(tmp_path, monkeypatch):
    import app.services.respaldo as modulo

    class FixedDatetime(modulo.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2030, 1, 1, 0, 0, 0)

    monkeypatch.setattr(modulo, "datetime", FixedDatetime)

    live_path = tmp_path / "live.db"
    respaldos = tmp_path / "respaldos"
    live = _base_de_archivo(live_path)
    _sembrar(live, ["Original"])
    origen = tmp_path / "b.db"
    origen_db = _base_de_archivo(origen)
    _sembrar(origen_db, ["Restaurado"])

    servicio = ServicioRespaldo(live, backups_dir=respaldos)
    servicio.restaurar(origen)
    servicio.restaurar(origen)

    # The pre-restore data must still be recoverable from some safety copy.
    assert any(
        "Original" in _productos(copia) for copia in respaldos.glob("*.db")
    ), "se perdió el respaldo de seguridad: se sobrescribió con el mismo nombre"


def test_restaurar_con_escritura_abierta_es_domainerror_sin_colgarse(tmp_path):
    code = (
        _BOOTSTRAP
        + """
live_path = Path(sys.argv[1])
database = build(live_path, ["orig"])
build(live_path.parent / "b.db", ["z"])
session = database.new_session()
session.add(Categoria(nombre="pendiente"))
session.flush()  # holds a write lock on the live database
servicio = ServicioRespaldo(database, backups_dir=live_path.parent / "respaldos")
try:
    servicio.restaurar(live_path.parent / "b.db")
except DomainError:
    pass
except OSError:
    pass
else:
    print("NO_ERROR")
    raise SystemExit(2)
finally:
    session.rollback()
    session.close()
print("OK")
"""
    )
    result = _run_with_timeout(code, str(tmp_path / "live.db"), timeout=20)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "OK" in result.stdout
