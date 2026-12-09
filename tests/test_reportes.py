from decimal import Decimal

from app.domain import Carrito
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
