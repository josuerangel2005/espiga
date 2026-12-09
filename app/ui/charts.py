"""Small pure-Canvas charts used by the admin dashboard."""

from __future__ import annotations

import tkinter as tk
from decimal import Decimal

from . import theme


class GraficaBarras(tk.Canvas):
    """Horizontal bar chart that redraws itself when resized."""

    def __init__(self, master, *, alto: int = 200, color: str = theme.ACCENT) -> None:
        super().__init__(
            master,
            height=alto,
            bg=theme.SURFACE,
            highlightthickness=0,
            bd=0,
        )
        self.color = color
        self.labels: tuple[str, ...] = ()
        self.values: tuple[float, ...] = ()
        self.sufijo = ""
        self.bind("<Configure>", lambda _e: self._dibujar())

    def datos(
        self,
        labels: tuple[str, ...],
        values: tuple[float | int | Decimal, ...],
        *,
        sufijo: str = "",
    ) -> None:
        self.labels = labels
        self.values = tuple(float(value) for value in values)
        self.sufijo = sufijo
        self._dibujar()

    def _dibujar(self) -> None:
        self.delete("all")
        ancho = self.winfo_width() or 400
        alto = self.winfo_height() or int(self.cget("height"))
        if not self.labels:
            self.create_text(
                ancho // 2,
                alto // 2,
                text="Sin datos para mostrar",
                fill=theme.MUTED,
                font=theme.fuentes()["base"],
            )
            return
        margen_izq = min(150, max(90, ancho // 3))
        margen_der = 56
        disponible = max(ancho - margen_izq - margen_der, 40)
        filas = len(self.labels)
        alto_fila = max(alto / max(filas, 1), 34)
        maximo = max(self.values, default=0) or 1
        for indice, (label, valor) in enumerate(zip(self.labels, self.values)):
            y = alto_fila * indice + alto_fila / 2
            texto = label if len(label) <= 22 else label[:21] + "…"
            self.create_text(
                margen_izq - 10,
                y,
                text=texto,
                anchor="e",
                fill=theme.INK,
                font=theme.fuentes()["small"],
            )
            self.create_rectangle(
                margen_izq,
                y - 9,
                margen_izq + disponible,
                y + 9,
                fill=theme.SURFACE_ALT,
                outline="",
            )
            largo = disponible * (valor / maximo) if maximo else 0
            self.create_rectangle(
                margen_izq,
                y - 9,
                margen_izq + max(largo, 2),
                y + 9,
                fill=self.color,
                outline="",
            )
            self.create_text(
                margen_izq + disponible + 8,
                y,
                text=f"{valor:g}{self.sufijo}",
                anchor="w",
                fill=theme.MUTED,
                font=theme.fuentes()["small"],
            )


class GraficaDonut(tk.Canvas):
    """Doughnut chart for method comparison."""

    def __init__(self, master, *, alto: int = 200) -> None:
        super().__init__(
            master, height=alto, bg=theme.SURFACE, highlightthickness=0, bd=0
        )
        self.datos: dict[str, float] = {}
        self.bind("<Configure>", lambda _e: self._dibujar())

    def cargar(self, datos: dict[str, float]) -> None:
        self.datos = dict(datos)
        self._dibujar()

    def _dibujar(self) -> None:
        self.delete("all")
        ancho = self.winfo_width() or 260
        alto = self.winfo_height() or int(self.cget("height"))
        total = sum(self.datos.values())
        centro_x = max(70.0, min(ancho * 0.28, 110.0))
        centro_y = alto / 2
        radio = min(centro_x - 14, alto / 2 - 18)
        colores = [theme.ACCENT, theme.WHATSAPP, theme.MUTED]
        if total <= 0:
            self.create_oval(
                centro_x - radio,
                centro_y - radio,
                centro_x + radio,
                centro_y + radio,
                fill=theme.SURFACE_ALT,
                outline="",
            )
            self.create_text(
                centro_x, centro_y, text="Sin pedidos", fill=theme.MUTED, font=theme.fuentes()["small"]
            )
            return
        inicio = 90
        for indice, (nombre, valor) in enumerate(self.datos.items()):
            extension = -(valor / total) * 360
            self.create_arc(
                centro_x - radio,
                centro_y - radio,
                centro_x + radio,
                centro_y + radio,
                start=inicio,
                extent=extension,
                fill=colores[indice % len(colores)],
                outline="",
            )
            inicio += extension
        hueco = radio * 0.58
        self.create_oval(
            centro_x - hueco,
            centro_y - hueco,
            centro_x + hueco,
            centro_y + hueco,
            fill=theme.SURFACE,
            outline="",
        )
        self.create_text(
            centro_x, centro_y - 8, text=str(int(total)), fill=theme.INK, font=theme.fuentes()["h2"]
        )
        self.create_text(
            centro_x, centro_y + 16, text="pedidos", fill=theme.MUTED, font=theme.fuentes()["small"]
        )
        leyenda_x = centro_x + radio + 18
        for indice, (nombre, valor) in enumerate(self.datos.items()):
            y = centro_y - 18 + indice * 26
            self.create_rectangle(
                leyenda_x, y - 6, leyenda_x + 12, y + 6, fill=colores[indice % len(colores)], outline=""
            )
            self.create_text(
                leyenda_x + 20,
                y,
                text=f"{nombre.title()} · {int(valor)}",
                anchor="w",
                fill=theme.INK,
                font=theme.fuentes()["small"],
            )
