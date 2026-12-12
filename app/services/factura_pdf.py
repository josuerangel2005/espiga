"""Invoice PDF rendering with ReportLab."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from reportlab.graphics.shapes import Drawing, Line, Rect
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.services.dto import VentaVista
from app.services.validacion import formatear_moneda

# Brand palette kept in sync with app/ui/theme.py without importing Tkinter.
ACCENT = colors.HexColor("#B5651D")
ACCENT_DARK = colors.HexColor("#8C4A12")
ACCENT_SOFT = colors.HexColor("#F3E2CE")
INK = colors.HexColor("#2B2118")
MUTED = colors.HexColor("#7A6A58")
BORDER = colors.HexColor("#E4D7C6")
SURFACE_ALT = colors.HexColor("#F4ECE0")
WARN = colors.HexColor("#C62828")

_TITULO = ParagraphStyle(
    "Titulo",
    fontName="Helvetica-Bold",
    fontSize=20,
    leading=24,
    textColor=ACCENT_DARK,
)
_SUBTITULO = ParagraphStyle(
    "Subtitulo",
    fontName="Helvetica",
    fontSize=9,
    leading=13,
    textColor=MUTED,
)
_NORMAL = ParagraphStyle(
    "Normal",
    fontName="Helvetica",
    fontSize=9,
    leading=13,
    textColor=INK,
)
_NORMAL_RIGHT = ParagraphStyle(
    "NormalRight",
    parent=_NORMAL,
    alignment=TA_RIGHT,
)
_NORMAL_CENTER = ParagraphStyle(
    "NormalCenter",
    parent=_NORMAL,
    alignment=TA_CENTER,
)
_BOLD = ParagraphStyle(
    "Bold",
    parent=_NORMAL,
    fontName="Helvetica-Bold",
)
_BOLD_RIGHT = ParagraphStyle(
    "BoldRight",
    parent=_BOLD,
    alignment=TA_RIGHT,
)
_CELDA = ParagraphStyle(
    "Celda",
    fontName="Helvetica",
    fontSize=8.5,
    leading=11,
    textColor=INK,
)
_CELDA_CENTRO = ParagraphStyle("CeldaCentro", parent=_CELDA, alignment=TA_CENTER)
_CELDA_DERECHA = ParagraphStyle("CeldaDerecha", parent=_CELDA, alignment=TA_RIGHT)
_ENCABEZADO = ParagraphStyle(
    "Encabezado",
    fontName="Helvetica-Bold",
    fontSize=8.5,
    leading=11,
    textColor=colors.white,
)
_ENCABEZADO_CENTRO = ParagraphStyle(
    "EncabezadoCentro", parent=_ENCABEZADO, alignment=TA_CENTER
)
_ENCABEZADO_DERECHA = ParagraphStyle(
    "EncabezadoDerecha", parent=_ENCABEZADO, alignment=TA_RIGHT
)
_NOTA = ParagraphStyle(
    "Nota",
    fontName="Helvetica-Oblique",
    fontSize=7.5,
    leading=10,
    textColor=MUTED,
)


# [Funcional] Helpers puros de render: _texto escapa el texto para el mini-HTML
# de ReportLab y _desglose reparte base/IVA/total, sin efectos secundarios.
def _texto(valor: str) -> str:
    """Escape a value for ReportLab's mini-HTML paragraphs."""
    return (
        str(valor)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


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


# [Funcional] Construye la marca como gráfico vectorial combinando piezas; es de
# estilo funcional (composición) aunque crea objetos ReportLab.
def _marca_logo(tamano: float = 17 * mm) -> Drawing:
    """Draw the brand mark: a rounded accent square with a white wheat sprig.

    Rendered as vector graphics so the invoice never depends on a raster asset
    (the previous ``apple-icon.png`` showed a black square with a white glyph).
    """
    dibujo = Drawing(tamano, tamano)
    radio = tamano * 0.26
    dibujo.add(
        Rect(
            0,
            0,
            tamano,
            tamano,
            rx=radio,
            ry=radio,
            fillColor=ACCENT,
            strokeColor=ACCENT_DARK,
            strokeWidth=0.6,
        )
    )
    grosor = tamano * 0.055

    def trazo(x1: float, y1: float, x2: float, y2: float) -> None:
        linea = Line(
            x1 * tamano,
            y1 * tamano,
            x2 * tamano,
            y2 * tamano,
            strokeColor=colors.white,
            strokeWidth=grosor,
        )
        linea.strokeLineCap = 1  # round caps for a soft, organic sprig
        dibujo.add(linea)

    # Stem and top grain.
    trazo(0.5, 0.14, 0.5, 0.80)
    # Paired grains angled upward, like an espiga.
    for base in (0.24, 0.35, 0.46):
        trazo(0.5, base, 0.31, base + 0.09)
        trazo(0.5, base, 0.69, base + 0.09)
    return dibujo


def _encabezado(venta: VentaVista, config, numero: int, prefijo: str) -> Table:
    marca = [
        Paragraph(_texto(config.panaderia_nombre or "Espiga"), _TITULO),
        Paragraph("Panadería artesanal", _SUBTITULO),
    ]
    logo = _marca_logo()
    izquierda = Table([[logo, marca]], colWidths=[20 * mm, 55 * mm])
    izquierda.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )

    numero_completo = f"{prefijo}-{numero:06d}"
    meta = Table(
        [
            [Paragraph("FACTURA DE VENTA", _BOLD_RIGHT)],
            [Paragraph(f"N.º {_texto(numero_completo)}", _NORMAL_RIGHT)],
            [Paragraph(venta.fecha.strftime("%d/%m/%Y %H:%M"), _NORMAL_RIGHT)],
            [Paragraph(f"Vendedor: {_texto(venta.vendedor)}", _NORMAL_RIGHT)],
            [Paragraph(f"Pago: {_texto(venta.metodo_pago)}", _NORMAL_RIGHT)],
        ],
        colWidths=[62 * mm],
    )
    meta.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), ACCENT_SOFT),
                ("BOX", (0, 0), (-1, -1), 0.6, ACCENT),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )

    tabla = Table([[izquierda, meta]], colWidths=[112 * mm, 62 * mm])
    tabla.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return tabla


