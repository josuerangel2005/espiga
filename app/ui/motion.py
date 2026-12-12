"""Small animation helpers built on Tk's ``after`` scheduler."""

from __future__ import annotations

import tkinter as tk
from typing import Callable


# [Funcional] Funciones puras de interpolación: convierten colores y tiempos y
# devuelven un valor nuevo sin tocar el estado de la aplicación.
def _canales(color: str) -> tuple[int, int, int]:
    valor = color.lstrip("#")
    if len(valor) == 3:
        valor = "".join(canal * 2 for canal in valor)
    return int(valor[0:2], 16), int(valor[2:4], 16), int(valor[4:6], 16)


def interpolar_color(desde: str, hasta: str, t: float) -> str:
    factor = max(0.0, min(1.0, t))
    inicio = _canales(desde)
    fin = _canales(hasta)
    canales = tuple(round(a + (b - a) * factor) for a, b in zip(inicio, fin))
    return "#{:02X}{:02X}{:02X}".format(*canales)


def suavizar(t: float) -> float:
    valor = max(0.0, min(1.0, t))
    return 1 - (1 - valor) ** 3


def ease_out_expo(t: float) -> float:
    """Ease-out exponential: fast start, gentle settle (0 -> 0, 1 -> 1)."""
    valor = max(0.0, min(1.0, t))
    if valor >= 1.0:
        return 1.0
    return 1 - 2 ** (-10 * valor)


# [POO] Clase que encapsula el estado de una animación (token y tarea programada)
# y expone valor()/color(); recibe callbacks como funciones de orden superior.
class Animador:
    """Cancelable value/color tween for a single widget."""

    def __init__(self, widget: tk.Misc) -> None:
        self.widget = widget
        self._after: str | None = None
        self._token = 0

    def cancelar(self) -> None:
        self._token += 1
        if self._after is not None:
            try:
                self.widget.after_cancel(self._after)
            except tk.TclError:
                pass
            self._after = None

    def valor(
        self,
        aplicar: Callable[[float], None],
        desde: float,
        hasta: float,
        *,
        duracion: int = 180,
        pasos: int | None = None,
        curva: Callable[[float], float] = suavizar,
        on_done: Callable[[], None] | None = None,
    ) -> None:
        self.cancelar()
        token = self._token
        total = max(1, pasos or max(4, duracion // 16))
        intervalo = max(1, duracion // total)

        def paso(indice: int) -> None:
            if token != self._token:
                return
            t = indice / total
            aplicar(desde + (hasta - desde) * curva(t))
            if indice < total:
                self._after = self.widget.after(intervalo, lambda: paso(indice + 1))
            else:
                self._after = None
                if on_done is not None:
                    on_done()

        paso(0)

    def color(
        self,
        aplicar: Callable[[str], None],
        desde: str,
        hasta: str,
        *,
        duracion: int = 180,
        on_done: Callable[[], None] | None = None,
    ) -> None:
        self.valor(
            lambda t: aplicar(interpolar_color(desde, hasta, t)),
            0.0,
            1.0,
            duracion=duracion,
            on_done=on_done,
        )
