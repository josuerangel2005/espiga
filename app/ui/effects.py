"""Pure Pillow image builders and animation helpers for the dashboard.

This module is deliberately display-free: it never imports tkinter. Every
function returns an ``PIL.Image.Image`` (RGBA) or a plain number, so it can be
unit-tested without a display and reused by the OOP widgets in ``surfaces`` and
``charts``.

The palette values are passed in by callers (or default to the literals used by
``theme``); keeping them as plain strings avoids importing the tkinter-backed
theme module here.
"""

from __future__ import annotations

import math
from math import ceil
from pathlib import Path
from typing import Callable, Iterable, Sequence

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from .motion import ease_out_expo

__all__ = [
    "degradado",
    "rect_redondeado",
    "superficie_redondeada",
    "superficie_degradada",
    "barra_redondeada",
    "area_suave",
    "interpolar_suave",
    "miniatura",
    "ease_out_expo",
    "elegir_tamano_ajustado",
]


# [Funcional] Casi todo el módulo son funciones puras: reciben datos y devuelven
# una imagen PIL o un número, sin importar Tkinter, así que se prueban sin
# pantalla. La excepción es miniatura(), que lee un archivo del disco.
def elegir_tamano_ajustado(
    *,
    ancho_disponible: float,
    alto_disponible: float,
    medir_ancho: Callable[[int], float],
    alto_linea: Callable[[int], float],
    maximo: int = 34,
    minimo: int = 12,
) -> int:
    """Largest font size whose line fits both the width and the height.

    The callbacks keep this helper display-free so the fit policy (including
    the DPI-inflated line height on Windows) can be tested without Tk.
    """

    for tamano in range(int(maximo), int(minimo) - 1, -1):
        if (
            medir_ancho(tamano) <= ancho_disponible
            and alto_linea(tamano) <= alto_disponible
        ):
            return tamano
    return int(minimo)

# Neutral defaults mirroring theme.py literals (kept as strings on purpose).
_INK = "#2B2118"
_ACCENT = "#B5651D"
_ACCENT_DARK = "#8C4A12"
_ACCENT_SOFT = "#F3E2CE"
_SURFACE = "#FFFFFF"


