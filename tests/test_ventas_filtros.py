"""Tests for sales list filters (S3): date range, text search and combinations."""

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

import pytest

from app.domain import Carrito, DomainError, EstadoVenta, Usuario, Venta
from app.services import ServicioVentas


def _carrito(producto_id: int, cantidad: int = 1) -> Carrito:
    carrito = Carrito()
    carrito.agregar(producto_id, cantidad)
    return carrito


def _registrar(servicio: ServicioVentas, usuario_id: int, negocio, cantidad: int = 1):
    return servicio.registrar(
        _carrito(negocio.producto_id, cantidad),
        monto_recibido=Decimal("1000.00") * cantidad,
        usuario_id=usuario_id,
    )


def _fijar_fecha(session, venta_id: int, momento: datetime) -> None:
    venta = session.get(Venta, venta_id)
    venta.fecha = momento
    session.flush()


def _inicio_utc(dia: date) -> datetime:
    """Local midnight for ``dia`` expressed as naive UTC, matching storage."""
    return datetime.combine(dia, time.min).astimezone(timezone.utc).replace(tzinfo=None)


def _crear_vendedor(session, nombre: str, correo: str) -> Usuario:
    usuario = Usuario(nombre=nombre, correo=correo, telefono="3001234567")
    usuario.set_password("clave1234")
    session.add(usuario)
    session.flush()
    return usuario


def test_filtra_por_rango_de_un_dia_inclusivo(admin, negocio, db):
    dia = date(2026, 5, 10)
    inicio = _inicio_utc(dia)
    fin = _inicio_utc(dia + timedelta(days=1))

    with db.session() as session:
        servicio = ServicioVentas(session)
        antes = _registrar(servicio, admin.id, negocio)
        _fijar_fecha(session, antes.id, inicio - timedelta(microseconds=1))
        al_inicio = _registrar(servicio, admin.id, negocio)
        _fijar_fecha(session, al_inicio.id, inicio)
        al_final = _registrar(servicio, admin.id, negocio)
        _fijar_fecha(session, al_final.id, fin - timedelta(microseconds=1))
        despues = _registrar(servicio, admin.id, negocio)
        _fijar_fecha(session, despues.id, fin)

        resultado = servicio.listar(desde=dia, hasta=dia)

    assert [venta.id for venta in resultado] == [al_final.id, al_inicio.id]


def test_filtra_desde_una_fecha(admin, negocio, db):
    dia = date(2026, 5, 10)
    inicio = _inicio_utc(dia)

    with db.session() as session:
        servicio = ServicioVentas(session)
        antes = _registrar(servicio, admin.id, negocio)
        _fijar_fecha(session, antes.id, inicio - timedelta(microseconds=1))
        al_inicio = _registrar(servicio, admin.id, negocio)
        _fijar_fecha(session, al_inicio.id, inicio)
        despues = _registrar(servicio, admin.id, negocio)
        _fijar_fecha(session, despues.id, inicio + timedelta(days=1))

        ids = {venta.id for venta in servicio.listar(desde=dia)}

    assert ids == {al_inicio.id, despues.id}


def test_filtra_hasta_una_fecha(admin, negocio, db):
    dia = date(2026, 5, 10)
    fin = _inicio_utc(dia + timedelta(days=1))

    with db.session() as session:
        servicio = ServicioVentas(session)
        al_final = _registrar(servicio, admin.id, negocio)
        _fijar_fecha(session, al_final.id, fin - timedelta(microseconds=1))
        despues = _registrar(servicio, admin.id, negocio)
        _fijar_fecha(session, despues.id, fin)

        ids = {venta.id for venta in servicio.listar(hasta=dia)}

    assert ids == {al_final.id}


def test_busca_por_nombre_de_vendedor_sin_distinguir_mayusculas(admin, negocio, db):
    with db.session() as session:
        servicio = ServicioVentas(session)
        cajero = _crear_vendedor(session, "Cajero Turno", "cajero@example.com")
        _registrar(servicio, admin.id, negocio)
        venta_cajero = _registrar(servicio, cajero.id, negocio)

        resultado = servicio.listar(texto="cAJERO")

    assert [venta.id for venta in resultado] == [venta_cajero.id]
    assert resultado[0].vendedor == "Cajero Turno"


def test_busca_por_id_de_venta_ignorando_el_numeral(admin, negocio, db):
    with db.session() as session:
        servicio = ServicioVentas(session)
        primera = _registrar(servicio, admin.id, negocio)
        _registrar(servicio, admin.id, negocio)

        sin_numeral = servicio.listar(texto=str(primera.id))
        con_numeral = servicio.listar(texto=f"#{primera.id}")

    assert [venta.id for venta in sin_numeral] == [primera.id]
    assert [venta.id for venta in con_numeral] == [primera.id]


def test_texto_escapa_comodines_de_busqueda(admin, negocio, db):
    with db.session() as session:
        servicio = ServicioVentas(session)
        _registrar(servicio, admin.id, negocio)

        assert servicio.listar(texto="%") == []


def test_rechaza_desde_posterior_a_hasta(admin, negocio, db):
    with db.session() as session:
        servicio = ServicioVentas(session)

        with pytest.raises(DomainError):
            servicio.listar(desde=date(2026, 5, 11), hasta=date(2026, 5, 10))


def test_combina_estado_busqueda_y_rango(admin, negocio, db):
    dia = date(2026, 5, 10)
    inicio = _inicio_utc(dia)

    with db.session() as session:
        servicio = ServicioVentas(session)
        completada = _registrar(servicio, admin.id, negocio)
        _fijar_fecha(session, completada.id, inicio)
        anulada = _registrar(servicio, admin.id, negocio)
        _fijar_fecha(session, anulada.id, inicio)
        servicio.anular(anulada.id, "Devolución de prueba", usuario_id=admin.id)
        otro_dia = _registrar(servicio, admin.id, negocio)
        _fijar_fecha(session, otro_dia.id, inicio + timedelta(days=2))

        resultado = servicio.listar(
            estado=EstadoVenta.COMPLETADA,
            desde=dia,
            hasta=dia,
            texto="admin",
        )

    assert [venta.id for venta in resultado] == [completada.id]


def test_listar_sin_filtros_y_con_limite_conserva_su_comportamiento(admin, negocio, db):
    with db.session() as session:
        servicio = ServicioVentas(session)
        primera = _registrar(servicio, admin.id, negocio)
        segunda = _registrar(servicio, admin.id, negocio)

        todas = servicio.listar()
        limitadas = servicio.listar(limit=1)
        vacias = servicio.listar(limit=0)
        con_texto_vacio = servicio.listar(texto="   ")

    assert {venta.id for venta in todas} == {primera.id, segunda.id}
    assert [venta.id for venta in limitadas] == [segunda.id]
    assert vacias == []
    assert {venta.id for venta in con_texto_vacio} == {primera.id, segunda.id}
