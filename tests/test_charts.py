"""Display-free tests for chart scales and auto-fitting text helpers."""

from __future__ import annotations

import pytest

from app.ui.charts import _dinero_compacto, escala_dinero
from app.ui.effects import elegir_tamano_ajustado


def _etiquetas(valores: tuple[float, ...]) -> list[str]:
    return [_dinero_compacto(valor) for valor in valores]


def test_escala_vacia_es_sensata() -> None:
    valores = escala_dinero(0)

    assert valores[0] == pytest.approx(0)
    assert valores[-1] == pytest.approx(1_000)
    assert _etiquetas(valores)[0] == "$ 0"
    assert _etiquetas(valores)[-1] == "$ 1.000"


@pytest.mark.parametrize(
    "maximo",
    [0.25, 0.5, 1, 1.2, 3, 7, 12, 99, 250, 999, 1_000, 1_234, 4_999.5, 1_000_000],
)
def test_escala_etiquetas_distintas(maximo: float) -> None:
    valores = escala_dinero(maximo)
    etiquetas = _etiquetas(valores)

    assert len(etiquetas) == len(set(etiquetas)), etiquetas
    assert all(b > a for a, b in zip(valores, valores[1:])), valores
    assert valores[-1] >= maximo


def test_escala_crece_con_el_maximo() -> None:
    assert escala_dinero(2_000)[-1] > escala_dinero(20)[-1]
    assert escala_dinero(0)[-1] == 1_000


def test_ajuste_limita_por_ancho() -> None:
    tamano = elegir_tamano_ajustado(
        ancho_disponible=220,
        alto_disponible=10_000,
        medir_ancho=lambda tamano: tamano * 10,
        alto_linea=lambda tamano: tamano,
    )

    assert tamano == 22


def test_ajuste_limita_por_alto() -> None:
    tamano = elegir_tamano_ajustado(
        ancho_disponible=10_000,
        alto_disponible=40,
        medir_ancho=lambda tamano: tamano,
        alto_linea=lambda tamano: tamano * 2,
    )

    assert tamano == 20


def test_ajuste_respeta_maximo_y_minimo() -> None:
    holgado = elegir_tamano_ajustado(
        ancho_disponible=10_000,
        alto_disponible=10_000,
        medir_ancho=lambda tamano: tamano,
        alto_linea=lambda tamano: tamano,
    )
    ahogado = elegir_tamano_ajustado(
        ancho_disponible=1,
        alto_disponible=1,
        medir_ancho=lambda tamano: tamano,
        alto_linea=lambda tamano: tamano,
    )

    assert holgado == 34
    assert ahogado == 12