def _rgba(color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    """Parse ``#RRGGBB`` (or ``#RGB``) into an RGBA tuple."""

    texto = color.lstrip("#")
    if len(texto) == 3:
        texto = "".join(c * 2 for c in texto)
    if len(texto) != 6:
        raise ValueError(f"Color no válido: {color!r}")
    r = int(texto[0:2], 16)
    g = int(texto[2:4], 16)
    b = int(texto[4:6], 16)
    return (r, g, b, alpha)


def _rgb(color: str) -> tuple[int, int, int, int]:
    return _rgba(color, 255)


def _lerp(
    a: tuple[int, int, int, int],
    b: tuple[int, int, int, int],
    t: float,
) -> tuple[int, int, int, int]:
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    return (
        int(round(a[0] + (b[0] - a[0]) * t)),
        int(round(a[1] + (b[1] - a[1]) * t)),
        int(round(a[2] + (b[2] - a[2]) * t)),
        int(round(a[3] + (b[3] - a[3]) * t)),
    )


def _mask_redondeada(ancho: int, alto: int, radio: int, *, escala: int = 3) -> Image.Image:
    """Anti-aliased rounded-rectangle alpha mask (``L``)."""

    ancho = max(1, int(ancho))
    alto = max(1, int(alto))
    grande_w = ancho * escala
    grande_h = alto * escala
    mascara = Image.new("L", (grande_w, grande_h), 0)
    dibujo = ImageDraw.Draw(mascara)
    r = max(0, min(int(radio) * escala, grande_w // 2, grande_h // 2))
    dibujo.rounded_rectangle(
        (0, 0, grande_w - 1, grande_h - 1),
        radius=r,
        fill=255,
    )
    return mascara.resize((ancho, alto), Image.LANCZOS)


def degradado(
    ancho: int,
    alto: int,
    desde: str,
    hasta: str,
    *,
    diagonal: bool = False,
) -> Image.Image:
    """Linear gradient between two colors, RGBA, endpoints exact."""

    ancho = max(1, int(ancho))
    alto = max(1, int(alto))
    c0 = _rgba(desde)
    c1 = _rgba(hasta)
    if not diagonal:
        columna = Image.new("RGBA", (1, alto))
        pixeles = columna.load()
        for y in range(alto):
            t = y / (alto - 1) if alto > 1 else 0.0
            pixeles[0, y] = _lerp(c0, c1, t)
        return columna.resize((ancho, alto), Image.NEAREST)

    imagen = Image.new("RGBA", (ancho, alto))
    pixeles = imagen.load()
    denominador = max(1, (ancho - 1) + (alto - 1))
    for y in range(alto):
        for x in range(ancho):
            t = (x + y) / denominador
            pixeles[x, y] = _lerp(c0, c1, t)
    return imagen


def rect_redondeado(
    ancho: int,
    alto: int,
    *,
    radio: int,
    color: str,
) -> Image.Image:
    """Filled rounded rectangle with transparent corners."""

    ancho = max(1, int(ancho))
    alto = max(1, int(alto))
    mascara = _mask_redondeada(ancho, alto, radio)
    imagen = Image.new("RGBA", (ancho, alto), _rgba(color))
    imagen.putalpha(mascara)
    return imagen


def _sombra(
    ancho: int,
    alto: int,
    mascara: Image.Image,
    posicion: tuple[int, int],
    *,
    tinte: str,
    desplazamiento: int,
    blur: float,
    intensidad: float = 0.45,
) -> Image.Image:
    """Build a tinted, offset, blurred shadow layer the size of the canvas."""

    silueta = Image.new("L", (ancho, alto), 0)
    silueta.paste(mascara, (posicion[0], posicion[1] + desplazamiento))
    silueta = silueta.filter(ImageFilter.GaussianBlur(radius=blur))
    alfa = silueta.point(lambda a: int(a * intensidad))
    capa = Image.new("RGBA", (ancho, alto), _rgb(tinte))
    capa.putalpha(alfa)
    return capa


def _sombra_dos_capas(
    ancho: int,
    alto: int,
    mascara: Image.Image,
    posicion: tuple[int, int],
    *,
    margen: int,
    tinte: str,
) -> list[Image.Image]:
    """Two tinted shadow layers (wide soft + tight ambient).

    Offsets and blur are derived from the available ``margen`` so the blurred
    silhouette always fades to zero before the image edge; otherwise Tk clips
    the blur into a visible rectangle around every card.
    """

    capas: list[Image.Image] = []
    ambiente = 1
    blur_ambiente = max(0.8, (margen - 1 - ambiente) / 6.0)
    capas.append(
        _sombra(
            ancho,
            alto,
            mascara,
            posicion,
            tinte=tinte,
            desplazamiento=ambiente,
            blur=blur_ambiente,
            intensidad=0.06,
        )
    )
    suave = max(2, int(round(margen * 0.3)))
    blur_suave = max(1.0, (margen - 1 - suave) / 3.0)
    capas.append(
        _sombra(
            ancho,
            alto,
            mascara,
            posicion,
            tinte=tinte,
            desplazamiento=suave,
            blur=blur_suave,
            intensidad=0.10,
        )
    )
    return capas


def superficie_redondeada(
    ancho: int,
    alto: int,
    *,
    radio: int = 16,
    relleno: str = _SURFACE,
    sombra: bool = True,
    margen: int = 6,
    tinte: str = _INK,
) -> Image.Image:
    """Rounded card with a soft tinted drop shadow.

    The returned image is exactly ``(ancho, alto)`` with transparent margins;
    the card itself is inset by ``margen`` so the shadow can bleed out.
    """

    ancho = max(1, int(ancho))
    alto = max(1, int(alto))
    margen = max(0, int(margen))

    if not sombra or margen == 0:
        recorte = 0 if not sombra else margen
        recorte = max(0, recorte)
        ancho_tarjeta = ancho - 2 * recorte
        alto_tarjeta = alto - 2 * recorte
        if ancho_tarjeta <= 0 or alto_tarjeta <= 0:
            return rect_redondeado(ancho, alto, radio=radio, color=relleno)
        lienzo = Image.new("RGBA", (ancho, alto), (0, 0, 0, 0))
        tarjeta = rect_redondeado(ancho_tarjeta, alto_tarjeta, radio=radio, color=relleno)
        lienzo.alpha_composite(tarjeta, (recorte, recorte))
        return lienzo

    x = margen
    y = margen
    ancho_tarjeta = ancho - 2 * margen
    alto_tarjeta = alto - 2 * margen
    if ancho_tarjeta <= 0 or alto_tarjeta <= 0:
        return rect_redondeado(ancho, alto, radio=radio, color=relleno)

    mascara = _mask_redondeada(ancho_tarjeta, alto_tarjeta, radio)
    lienzo = Image.new("RGBA", (ancho, alto), (0, 0, 0, 0))

    for capa in _sombra_dos_capas(
        ancho, alto, mascara, (x, y), margen=margen, tinte=tinte
    ):
        lienzo.alpha_composite(capa)

    tarjeta = rect_redondeado(ancho_tarjeta, alto_tarjeta, radio=radio, color=relleno)
    lienzo.alpha_composite(tarjeta, (x, y))
    return lienzo


def superficie_degradada(
    ancho: int,
    alto: int,
    *,
    desde: str = _ACCENT,
    hasta: str = _ACCENT_DARK,
    radio: int = 16,
    sombra: bool = True,
    margen: int = 6,
    tinte: str = _INK,
    diagonal: bool = True,
) -> Image.Image:
    """Rounded card filled with a gradient and a soft tinted shadow."""

    ancho = max(1, int(ancho))
    alto = max(1, int(alto))
    margen = max(0, int(margen)) if sombra else 0

    ancho_tarjeta = ancho - 2 * margen
    alto_tarjeta = alto - 2 * margen
    if ancho_tarjeta <= 0 or alto_tarjeta <= 0:
        ancho_tarjeta, alto_tarjeta = ancho, alto
        margen = 0

    relleno = degradado(ancho_tarjeta, alto_tarjeta, desde, hasta, diagonal=diagonal)
    mascara = _mask_redondeada(ancho_tarjeta, alto_tarjeta, radio)
    tarjeta = relleno.copy()
    tarjeta.putalpha(mascara)

    lienzo = Image.new("RGBA", (ancho, alto), (0, 0, 0, 0))
    if sombra and margen > 0:
        for capa in _sombra_dos_capas(
            ancho, alto, mascara, (margen, margen), margen=margen, tinte=tinte
        ):
            lienzo.alpha_composite(capa)
    lienzo.alpha_composite(tarjeta, (margen, margen))
    return lienzo


def barra_redondeada(
    ancho: int,
    alto: int,
    *,
    radio: int,
    color: str,
) -> Image.Image:
    """A single rounded, anti-aliased bar (transparent corners)."""

    return rect_redondeado(ancho, alto, radio=radio, color=color)


def _pendientes_monotonas(valores: Sequence[float]) -> list[float]:
    """Fritsch–Carlson tangents that keep a monotone cubic interpolation."""

    v = [float(x) for x in valores]
    n = len(v)
    if n <= 1:
        return [0.0] * n
    if n == 2:
        return [v[1] - v[0], v[1] - v[0]]

    diferencias = [v[i + 1] - v[i] for i in range(n - 1)]
    tangentes = [0.0] * n
    tangentes[0] = diferencias[0]
    tangentes[-1] = diferencias[-1]
    for i in range(1, n - 1):
        if diferencias[i - 1] * diferencias[i] <= 0:
            tangentes[i] = 0.0
        else:
            tangentes[i] = (diferencias[i - 1] + diferencias[i]) / 2

    for i in range(n - 1):
        if diferencias[i] == 0:
            tangentes[i] = 0.0
            tangentes[i + 1] = 0.0
            continue
        a = tangentes[i] / diferencias[i]
        b = tangentes[i + 1] / diferencias[i]
        s = a * a + b * b
        if s > 9:
            tau = 3 / math.sqrt(s)
            tangentes[i] = tau * a * diferencias[i]
            tangentes[i + 1] = tau * b * diferencias[i]
    return tangentes


def interpolar_suave(
    valores: Sequence[float] | Iterable[float], t: float
) -> float:
    """Monotone cubic interpolation through ``valores`` (node ``i`` at ``t=i``).

    Returns exactly ``valores[i]`` for integer ``t`` so the rendered curve
    passes through every data point, while staying smooth between them.
    """

    v = [float(x) for x in valores]
    n = len(v)
    if n == 0:
        return 0.0
    if n == 1:
        return v[0]

    t = max(0.0, min(float(n - 1), float(t)))
    i = int(math.floor(t))
    if i >= n - 1:
        i = n - 2
    f = t - i
    m = _pendientes_monotonas(v)

    f2 = f * f
    f3 = f2 * f
    h00 = 2 * f3 - 3 * f2 + 1
    h10 = f3 - 2 * f2 + f
    h01 = -2 * f3 + 3 * f2
    h11 = f3 - f2
    return (
        h00 * v[i]
        + h10 * m[i]
        + h01 * v[i + 1]
        + h11 * m[i + 1]
    )


def area_suave(
    ancho: int,
    alto: int,
    valores: Sequence[float] | Iterable[float],
    *,
    color: str = _ACCENT,
    linea: int = 2,
    maximo: float | None = None,
) -> Image.Image:
    """Smooth area chart: a thick line over a gradient fill (accent→transparent).

    The curve is a monotone cubic interpolation of the points (it passes
    through each one) rendered at 3× and downsampled with LANCZOS, so it never
    looks like a jagged polyline. ``maximo`` pins the vertical scale (so
    callers can align the curve with fixed guide labels).
    """

    ancho = max(1, int(ancho))
    alto = max(1, int(alto))
    lista = [float(v) for v in valores]
    if not lista:
        lista = [0.0]
    if len(lista) == 1:
        lista = [lista[0], lista[0]]

    if maximo is None:
        maximo = max(max(lista), 1e-9)
    else:
        maximo = max(float(maximo), 1e-9)

    escala = 3
    ancho_ss = ancho * escala
    alto_ss = alto * escala
    margen_sup = max(1, int(linea) + 2)
    base_y = alto_ss - 1
    tope_y = margen_sup * escala

    n = len(lista)
    tangentes = _pendientes_monotonas(lista)
    puntos: list[tuple[float, float]] = []
    for x in range(ancho_ss):
        t = (x / (ancho_ss - 1)) * (n - 1) if ancho_ss > 1 else 0.0
        i = int(math.floor(t))
        if i >= n - 1:
            i = n - 2
        f = t - i
        f2 = f * f
        f3 = f2 * f
        v = (
            (2 * f3 - 3 * f2 + 1) * lista[i]
            + (f3 - 2 * f2 + f) * tangentes[i]
            + (-2 * f3 + 3 * f2) * lista[i + 1]
            + (f3 - f2) * tangentes[i + 1]
        )
        proporcion = max(v, 0.0) / maximo
        if proporcion > 1.0:
            proporcion = 1.0
        y = tope_y + (1 - proporcion) * (base_y - tope_y)
        puntos.append((float(x), float(y)))

    # Area fill: polygon mask under the curve, faded vertically.
    mascara = Image.new("L", (ancho_ss, alto_ss), 0)
    dibujo = ImageDraw.Draw(mascara)
    poligono = (
        [(0, base_y)]
        + [(int(x), int(y)) for x, y in puntos]
        + [(ancho_ss - 1, base_y)]
    )
    dibujo.polygon(poligono, fill=255)

    columna_fade = Image.new("L", (1, alto_ss))
    fp = columna_fade.load()
    for y in range(alto_ss):
        fp[0, y] = int(210 * (1 - y / (alto_ss - 1))) if alto_ss > 1 else 210
    fade = columna_fade.resize((ancho_ss, alto_ss), Image.NEAREST)
    alfa = ImageChops.multiply(mascara, fade)

    grande = Image.new("RGBA", (ancho_ss, alto_ss), (0, 0, 0, 0))
    relleno = Image.new("RGBA", (ancho_ss, alto_ss), _rgba(color))
    relleno.putalpha(alfa)
    grande.alpha_composite(relleno)

    trazo = ImageDraw.Draw(grande)
    trazo.line(
        [(x, y) for x, y in puntos],
        fill=_rgba(color),
        width=max(1, int(linea) * escala),
        joint="curve",
    )
    return grande.resize((ancho, alto), Image.LANCZOS)


def miniatura(
    fuente: Path | str | None,
    size: tuple[int, int],
    *,
    radio: int = 8,
) -> Image.Image:
    """Rounded product thumbnail with a tinted placeholder fallback."""

    w = max(1, int(size[0]))
    h = max(1, int(size[1]))
    imagen: Image.Image | None = None
    if fuente is not None:
        ruta = Path(fuente)
        if ruta.exists() and ruta.suffix.lower() != ".svg":
            try:
                imagen = Image.open(ruta).convert("RGBA")
            except Exception:  # pragma: no cover - defensive around Pillow decoders
                imagen = None

    if imagen is None:
        return rect_redondeado(w, h, radio=radio, color=_ACCENT_SOFT)

    proporcion = max(w / imagen.width, h / imagen.height)
    nw = max(1, ceil(imagen.width * proporcion))
    nh = max(1, ceil(imagen.height * proporcion))
    imagen = imagen.resize((nw, nh), Image.LANCZOS)
    izquierda = (nw - w) // 2
    arriba = (nh - h) // 2
    imagen = imagen.crop((izquierda, arriba, izquierda + w, arriba + h))

    mascara = _mask_redondeada(w, h, radio)
    salida = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    salida.paste(imagen, (0, 0), mascara)
    return salida
