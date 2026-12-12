"""UBL 2.1 invoice XML (DIAN-style, without signature or CUFE)."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET

from app.services.dto import VentaVista

INV = "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
CAC = "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
CBC = "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"

ET.register_namespace("", INV)
ET.register_namespace("cac", CAC)
ET.register_namespace("cbc", CBC)

NOTA_SIN_VALIDEZ = (
    "Este documento es un comprobante interno de venta. No constituye una "
    "factura electrónica ni tiene validez legal ante la DIAN."
)
NIT_CONSUMIDOR_FINAL = "222222222222"


# [Funcional] Helpers puros: _etiqueta compone el nombre con namespace, _monto
# formatea el decimal y _desglose reparte impuestos, sin efectos secundarios.
def _etiqueta(ns: str, nombre: str) -> str:
    return f"{{{ns}}}{nombre}"


# [Funcional] Constructor de estilo funcional que añade un subelemento al árbol
# XML; muta el elemento recibido, así que no es una función pura.
def _agregar(padre: ET.Element, ns: str, nombre: str, texto: str | None = None, **atributos: str) -> ET.Element:
    elemento = ET.SubElement(padre, _etiqueta(ns, nombre), atributos)
    if texto is not None:
        elemento.text = texto
    return elemento


def _monto(valor: Decimal | int | str) -> str:
    return f"{Decimal(str(valor)):.2f}"


def _desglose(venta: VentaVista, porcentaje: Decimal) -> tuple[Decimal, Decimal, Decimal]:
    total = Decimal(venta.total)
    tasa = Decimal(porcentaje or 0)
    if tasa > 0:
        base = (total / (Decimal(1) + tasa / Decimal(100))).quantize(Decimal("0.01"))
        iva = (total - base).quantize(Decimal("0.01"))
    else:
        base = total.quantize(Decimal("0.01"))
        iva = Decimal("0.00")
    return base, iva, total


# [Funcional] Arma el árbol XML con llamadas a los helpers y escribe el archivo
# (efecto secundario); no es una función pura.
def generar_xml(
    destino: str | Path,
    venta: VentaVista,
    config,
    *,
    numero: int,
    prefijo: str | None = None,
) -> Path:
    """Write the invoice XML and return its path."""
    prefijo = prefijo or config.factura_prefijo or "FE"
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)

    base, iva, total = _desglose(venta, config.factura_iva_porcentaje)
    numero_completo = f"{prefijo}-{numero:06d}"

    raiz = ET.Element(_etiqueta(INV, "Invoice"))

    _agregar(raiz, CBC, "UBLVersionID", "UBL 2.1")
    _agregar(raiz, CBC, "CustomizationID", "10")
    _agregar(raiz, CBC, "ProfileID", "DIAN 2.1")
    _agregar(raiz, CBC, "ID", numero_completo)
    _agregar(raiz, CBC, "IssueDate", venta.fecha.strftime("%Y-%m-%d"))
    _agregar(raiz, CBC, "IssueTime", venta.fecha.strftime("%H:%M:%S"))
    _agregar(raiz, CBC, "InvoiceTypeCode", "01")
    _agregar(raiz, CBC, "Note", NOTA_SIN_VALIDEZ)
    _agregar(raiz, CBC, "DocumentCurrencyCode", "COP")
    _agregar(raiz, CBC, "LineCountNumeric", str(len(venta.lineas)))

    # Supplier
    proveedor = _agregar(raiz, CAC, "AccountingSupplierParty")
    parte = _agregar(proveedor, CAC, "Party")
    _agregar(parte, CBC, "AdditionalAccountID", "1")
    nombre = _agregar(parte, CAC, "PartyName")
    _agregar(nombre, CBC, "Name", config.panaderia_nombre or "Espiga")
    regimen = _agregar(parte, CAC, "PartyTaxScheme")
    _agregar(regimen, CBC, "RegistrationName", config.panaderia_nombre or "Espiga")
    _agregar(regimen, CBC, "CompanyID", config.panaderia_nit or "")
    esquema = _agregar(regimen, CAC, "TaxScheme")
    _agregar(esquema, CBC, "ID", "01")
    _agregar(esquema, CBC, "Name", "IVA")
    legal = _agregar(parte, CAC, "PartyLegalEntity")
    _agregar(legal, CBC, "RegistrationName", config.panaderia_nombre or "Espiga")
    _agregar(legal, CBC, "CompanyID", config.panaderia_nit or "")
    if config.panaderia_telefono:
        contacto = _agregar(parte, CAC, "Contact")
        _agregar(contacto, CBC, "Telephone", config.panaderia_telefono)

    # Customer: final consumer
    cliente = _agregar(raiz, CAC, "AccountingCustomerParty")
    parte_cliente = _agregar(cliente, CAC, "Party")
    _agregar(parte_cliente, CBC, "AdditionalAccountID", "1")
    nombre_cliente = _agregar(parte_cliente, CAC, "PartyName")
    _agregar(nombre_cliente, CBC, "Name", "Consumidor final")
    regimen_cliente = _agregar(parte_cliente, CAC, "PartyTaxScheme")
    _agregar(regimen_cliente, CBC, "RegistrationName", "Consumidor final")
    _agregar(regimen_cliente, CBC, "CompanyID", NIT_CONSUMIDOR_FINAL)
    esquema_cliente = _agregar(regimen_cliente, CAC, "TaxScheme")
    _agregar(esquema_cliente, CBC, "ID", "01")
    _agregar(esquema_cliente, CBC, "Name", "IVA")
    legal_cliente = _agregar(parte_cliente, CAC, "PartyLegalEntity")
    _agregar(legal_cliente, CBC, "RegistrationName", "Consumidor final")
    _agregar(legal_cliente, CBC, "CompanyID", NIT_CONSUMIDOR_FINAL)

    # Taxes
    impuestos = _agregar(raiz, CAC, "TaxTotal")
    _agregar(impuestos, CBC, "TaxAmount", _monto(iva))
    subtotal_impuesto = _agregar(impuestos, CAC, "TaxSubtotal")
    _agregar(subtotal_impuesto, CBC, "TaxableAmount", _monto(base))
    _agregar(subtotal_impuesto, CBC, "TaxAmount", _monto(iva))
    categoria = _agregar(subtotal_impuesto, CAC, "TaxCategory")
    _agregar(categoria, CBC, "Percent", f"{Decimal(config.factura_iva_porcentaje or 0):.2f}")
    esquema_categoria = _agregar(categoria, CAC, "TaxScheme")
    _agregar(esquema_categoria, CBC, "ID", "01")
    _agregar(esquema_categoria, CBC, "Name", "IVA")

    # Monetary totals
    totales = _agregar(raiz, CAC, "LegalMonetaryTotal")
    _agregar(totales, CBC, "LineExtensionAmount", _monto(total))
    _agregar(totales, CBC, "TaxExclusiveAmount", _monto(base))
    _agregar(totales, CBC, "TaxInclusiveAmount", _monto(total))
    _agregar(totales, CBC, "PayableAmount", _monto(total))

    # Lines
    for indice, linea in enumerate(venta.lineas, start=1):
        renglon = _agregar(raiz, CAC, "InvoiceLine")
        _agregar(renglon, CBC, "ID", str(indice))
        _agregar(renglon, CBC, "InvoicedQuantity", str(linea.cantidad), unitCode="EA")
        _agregar(renglon, CBC, "LineExtensionAmount", _monto(linea.subtotal))
        articulo = _agregar(renglon, CAC, "Item")
        _agregar(articulo, CBC, "Description", linea.nombre)
        precio = _agregar(renglon, CAC, "Price")
        _agregar(precio, CBC, "PriceAmount", _monto(linea.precio_unitario))
        _agregar(precio, CBC, "BaseQuantity", "1")

    ET.ElementTree(raiz).write(destino, encoding="utf-8", xml_declaration=True)
    return destino
