from datetime import date, datetime, time, timezone
from decimal import Decimal

from app.domain import Carrito, Venta
from app.services import (
    GeneradorReportes,
    ServicioPanel,
    ServicioVentas,
    generar_csv,
    guardar_csv,
    inicio_periodo,
)


def _vender(admin, negocio, db, cantidad=2):
    with db.session() as session:
        carrito = Carrito()
        carrito.agregar(negocio.producto_id, cantidad)
        return ServicioVentas(session).registrar(
            carrito,
            monto_recibido=Decimal("5000.00"),
            usuario_id=admin.id,
        )


def test_reportes_reflejan_la_venta(admin, negocio, db):
    _vender(admin, negocio, db)

    with db.session() as session:
        reportes = GeneradorReportes(session)

        assert reportes.total_ventas() == Decimal("2000.00")
        assert reportes.numero_ventas() == 1
        assert reportes.comparacion_metodos()["EFECTIVO"] == 1
        top = reportes.productos_mas_vendidos(limit=1)
        assert top[0].nombre == "Pan campesino"
        assert top[0].unidades == 2


def test_inicio_periodo_es_anterior_ala_venta(admin, negocio, db):
    venta = _vender(admin, negocio, db)

    assert inicio_periodo("dia") <= venta.fecha
    assert inicio_periodo("semana") <= venta.fecha
    assert inicio_periodo("mes") <= venta.fecha


def test_panel_resume_ventas_y_stock(admin, negocio, db, tmp_path):
    _vender(admin, negocio, db)

    with db.session() as session:
        panel = ServicioPanel(session, tmp_path).resumen()

    assert panel.numero_ventas == 1
    assert panel.ventas_dia == Decimal("2000.00")
    assert panel.total_vendido == Decimal("2000.00")
    assert panel.comparacion["EFECTIVO"] == 1
    assert panel.ultimas_ventas[0].vendedor == admin.nombre


def test_exportacion_csv_incluye_venta_y_productos(admin, negocio, db, tmp_path):
    _vender(admin, negocio, db)

    with db.session() as session:
        contenido = generar_csv(session, "dia")
        ruta = guardar_csv(tmp_path / "reporte.csv", session, "dia")

    assert "Venta" in contenido
    assert "Pan campesino" in contenido
    assert "EFECTIVO" in contenido.upper()
    assert ruta.exists()
    assert ruta.read_text(encoding="utf-8").splitlines() == contenido.splitlines()


def test_ventas_por_dia_longitud_y_relleno_cero(db):
    with db.session() as session:
        dias = GeneradorReportes(session).ventas_por_dia(7)

    assert isinstance(dias, tuple)
    assert len(dias) == 7
    assert all(d.total == Decimal("0.00") and d.ventas == 0 for d in dias)

    fechas = [d.fecha for d in dias]
    assert fechas == sorted(fechas)
    assert fechas[-1] == date.today()


def test_ventas_por_dia_incluye_venta_del_dia_local(admin, negocio, db):
    venta = _vender(admin, negocio, db)
    dia = date.today()
    # 23:30 local belongs to that local day even though it is the next UTC day.
    momento_utc = datetime.combine(dia, time(23, 30)).astimezone(timezone.utc).replace(tzinfo=None)
    with db.session() as session:
        session.get(Venta, venta.id).fecha = momento_utc

    with db.session() as session:
        dias = GeneradorReportes(session).ventas_por_dia(5)

    hoy = dias[-1]
    assert hoy.fecha == dia
    assert hoy.ventas == 1
    assert hoy.total == Decimal("2000.00")
    assert sum(d.ventas for d in dias[:-1]) == 0


def test_ventas_por_dia_excluye_ventas_anuladas(admin, negocio, db):
    venta = _vender(admin, negocio, db)

    with db.session() as session:
        ServicioVentas(session).anular(venta.id, "prueba")

    with db.session() as session:
        dias = GeneradorReportes(session).ventas_por_dia(3)

    assert sum(d.ventas for d in dias) == 0
    assert all(d.total == Decimal("0.00") for d in dias)


def test_panel_incluye_conteos_por_periodo(admin, negocio, db, tmp_path):
    _vender(admin, negocio, db)

    with db.session() as session:
        panel = ServicioPanel(session, tmp_path).resumen()

    assert panel.ventas_dia_count == 1
    assert panel.ventas_semana_count == 1
    assert panel.ventas_mes_count == 1
    assert len(panel.ventas_por_dia) == 30