def _emisor(config) -> Table:
    lineas = [Paragraph(f"<b>{_texto(config.panaderia_nombre or 'Espiga')}</b>", _NORMAL)]
    if config.panaderia_nit:
        lineas.append(Paragraph(f"NIT: {_texto(config.panaderia_nit)}", _NORMAL))
    if config.direccion:
        lineas.append(Paragraph(_texto(config.direccion), _NORMAL))
    if config.panaderia_telefono:
        lineas.append(Paragraph(f"Tel.: {_texto(config.panaderia_telefono)}", _NORMAL))

    cliente = [
        Paragraph("<b>Cliente</b>", _NORMAL),
        Paragraph("Consumidor final", _NORMAL),
        Paragraph("NIT/CC: 222222222222", _NORMAL),
    ]
    tabla = Table([[lineas, cliente]], colWidths=[87 * mm, 87 * mm])
    tabla.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 0), (0, 0), SURFACE_ALT),
                ("BOX", (0, 0), (0, 0), 0.5, BORDER),
                ("BOX", (1, 0), (1, 0), 0.5, BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return tabla


def _tabla_items(venta: VentaVista) -> Table:
    filas: list[list] = [
        [
            Paragraph("Producto", _ENCABEZADO),
            Paragraph("Cant.", _ENCABEZADO_CENTRO),
            Paragraph("Precio", _ENCABEZADO_DERECHA),
            Paragraph("Subtotal", _ENCABEZADO_DERECHA),
        ]
    ]
    for linea in venta.lineas:
        filas.append(
            [
                Paragraph(_texto(linea.nombre), _CELDA),
                Paragraph(str(linea.cantidad), _CELDA_CENTRO),
                Paragraph(formatear_moneda(linea.precio_unitario), _CELDA_DERECHA),
                Paragraph(formatear_moneda(linea.subtotal), _CELDA_DERECHA),
            ]
        )

    tabla = Table(filas, colWidths=[94 * mm, 18 * mm, 30 * mm, 32 * mm], repeatRows=1)
    estilo = [
        ("BACKGROUND", (0, 0), (-1, 0), ACCENT),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]
    for indice in range(1, len(filas)):
        if indice % 2 == 0:
            estilo.append(("BACKGROUND", (0, indice), (-1, indice), SURFACE_ALT))
    tabla.setStyle(TableStyle(estilo))
    return tabla


def _totales(venta: VentaVista, config) -> Table:
    base, iva, total = _desglose(venta, config.factura_iva_porcentaje)
    filas = [
        [Paragraph("Subtotal", _NORMAL), Paragraph(formatear_moneda(base), _NORMAL_RIGHT)],
        [Paragraph("IVA", _NORMAL), Paragraph(formatear_moneda(iva), _NORMAL_RIGHT)],
        [Paragraph("Total", _BOLD), Paragraph(formatear_moneda(total), _BOLD_RIGHT)],
        [Paragraph("Recibido", _NORMAL), Paragraph(formatear_moneda(venta.monto_recibido), _NORMAL_RIGHT)],
        [Paragraph("Cambio", _NORMAL), Paragraph(formatear_moneda(venta.cambio), _NORMAL_RIGHT)],
    ]
    tabla = Table(filas, colWidths=[34 * mm, 42 * mm])
    # Align the right edge of the totals with the right edge of the item table,
    # which spans the full content frame.
    tabla.hAlign = "RIGHT"
    tabla.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 2), (-1, 2), ACCENT_SOFT),
                ("LINEABOVE", (0, 2), (-1, 2), 0.8, ACCENT),
                ("LINEBELOW", (0, 4), (-1, 4), 0.6, BORDER),
            ]
        )
    )
    return tabla


