"""Pure Pillow/animation tests for app.ui.effects (no display required)."""

from __future__ import annotations

from PIL import Image

from app.ui.effects import (
    area_suave,
    barra_redondeada,
    degradado,
    ease_out_expo,
    interpolar_suave,
    rect_redondeado,
    superficie_redondeada,
)


def _rgb(color: str) -> tuple[int, int, int]:
    return Image.new("RGBA", (1, 1), color).getpixel((0, 0))[:3]


def _luminance(pixel: tuple[int, int, int, int]) -> float:
    r, g, b = pixel[:3]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _mean_luminance(image: Image.Image, y0: int, y1: int) -> float:
    width = image.width
    total = 0.0
    count = 0
    for y in range(y0, y1):
        for x in range(width):
            total += _luminance(image.getpixel((x, y)))
            count += 1
    return total / count


def test_degradado_es_rgba_y_respeta_los_extremos():
    desde = "#B5651D"
    hasta = "#8C4A12"
    imagen = degradado(40, 60, desde, hasta)

    assert imagen.mode == "RGBA"
    assert imagen.size == (40, 60)
    assert imagen.getpixel((20, 0))[:3] == _rgb(desde)
    assert imagen.getpixel((20, 59))[:3] == _rgb(hasta)
    assert imagen.getpixel((20, 30))[3] == 255


def test_rect_redondeado_esquinas_transparentes_centro_opaco():
    imagen = rect_redondeado(80, 40, radio=12, color="#2E7D32")

    assert imagen.size == (80, 40)
    assert imagen.mode == "RGBA"
    # The extreme corners sit outside the rounded radius.
    assert imagen.getpixel((0, 0))[3] <= 8
    assert imagen.getpixel((79, 0))[3] <= 8
    assert imagen.getpixel((0, 39))[3] <= 8
    assert imagen.getpixel((79, 39))[3] <= 8
    # The center is fully opaque and keeps the requested color.
    centro = imagen.getpixel((40, 20))
    assert centro[3] == 255
    assert centro[:3] == _rgb("#2E7D32")


def test_superficie_tiene_sombra_debajo_mas_oscura_que_arriba():
    imagen = superficie_redondeada(120, 108, radio=16, relleno="#FFFFFF", sombra=True, margen=12)

    assert imagen.size == (120, 108)
    assert imagen.mode == "RGBA"
    assert imagen.getpixel((0, 0))[3] == 0

    # Composite over white so shadow darkness is observable.
    blanco = Image.new("RGBA", imagen.size, "#FFFFFF")
    compuesto = Image.alpha_composite(blanco, imagen)

    # The shadow is offset downward: the bottom margin band is darker than the
    # top margin band (both bands stay outside the opaque card).
    margen = 12
    arriba = _mean_luminance(compuesto, 0, margen)
    abajo = _mean_luminance(compuesto, imagen.height - margen, imagen.height)
    assert abajo < arriba - 1.0


def test_superficie_centro_opaco():
    imagen = superficie_redondeada(80, 60, radio=16, relleno="#FFFFFF", sombra=False, margen=0)
    assert imagen.getpixel((40, 30))[3] == 255


def test_barra_redondeada_esquinas_y_color():
    imagen = barra_redondeada(60, 12, radio=6, color="#B5651D")

    assert imagen.size == (60, 12)
    assert imagen.getpixel((0, 0))[3] <= 8
    centro = imagen.getpixel((30, 6))
    assert centro[3] == 255
    assert centro[:3] == _rgb("#B5651D")


def test_area_suave_dimensiones_y_relleno():
    imagen = area_suave(100, 50, [0, 10, 5, 20, 8], color="#B5651D", linea=2)

    assert imagen.size == (100, 50)
    assert imagen.mode == "RGBA"
    # Somewhere in the middle column there should be painted pixels.
    columna = [imagen.getpixel((50, y))[3] for y in range(imagen.height)]
    assert max(columna) > 0


def test_interpolar_suave_pasa_por_los_puntos():
    valores = [0.0, 10.0, 5.0, 20.0, 8.0]

    for indice, esperado in enumerate(valores):
        assert interpolar_suave(valores, float(indice)) == esperado

    # Between nodes the curve stays within the monotone interval (no overshoot).
    medio = interpolar_suave(valores, 0.5)
    assert 0.0 <= medio <= 10.0


def test_superficie_deja_margen_transparente_sin_recorte():
    imagen = superficie_redondeada(160, 120, radio=16, relleno="#FFFFFF", sombra=True, margen=10)

    # Every border pixel is fully transparent, so Tk never clips the blur into
    # a visible rectangle around the card.
    for x in range(imagen.width):
        assert imagen.getpixel((x, 0))[3] == 0
        assert imagen.getpixel((x, imagen.height - 1))[3] == 0
    for y in range(imagen.height):
        assert imagen.getpixel((0, y))[3] == 0
        assert imagen.getpixel((imagen.width - 1, y))[3] == 0


def test_bordes_antialiased_no_se_oscurecen_hacia_negro():
    """A pill over a light background must only blend fill<->background.

    Regression for B5/B2: compositing a rounded fill over transparent black
    darkened antialiased edge pixels, leaving a grey arc around pills and
    cards. Every resulting channel must stay between the fill and the
    background instead of dropping below both.
    """

    relleno = "#E4F5E6"  # light green pill
    fondo = "#FFFFFF"
    imagen = rect_redondeado(60, 24, radio=12, color=relleno)
    compuesto = Image.alpha_composite(
        Image.new("RGBA", imagen.size, fondo), imagen
    )

    relleno_rgb = _rgb(relleno)
    fondo_rgb = _rgb(fondo)
    for y in range(imagen.height):
        for x in range(imagen.width):
            pixel = compuesto.getpixel((x, y))
            for canal, (valor, minimo) in enumerate(
                zip(pixel, (min(a, b) for a, b in zip(relleno_rgb, fondo_rgb)))
            ):
                assert valor >= minimo - 1, (
                    f"canal {canal} en ({x}, {y}) = {valor} < {minimo}: "
                    "el borde se oscureció hacia negro"
                )


def test_ease_out_expo_extremos_y_monotonia():
    assert ease_out_expo(0.0) == 0.0
    assert ease_out_expo(1.0) == 1.0

    previo = -1.0
    for paso in range(0, 11):
        valor = ease_out_expo(paso / 10)
        assert valor >= previo
        previo = valor
    assert ease_out_expo(0.5) > 0.5
