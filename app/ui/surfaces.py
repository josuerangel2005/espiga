"""Canvas-backed surfaces and KPI cards.

OOP layer on top of the pure Pillow builders in :mod:`app.ui.effects`.
Cards own their Tk lifecycle, keep their ``PhotoImage`` references alive and
redraw only when their size changes (debounced).
"""

from __future__ import annotations

import time
import tkinter as tk
import tkinter.font as tkfont
import ttkbootstrap as ttk
from decimal import Decimal
from typing import Callable

from PIL import ImageTk

from app.services import formatear_moneda

from . import effects, theme
from .motion import ease_out_expo

__all__ = ["Superficie", "TarjetaKpi", "Pildora"]

_RADIO = theme.RADIUS_LG
_MARGEN = 10


# [POO] Widget que hereda de ttk.Frame y encapsula su lienzo, foto y redibujado;
# compone la imagen pura de effects dentro de un ciclo de vida de Tk.
class Superficie(ttk.Frame):
    """Rounded card painted from an effects surface image.

    Elevation is declared once: a soft shadow, never a 1px border. Content goes
    inside ``self.cuerpo``; the canvas sits behind it as the card background.
    """

    def __init__(
        self,
        master,
        *,
        relleno: str = theme.SURFACE,
        radio: int = _RADIO,
        sombra: bool = True,
        margen: int = 10,
        padding: int = 18,
        **kwargs,
    ) -> None:

        super().__init__(master, style="TFrame", **kwargs)
        self._relleno = relleno
        self._radio = radio
        self._sombra = sombra
        self._margen = margen

        self._lienzo = tk.Canvas(
            self, highlightthickness=0, bd=0, bg=theme.BG
        )
        self._lienzo.place(x=0, y=0, relwidth=1.0, relheight=1.0)
        # Created before `cuerpo`, so the canvas sits below the content frame.

        self.cuerpo = ttk.Frame(self, style="Card.TFrame")
        self.cuerpo.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=margen + padding,
            pady=margen + padding,
        )
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self._foto: ImageTk.PhotoImage | None = None
        self._tarea: str | None = None
        self.bind("<Configure>", self._programar)

    def _programar(self, _event=None) -> None:
        if self._tarea is not None:
            try:
                self.after_cancel(self._tarea)
            except tk.TclError:
                pass
        self._tarea = self.after(60, self._redibujar)

    def _redibujar(self) -> None:
        self._tarea = None
        ancho = self.winfo_width()
        alto = self.winfo_height()
        if ancho < 12 or alto < 12:
            return
        imagen = effects.superficie_redondeada(
            ancho,
            alto,
            radio=self._radio,
            relleno=self._relleno,
            sombra=self._sombra,
            margen=self._margen,
        )
        self._foto = ImageTk.PhotoImage(imagen)
        self._lienzo.delete("fondo")
        self._lienzo.create_image(0, 0, anchor="nw", image=self._foto, tags="fondo")

    def destroy(self) -> None:
        if self._tarea is not None:
            try:
                self.after_cancel(self._tarea)
            except tk.TclError:
                pass
            self._tarea = None
        super().destroy()