def _pie(canvas, doc, venta: VentaVista, config) -> None:
    ancho, _ = A4

    if venta.estado == "ANULADA":
        canvas.saveState()
        canvas.setFont("Helvetica-Bold", 86)
        canvas.setFillColor(colors.Color(0.78, 0.16, 0.16, alpha=0.15))
        canvas.translate(ancho / 2, A4[1] / 2)
        canvas.rotate(35)
        canvas.drawCentredString(0, 0, "ANULADA")
        canvas.restoreState()

    canvas.saveState()
    canvas.setStrokeColor(BORDER)
    canvas.setLineWidth(0.5)
    canvas.line(18 * mm, 16 * mm, ancho - 18 * mm, 16 * mm)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(18 * mm, 11 * mm, f"{config.panaderia_nombre or 'Espiga'} · Comprobante interno")
    canvas.drawRightString(ancho - 18 * mm, 11 * mm, f"Página {doc.page}")
    canvas.restoreState()


# [Funcional] Compone la historia de la factura llamando a los constructores y
# escribe el PDF (efecto secundario), así que no es una función pura.
def generar_pdf(
    destino: str | Path,
    venta: VentaVista,
    config,
    *,
    numero: int,
    prefijo: str | None = None,
) -> Path:
    """Render the invoice PDF for a sale and return its path."""
    prefijo = prefijo or config.factura_prefijo or "FE"
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(destino),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=22 * mm,
        title=f"Factura {prefijo}-{numero:06d}",
        author=config.panaderia_nombre or "Espiga",
        subject="Comprobante de venta",
        pageCompression=0,
    )

    historia = [
        _encabezado(venta, config, numero, prefijo),
        Spacer(1, 6 * mm),
        _emisor(config),
        Spacer(1, 5 * mm),
        _tabla_items(venta),
        Spacer(1, 4 * mm),
        _totales(venta, config),
        Spacer(1, 7 * mm),
        HRFlowable(width="100%", thickness=0.5, color=BORDER, spaceAfter=3 * mm),
        Paragraph(
            "Este documento es un comprobante interno de venta. No constituye una "
            "factura electrónica ni tiene validez legal ante la DIAN.",
            _NOTA,
        ),
        Spacer(1, 2 * mm),
        Paragraph("¡Gracias por su compra!", _NOTA),
    ]

    if venta.estado == "ANULADA":
        historia.insert(
            0,
            Paragraph(
                '<font color="#C62828"><b>FACTURA ANULADA</b></font>',
                ParagraphStyle("Anulada", parent=_BOLD, alignment=TA_CENTER, fontSize=13),
            ),
        )
        historia.insert(1, Spacer(1, 3 * mm))

    doc.build(
        historia,
        onFirstPage=lambda canvas, doc: _pie(canvas, doc, venta, config),
        onLaterPages=lambda canvas, doc: _pie(canvas, doc, venta, config),
    )
    return destino
