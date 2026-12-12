from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from config import ASSETS_DIR, Config
from app.domain import (
    Categoria,
    CierreCaja,
    EstadoVenta,
    MovimientoInventario,
    Producto,
    Usuario,
    Venta,
)
from app.services import (
    GeneradorReportes,
    ResultadoAlmacenamiento,
    ServicioCaja,
    ServicioPanel,
)
from seed import seed, subir_imagenes

# Fixed "local" reference so the demo history is deterministic in tests.
BOGOTA = timezone(timedelta(hours=-5))
NOW_LOCAL = datetime(2026, 12, 10, 14, 0, tzinfo=BOGOTA)
NOW_UTC = NOW_LOCAL.astimezone(timezone.utc).replace(tzinfo=None)


def _seed_demo(db):
    return seed(Config.from_env(testing=True), db, demo=True, now=NOW_LOCAL)


def _counts(db):
    with db.session() as session:
        return (
            session.query(Usuario).count(),
            session.query(Producto).count(),
            session.query(Venta).count(),
            session.query(MovimientoInventario).count(),
            session.query(CierreCaja).count(),
        )


def test_every_seeded_product_has_its_own_photo(db):
    _seed_demo(db)
    with db.session() as session:
        productos = session.query(Producto).all()
        assert len(productos) == 20
        imagenes = set()
        for producto in productos:
            assert producto.imagen, producto.nombre
            assert producto.imagen.startswith("img/productos/"), producto.imagen
            assert producto.imagen.endswith(".webp"), producto.imagen
            ruta = ASSETS_DIR / producto.imagen
            assert ruta.is_file(), f"missing image for {producto.nombre}: {ruta}"
            assert ruta.stat().st_size > 0
            imagenes.add(producto.imagen)
        assert len(imagenes) == 20


def test_panel_resumen_is_populated(db, monkeypatch):
    _seed_demo(db)
    monkeypatch.setattr("app.services.reportes.utcnow_naive", lambda: NOW_UTC)
    with db.session() as session:
        resumen = ServicioPanel(session, ASSETS_DIR).resumen()

    assert resumen.ventas_dia > 0
    assert resumen.ventas_semana > 0
    assert resumen.ventas_mes > 0
    assert resumen.total_vendido > 0
    assert resumen.numero_ventas > 0
    assert len(resumen.top_productos) == 5
    assert len(resumen.bajo_stock) >= 3
    assert len(resumen.ultimas_ventas) == 5


def test_inventory_stock_chain_is_consistent(db):
    _seed_demo(db)
    with db.session() as session:
        for producto in session.query(Producto).all():
            movimientos = (
                session.query(MovimientoInventario)
                .filter_by(producto_id=producto.id)
                .order_by(MovimientoInventario.fecha, MovimientoInventario.id)
                .all()
            )
            assert movimientos, producto.nombre
            stock = 0
            for movimiento in movimientos:
                stock += movimiento.cantidad
                assert stock == movimiento.stock_resultante, (
                    producto.nombre,
                    movimiento.id,
                )
                assert movimiento.stock_resultante >= 0
            assert stock == producto.stock, producto.nombre


def test_low_stock_products_exist(db):
    _seed_demo(db)
    with db.session() as session:
        bajos = (
            session.query(Producto)
            .filter(Producto.activo.is_(True), Producto.stock < 5)
            .all()
        )
    assert len(bajos) >= 3
    assert any(producto.stock == 0 for producto in bajos)


def test_sale_money_invariants(db):
    _seed_demo(db)
    with db.session() as session:
        ventas = session.query(Venta).all()
        assert ventas
        for venta in ventas:
            esperado = sum(
                (detalle.subtotal() for detalle in venta.detalles), Decimal("0.00")
            )
            assert venta.total == esperado, venta.id
            assert venta.monto_recibido >= venta.total, venta.id
            assert venta.cambio == venta.monto_recibido - venta.total, venta.id


def test_annulled_sales_are_excluded_from_totals(db):
    _seed_demo(db)
    with db.session() as session:
        anuladas = session.query(Venta).filter_by(estado=EstadoVenta.ANULADA).all()
        assert anuladas
        for venta in anuladas:
            assert venta.fecha_anulacion is not None
            assert venta.motivo_anulacion

        completadas = (
            session.query(Venta).filter_by(estado=EstadoVenta.COMPLETADA).all()
        )
        total_completadas = sum(
            (venta.total for venta in completadas), Decimal("0.00")
        )
        assert GeneradorReportes(session).total_ventas() == total_completadas


def test_cash_history_and_preview(db):
    _seed_demo(db)
    with db.session() as session:
        caja = ServicioCaja(session)
        historial = caja.historial()
        assert len(historial) == 89

        preview = caja.previsualizar(fondo_inicial=50000)
        assert preview.numero_ventas > 0
        assert preview.ventas_efectivo > 0
        assert preview.efectivo_esperado == Decimal("50000.00") + preview.ventas_efectivo


def test_demo_seed_is_idempotent(db):
    config = Config.from_env(testing=True)
    seed(config, db, demo=True, now=NOW_LOCAL)
    primeras = _counts(db)

    seed(config, db, demo=True, now=NOW_LOCAL)
    segundas = _counts(db)

    assert primeras == segundas


def test_base_seed_counts_unchanged(db):
    seed(Config.from_env(testing=True), db, demo=False)
    with db.session() as session:
        assert session.query(Usuario).count() == 1
        assert session.query(Categoria).count() == 4
        assert session.query(Producto).count() == 12
        assert session.query(MovimientoInventario).count() == 12
        assert session.query(Venta).count() == 0
        assert session.query(CierreCaja).count() == 0


class _AlmacenamientoFalso:
    def guardar(self, local_path, *, carpeta, tipo):
        ruta = Path(local_path)
        return ResultadoAlmacenamiento(
            ruta_local=ruta, url_remota=f"https://cdn.example/{ruta.name}"
        )


def test_seed_con_cloudinary_migra_las_imagenes(db, monkeypatch):
    monkeypatch.setattr("seed.crear_almacenamiento", lambda config: _AlmacenamientoFalso())

    seed(Config.from_env(testing=True), db)

    with db.session() as session:
        productos = session.query(Producto).all()
        assert len(productos) == 12
        for producto in productos:
            assert producto.imagen.startswith("https://cdn.example/")


def test_subir_imagenes_migra_solo_la_base_existente(db, monkeypatch):
    seed(Config.from_env(testing=True), db)
    monkeypatch.setattr("seed.crear_almacenamiento", lambda config: _AlmacenamientoFalso())

    resumen = subir_imagenes(Config.from_env(testing=True), db)

    assert resumen.subidas == 12
    with db.session() as session:
        for producto in session.query(Producto).all():
            assert producto.imagen.startswith("https://cdn.example/")
