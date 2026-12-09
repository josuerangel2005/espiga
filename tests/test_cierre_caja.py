from decimal import Decimal

import pytest

from app.domain import Carrito, CierreCaja, DomainError
from app.services import ServicioCaja, ServicioVentas


def _carrito(producto_id: int, cantidad: int) -> Carrito:
    carrito = Carrito()
    carrito.agregar(producto_id, cantidad)
    return carrito


def _vender(session, negocio, admin, cantidad: int, recibido: str):
    return ServicioVentas(session).registrar(
        _carrito(negocio.producto_id, cantidad),
        monto_recibido=Decimal(recibido),
        usuario_id=admin.id,
    )


def test_previsualizacion_sin_ventas(admin, negocio, db):
    with db.session() as session:
        previo = ServicioCaja(session).previsualizar(fondo_inicial="5000")

    assert previo.fecha_apertura is None
    assert previo.ventas_efectivo == Decimal("0.00")
    assert previo.numero_ventas == 0
    assert previo.fondo_inicial == Decimal("5000.00")
    assert previo.efectivo_esperado == Decimal("5000.00")


def test_previsualizacion_suma_ventas_completadas(admin, negocio, db):
    with db.session() as session:
        anulada = _vender(session, negocio, admin, 1, "1000.00")
        _vender(session, negocio, admin, 2, "2000.00")
        ServicioVentas(session).anular(anulada.id, "Devolución", usuario_id=admin.id)

        previo = ServicioCaja(session).previsualizar(fondo_inicial="0")

    assert previo.ventas_efectivo == Decimal("2000.00")
    assert previo.numero_ventas == 1
    assert previo.efectivo_esperado == Decimal("2000.00")


def test_cierre_persiste_valores_y_diferencia_negativa(admin, negocio, db):
    with db.session() as session:
        _vender(session, negocio, admin, 1, "1000.00")

        cierre = ServicioCaja(session).cerrar(
            fondo_inicial="5000",
            efectivo_contado="5500",
            notas="  Turno de la mañana  ",
            usuario_id=admin.id,
        )

        assert cierre.fecha_apertura is None
        assert cierre.usuario_id == admin.id
        assert cierre.vendedor == admin.nombre
        assert cierre.fondo_inicial == Decimal("5000.00")
        assert cierre.ventas_efectivo == Decimal("1000.00")
        assert cierre.numero_ventas == 1
        assert cierre.efectivo_esperado == Decimal("6000.00")
        assert cierre.efectivo_contado == Decimal("5500.00")
        assert cierre.diferencia == Decimal("-500.00")
        assert cierre.notas == "Turno de la mañana"

        fila = session.query(CierreCaja).one()
        assert fila.id == cierre.id
        assert fila.diferencia == Decimal("-500.00")
        assert fila.fecha_cierre is not None


def test_cierre_excluye_ventas_anuladas(admin, negocio, db):
    with db.session() as session:
        _vender(session, negocio, admin, 1, "1000.00")
        anulada = _vender(session, negocio, admin, 2, "2000.00")
        ServicioVentas(session).anular(anulada.id, "Error de cobro", usuario_id=admin.id)

        cierre = ServicioCaja(session).cerrar(
            fondo_inicial="0",
            efectivo_contado="1000",
            usuario_id=admin.id,
        )

    assert cierre.ventas_efectivo == Decimal("1000.00")
    assert cierre.numero_ventas == 1
    assert cierre.efectivo_esperado == Decimal("1000.00")
    assert cierre.diferencia == Decimal("0.00")


def test_segundo_cierre_solo_cubre_ventas_posteriores(admin, negocio, db):
    with db.session() as session:
        servicio = ServicioCaja(session)
        _vender(session, negocio, admin, 1, "1000.00")
        primero = servicio.cerrar(
            fondo_inicial="0",
            efectivo_contado="1000",
            usuario_id=admin.id,
        )

        _vender(session, negocio, admin, 2, "2000.00")

        previo = servicio.previsualizar(fondo_inicial="0")
        assert previo.fecha_apertura == primero.fecha_cierre
        assert previo.ventas_efectivo == Decimal("2000.00")
        assert previo.numero_ventas == 1

        segundo = servicio.cerrar(
            fondo_inicial="0",
            efectivo_contado="2000",
            usuario_id=admin.id,
        )

    assert segundo.fecha_apertura == primero.fecha_cierre
    assert segundo.ventas_efectivo == Decimal("2000.00")
    assert segundo.diferencia == Decimal("0.00")


def test_rechaza_montos_negativos_y_no_persiste(admin, negocio, db):
    with db.session() as session:
        servicio = ServicioCaja(session)
        with pytest.raises(DomainError):
            servicio.cerrar(
                fondo_inicial="-1",
                efectivo_contado="0",
                usuario_id=admin.id,
            )
        with pytest.raises(DomainError):
            servicio.cerrar(
                fondo_inicial="0",
                efectivo_contado="-1",
                usuario_id=admin.id,
            )

        assert session.query(CierreCaja).count() == 0


def test_rechaza_usuario_inexistente(admin, negocio, db):
    with db.session() as session:
        with pytest.raises(DomainError):
            ServicioCaja(session).cerrar(
                fondo_inicial="0",
                efectivo_contado="0",
                usuario_id=999999,
            )

        assert session.query(CierreCaja).count() == 0


def test_rechaza_notas_demasiado_largas(admin, negocio, db):
    with db.session() as session:
        with pytest.raises(DomainError):
            ServicioCaja(session).cerrar(
                fondo_inicial="0",
                efectivo_contado="0",
                notas="x" * 251,
                usuario_id=admin.id,
            )

        assert session.query(CierreCaja).count() == 0


def test_historial_mas_reciente_primero(admin, negocio, db):
    with db.session() as session:
        servicio = ServicioCaja(session)
        primero = servicio.cerrar(
            fondo_inicial="0",
            efectivo_contado="0",
            usuario_id=admin.id,
        )
        segundo = servicio.cerrar(
            fondo_inicial="0",
            efectivo_contado="0",
            usuario_id=admin.id,
        )

        historial = servicio.historial()

    assert [cierre.id for cierre in historial] == [segundo.id, primero.id]


def test_el_cierre_no_bloquea_nuevas_ventas(admin, negocio, db):
    with db.session() as session:
        ServicioCaja(session).cerrar(
            fondo_inicial="0",
            efectivo_contado="0",
            usuario_id=admin.id,
        )

        venta = _vender(session, negocio, admin, 1, "1000.00")

    assert venta.total == Decimal("1000.00")
