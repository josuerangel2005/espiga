"""Invoice generation: numbering, persistence, PDF, XML, voiding and uploads."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from xml.etree import ElementTree as ET

import pytest
from sqlalchemy import select

from app.domain import Carrito, EstadoVenta, Factura
from app.services import ServicioVentas
from app.services.almacenamiento import ResultadoAlmacenamiento
from app.services.dto import LineaVentaVista, VentaVista
from app.services.factura_pdf import generar_pdf
from app.services.factura_xml import generar_xml
from app.services.facturacion import ServicioFacturacion
from config import Config

IVA = Decimal("0")


def _config(tmp_path, **overrides):
    base = dict(
        database_url="sqlite:///:memory:",
        facturas_dir=tmp_path / "facturas",
        panaderia_nombre="Panadería Espiga",
        panaderia_nit="900123456-7",
        panaderia_telefono="3001234567",
        factura_prefijo="FE",
        factura_iva_porcentaje=IVA,
    )
    base.update(overrides)
    return Config(**base)


def _carrito(producto_id, cantidad):
    carrito = Carrito()
    carrito.agregar(producto_id, cantidad=cantidad)
    return carrito


def _venta_de_prueba(lineas=2, estado=EstadoVenta.COMPLETADA) -> VentaVista:
    detalle = tuple(
        LineaVentaVista(
            producto_id=i + 1,
            nombre=f"Producto {i + 1}",
            cantidad=1,
            precio_unitario=Decimal("1000.00"),
            subtotal=Decimal("1000.00"),
        )
        for i in range(lineas)
    )
    return VentaVista(
        id=99,
        fecha=datetime(2026, 12, 11, 15, 30, 0),
        estado=estado.value,
        metodo_pago="EFECTIVO",
        total=Decimal("1000.00") * lineas,
        monto_recibido=Decimal("5000.00"),
        cambio=Decimal("5000.00") - Decimal("1000.00") * lineas,
        usuario_id=1,
        vendedor="Administrador",
        lineas=detalle,
    )


class _AlmacenamientoFalso:
    def __init__(self, *, url="https://res.cloudinary.com/demo/raw/upload/factura", error=None):
        self.url = url
        self.error = error
        self.llamadas = []

    def guardar(self, local_path, *, carpeta, tipo):
        self.llamadas.append((str(local_path), carpeta, tipo))
        return ResultadoAlmacenamiento(
            ruta_local=local_path,
            url_remota=None if self.error else self.url,
            error=self.error,
        )


def test_numeracion_consecutiva_por_prefijo(db, admin, negocio, tmp_path):
    config = _config(tmp_path)
    with db.session() as session:
        servicio = ServicioVentas(session, config=config)
        primera = servicio.registrar(
            _carrito(negocio.producto_id, 1),
            monto_recibido=Decimal("2000.00"),
            usuario_id=admin.id,
        )
        segunda = servicio.registrar(
            _carrito(negocio.producto_id, 1),
            monto_recibido=Decimal("2000.00"),
            usuario_id=admin.id,
        )
        facturas = session.scalars(select(Factura).order_by(Factura.numero)).all()
        assert [f.numero for f in facturas] == [1, 2]
        assert {f.prefijo for f in facturas} == {"FE"}
        assert {f.venta_id for f in facturas} == {primera.id, segunda.id}


def test_genera_factura_al_registrar_venta(db, admin, negocio, tmp_path):
    config = _config(tmp_path)
    with db.session() as session:
        venta = ServicioVentas(session, config=config).registrar(
            _carrito(negocio.producto_id, 2),
            monto_recibido=Decimal("3000.00"),
            usuario_id=admin.id,
        )
        factura = session.scalar(select(Factura).where(Factura.venta_id == venta.id))

    assert factura is not None
    assert factura.numero_completo == "FE-000001"
    assert factura.pdf_path.endswith("FE-000001.pdf") or "/FE-000001.pdf" in factura.pdf_path
    assert factura.xml_path.endswith("FE-000001.xml") or "/FE-000001.xml" in factura.xml_path
    with open(factura.pdf_path, "rb") as archivo:
        assert archivo.read(4) == b"%PDF"
    assert factura.pdf_url is None and factura.xml_url is None


def test_venta_sobrevive_a_fallo_de_generacion(db, admin, negocio, tmp_path):
    bloqueo = tmp_path / "no-es-carpeta"
    bloqueo.write_text("x", encoding="utf-8")
    config = _config(tmp_path, facturas_dir=bloqueo)

    with db.session() as session:
        servicio = ServicioVentas(session, config=config)
        venta = servicio.registrar(
            _carrito(negocio.producto_id, 1),
            monto_recibido=Decimal("2000.00"),
            usuario_id=admin.id,
        )
        assert servicio.ultimo_error_factura
        assert session.get(Factura, 1) is None

    with db.session() as session:
        assert session.scalars(select(Factura)).all() == []
    assert venta.id > 0


def test_pdf_muchas_lineas_es_valido(tmp_path):
    config = _config(tmp_path)
    venta = _venta_de_prueba(lineas=80)
    destino = tmp_path / "muchas.pdf"

    generar_pdf(destino, venta, config, numero=7, prefijo="FE")

    datos = destino.read_bytes()
    assert datos.startswith(b"%PDF")
    assert len(datos) > 2000
    assert datos.count(b"/Type /Page") >= 2


def test_xml_ubl_requerido_y_totales(tmp_path):
    config = _config(tmp_path)
    venta = _venta_de_prueba(lineas=3)
    destino = tmp_path / "factura.xml"

    generar_xml(destino, venta, config, numero=4, prefijo="FE")

    ns = {
        "inv": "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2",
        "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
        "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
    }
    raiz = ET.parse(destino).getroot()
    assert raiz.tag == f"{{{ns['inv']}}}Invoice"
    assert raiz.findtext("cbc:UBLVersionID", namespaces=ns) == "UBL 2.1"
    assert raiz.findtext("cbc:ID", namespaces=ns) == "FE-000004"
    assert raiz.findtext("cbc:InvoiceTypeCode", namespaces=ns) == "01"
    assert raiz.findtext("cbc:DocumentCurrencyCode", namespaces=ns) == "COP"
    assert raiz.findtext("cac:AccountingSupplierParty/cac:Party/cac:PartyTaxScheme/cbc:CompanyID", namespaces=ns) == "900123456-7"
    assert raiz.findtext("cac:AccountingCustomerParty/cac:Party/cac:PartyTaxScheme/cbc:CompanyID", namespaces=ns) == "222222222222"
    assert raiz.find("cac:TaxTotal", ns) is not None
    total = raiz.find("cac:LegalMonetaryTotal", ns)
    assert total is not None
    assert Decimal(total.findtext("cbc:PayableAmount", namespaces=ns)) == venta.total
    lineas = raiz.findall("cac:InvoiceLine", ns)
    assert len(lineas) == 3
    assert Decimal(lineas[0].findtext("cbc:LineExtensionAmount", namespaces=ns)) == Decimal("1000.00")


def test_venta_anulada_marca_anulada_en_pdf(db, admin, negocio, tmp_path):
    config = _config(tmp_path)
    with db.session() as session:
        venta = ServicioVentas(session, config=config).registrar(
            _carrito(negocio.producto_id, 1),
            monto_recibido=Decimal("2000.00"),
            usuario_id=admin.id,
        )
        ServicioVentas(session, config=config).anular(venta.id, "Error de caja", usuario_id=admin.id)
        factura = session.scalar(select(Factura).where(Factura.venta_id == venta.id))

    with open(factura.pdf_path, "rb") as archivo:
        assert b"ANULADA" in archivo.read()


def test_upload_guarda_urls_con_almacenamiento_falso(db, admin, negocio, tmp_path):
    config = _config(tmp_path)
    almacenamiento = _AlmacenamientoFalso()
    with db.session() as session:
        venta = ServicioVentas(session, config=config, almacenamiento=almacenamiento).registrar(
            _carrito(negocio.producto_id, 1),
            monto_recibido=Decimal("2000.00"),
            usuario_id=admin.id,
        )
        factura = session.scalar(select(Factura).where(Factura.venta_id == venta.id))

    assert factura.pdf_url == almacenamiento.url
    assert factura.xml_url == almacenamiento.url
    assert [c[1] for c in almacenamiento.llamadas] == ["facturas", "facturas"]
    assert [c[2] for c in almacenamiento.llamadas] == ["raw", "raw"]


def test_fallo_de_upload_no_borra_la_venta(db, admin, negocio, tmp_path):
    config = _config(tmp_path)
    almacenamiento = _AlmacenamientoFalso(error="No se pudo subir el archivo.")
    with db.session() as session:
        servicio = ServicioVentas(session, config=config, almacenamiento=almacenamiento)
        venta = servicio.registrar(
            _carrito(negocio.producto_id, 1),
            monto_recibido=Decimal("2000.00"),
            usuario_id=admin.id,
        )
        factura = session.scalar(select(Factura).where(Factura.venta_id == venta.id))
        assert servicio.ultimo_error_factura
        assert factura is not None
        assert factura.pdf_url is None


def test_obtener_factura_existente_no_duplica(db, admin, negocio, tmp_path):
    config = _config(tmp_path)
    with db.session() as session:
        venta = ServicioVentas(session, config=config).registrar(
            _carrito(negocio.producto_id, 1),
            monto_recibido=Decimal("2000.00"),
            usuario_id=admin.id,
        )
        facturacion = ServicioFacturacion(session, config=config)
        vista = facturacion.generar(venta)
        vista_otra_vez = facturacion.generar(venta)
        assert vista.numero == vista_otra_vez.numero == 1
        facturas = session.scalars(select(Factura)).all()
        assert len(facturas) == 1