class TarjetaKpi(tk.Canvas):
    """KPI card with auto-fitting value text and a count-up animation.

    ``primario`` paints a warm diagonal gradient and tints the text from the
    surface; the other cards stay white with ink text. Values never truncate:
    the font shrinks until the formatted target fits the card width.
    """

    def __init__(
        self,
        master,
        titulo: str,
        *,
        primario: bool = False,
        dinero: bool = True,
        height: int = 132,
        valor: float = 0,
        compartir: Callable[[], int | None] | None = None,
    ) -> None:
        super().__init__(
            master,
            highlightthickness=0,
            bd=0,
            bg=theme.BG,
            height=height,
        )
        self._titulo = titulo
        self._primario = primario
        self._dinero = dinero
        self._compartir = compartir
        self._detalle = ""
        self._objetivo = float(valor)
        self._actual = 0.0
        self._fit_size = 30
        self._id_valor: int | None = None

        self._foto: ImageTk.PhotoImage | None = None
        self._tarea: str | None = None
        self._anim: str | None = None
        self._token = 0
        self._pendiente_anim = True

        fuentes = theme.fuentes()
        self._fam_base = fuentes["base"][0]

        self.bind("<Configure>", self._programar)

    # -- public API ---------------------------------------------------------
    def actualizar(
        self, valor, *, detalle: str | None = None, animar: bool = True
    ) -> None:
        self._objetivo = float(valor)
        if detalle is not None:
            self._detalle = detalle
        self._token += 1
        self._cancelar_anim()

        if self._foto is None or self.winfo_width() < 12:
            self._pendiente_anim = animar
            self._programar()
            return

        if animar:
            self._actual = 0.0
            self._redibujar(iniciar_anim=True)
        else:
            self._actual = self._objetivo
            self._redibujar(iniciar_anim=False)

    # -- rendering ----------------------------------------------------------
    def _programar(self, _event=None) -> None:
        if self._tarea is not None:
            try:
                self.after_cancel(self._tarea)
            except tk.TclError:
                pass
        self._tarea = self.after(40, self._al_configurar)

    def _al_configurar(self) -> None:
        self._tarea = None
        # Keep the pending intent until a real size is available, otherwise the
        # first (pre-layout) redraw silently discards the count-up animation.
        if self.winfo_width() < 12 or self.winfo_height() < 12:
            return
        iniciar = self._pendiente_anim
        self._pendiente_anim = False
        self._redibujar(iniciar_anim=iniciar)

    def _redibujar(self, *, iniciar_anim: bool) -> None:
        ancho = self.winfo_width()
        alto = self.winfo_height()
        if ancho < 12 or alto < 12:
            if iniciar_anim:
                self._pendiente_anim = True
            return
        if self._primario:
            imagen = effects.superficie_degradada(
                ancho,
                alto,
                desde=theme.ACCENT,
                hasta=theme.ACCENT_DARK,
                radio=_RADIO,
                sombra=True,
                margen=_MARGEN,
                diagonal=True,
            )
        else:
            imagen = effects.superficie_redondeada(
                ancho,
                alto,
                radio=_RADIO,
                relleno=theme.SURFACE,
                sombra=True,
                margen=_MARGEN,
            )
        self._foto = ImageTk.PhotoImage(imagen)
        self.delete("all")
        self.create_image(0, 0, anchor="nw", image=self._foto, tags="fondo")
        self._fit_size = self.calcular_fit(ancho)
        if self._compartir is not None:
            comun = self._compartir()
            if comun:
                self._fit_size = min(self._fit_size, int(comun))
        self._dibujar_textos(ancho)
        if iniciar_anim:
            self._animar()

    def _dibujar_textos(self, ancho: int) -> None:
        x = self._margen_kpi()
        col_titulo = theme.ACCENT_SOFT if self._primario else theme.MUTED
        col_valor = theme.SURFACE if self._primario else theme.INK
        col_detalle = "#EAD3BC" if self._primario else theme.MUTED

        y_titulo = _MARGEN + 14
        self.create_text(
            x,
            y_titulo,
            anchor="nw",
            text=self._titulo,
            fill=col_titulo,
            font=(self._fam_base, 10),
            tags="txt",
        )
        y_valor = self._y_valor()
        self._id_valor = self.create_text(
            x,
            y_valor,
            anchor="nw",
            text=self._texto(self._actual),
            fill=col_valor,
            font=(self._fam_base, self._fit_size, "bold"),
            tags=("txt", "valor"),
        )
        fuente_valor = tkfont.Font(
            family=self._fam_base, size=self._fit_size, weight="bold"
        )
        y_detalle = y_valor + fuente_valor.metrics("linespace") + 8
        self.create_text(
            x,
            y_detalle,
            anchor="nw",
            text=self._detalle,
            fill=col_detalle,
            font=(self._fam_base, 10),
            tags="txt",
        )

    def _margen_kpi(self) -> int:
        return _MARGEN + 18

    def _y_valor(self) -> int:
        """Top of the value line, below the title at the current DPI scaling."""

        fuente_titulo = tkfont.Font(family=self._fam_base, size=10)
        return _MARGEN + 14 + fuente_titulo.metrics("linespace") + 4

    def calcular_fit(self, ancho: int | None = None, alto: int | None = None) -> int:
        """Largest bold size at which the value and its detail fit the card."""

        ancho = self.winfo_width() if ancho is None else ancho
        alto = self.winfo_height() if alto is None else alto
        disponible = max(1, ancho - 2 * self._margen_kpi())
        texto = self._texto(self._objetivo)
        fuente_detalle = tkfont.Font(family=self._fam_base, size=10)
        alto_detalle = fuente_detalle.metrics("linespace")
        # The detail line starts 8 px below the value and must stay inside the
        # card above the bottom shadow margin.
        alto_valor = max(1, alto - self._y_valor() - 8 - alto_detalle - _MARGEN)

        def medir_ancho(tamano: int) -> int:
            fuente = tkfont.Font(family=self._fam_base, size=tamano, weight="bold")
            return fuente.measure(texto)

        def alto_linea(tamano: int) -> int:
            fuente = tkfont.Font(family=self._fam_base, size=tamano, weight="bold")
            return fuente.metrics("linespace")

        return effects.elegir_tamano_ajustado(
            ancho_disponible=disponible,
            alto_disponible=alto_valor,
            medir_ancho=medir_ancho,
            alto_linea=alto_linea,
        )

    def _texto(self, valor: float) -> str:
        if self._dinero:
            return formatear_moneda(Decimal(str(round(valor, 2))))
        return str(int(round(valor)))

    # -- animation ----------------------------------------------------------
    # [Funcional] La animación usa una función interna (closure) que avanza por
    # pasos con ease_out_expo; el estilo funcional complementa la clase POO.
    def _animar(self) -> None:
        self._cancelar_anim()
        self._token += 1
        token = self._token
        inicio = time.monotonic()
        duracion = 0.7
        self._actual = 0.0

        def paso() -> None:
            if token != self._token:
                return
            t = min(1.0, (time.monotonic() - inicio) / duracion)
            self._actual = self._objetivo * ease_out_expo(t)
            self._refrescar_valor()
            if t < 1.0:
                self._anim = self.after(16, paso)
            else:
                self._actual = self._objetivo
                self._refrescar_valor()
                self._anim = None

        paso()

    def _refrescar_valor(self) -> None:
        if self._id_valor is not None:
            self.itemconfigure(self._id_valor, text=self._texto(self._actual))

    def _cancelar_anim(self) -> None:
        if self._anim is not None:
            try:
                self.after_cancel(self._anim)
            except tk.TclError:
                pass
            self._anim = None

    def destroy(self) -> None:
        self._token += 1
        self._cancelar_anim()
        if self._tarea is not None:
            try:
                self.after_cancel(self._tarea)
            except tk.TclError:
                pass
            self._tarea = None
        super().destroy()


class Pildora(tk.Canvas):
    """Fully rounded status/stock pill painted from a Pillow image.

    The tint lives in the image; the canvas background matches the surrounding
    surface so the transparent corners blend in (and can be tweened on hover).
    """

    def __init__(
        self,
        master,
        texto: str,
        *,
        fondo: str,
        color: str,
        bg: str = theme.SURFACE,
        alto: int = 22,
        padding: int = 10,
    ) -> None:
        familia = theme.fuentes()["small"][0]
        fuente = tkfont.Font(family=familia, size=9)
        ancho = fuente.measure(texto) + padding * 2
        super().__init__(
            master,
            width=ancho,
            height=alto,
            bg=bg,
            highlightthickness=0,
            bd=0,
        )
        self._foto = ImageTk.PhotoImage(
            effects.rect_redondeado(ancho, alto, radio=alto // 2, color=fondo)
        )
        self.create_image(0, 0, anchor="nw", image=self._foto)
        self.create_text(
            ancho // 2,
            alto // 2,
            text=texto,
            fill=color,
            font=theme.fuentes()["small"],
        )
