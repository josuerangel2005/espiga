"""Small pure-Canvas charts used by the admin dashboard."""

from __future__ import annotations

import math
import tkinter as tk
import tkinter.font as tkfont
from decimal import Decimal

from PIL import ImageTk

from app.services import formatear_moneda

from . import effects, theme
from .motion import ease_out_expo


_DIAS = ("lun", "mar", "mié", "jue", "vie", "sáb", "dom")
_MESES = (
    "ene",
    "feb",
    "mar",
    "abr",
    "may",
    "jun",
    "jul",
    "ago",
    "sep",
    "oct",
    "nov",
    "dic",
)


# [Funcional] Helpers puros de formato: convierten fechas y números en etiquetas
# cortas para los ejes, sin efectos secundarios.
def _fecha_corta(fecha) -> str:
    return f"{fecha.day} {_MESES[fecha.month - 1]}"


def _fecha_larga(fecha) -> str:
    return f"{_DIAS[fecha.weekday()]} {_fecha_corta(fecha)}"


def _separadores_es(texto: str) -> str:
    return texto.replace(",", "\u00a0").replace(".", ",").replace("\u00a0", ".")


def _dinero_compacto(valor: float) -> str:
    """Short, always-distinct money label used by the chart axis.

    Values below ten thousand keep full pesos (with a thousands separator) so
    small scales never collapse into the same rounded label.
    """

    valor = float(valor)
    if valor >= 1_000_000:
        return "$ " + f"{valor / 1_000_000:.1f}".replace(".", ",") + " M"
    if valor >= 10_000:
        return "$ " + _separadores_es(f"{valor / 1_000:,.0f}") + " k"
    if abs(valor - round(valor)) < 1e-9:
        return "$ " + _separadores_es(f"{valor:,.0f}")
    return "$ " + _separadores_es(f"{valor:,.2f}")


def _maximo_agradable(valor: float) -> float:
    if valor <= 0:
        return 1.0
    exponente = math.floor(math.log10(valor))
    base = 10 ** exponente
    for factor in (1, 2, 2.5, 5, 10):
        if valor <= factor * base:
            return factor * base
    return 10 * base


def _paso_agradable(valor: float) -> float:
    """Round a raw step up to 1, 2, 2.5 or 5 times a power of ten."""

    if valor <= 0:
        return 1.0
    exponente = math.floor(math.log10(valor))
    base = 10 ** exponente
    for factor in (1, 2, 2.5, 5, 10):
        if valor <= factor * base:
            return factor * base
    return 10 * base


def escala_dinero(valor_max: float, divisiones: int = 4) -> tuple[float, ...]:
    """Ascending, nicely rounded money ticks that never repeat a label.

    The first tick is always zero. Empty data gets a sensible ``$ 0`` to
    ``$ 1.000`` scale instead of collapsing every guide line onto ``$ 0``.
    """

    valor_max = max(0.0, float(valor_max))
    if valor_max <= 0:
        return (0.0, 250.0, 500.0, 750.0, 1_000.0)

    divisiones = max(2, int(divisiones))
    paso = max(0.01, _paso_agradable(valor_max / (divisiones - 1)))
    for _ in range(24):
        valores = tuple(round(paso * indice, 2) for indice in range(divisiones))
        etiquetas = {_dinero_compacto(valor) for valor in valores}
        if valores[-1] >= valor_max and len(etiquetas) == divisiones:
            return valores
        paso = _paso_agradable(paso * 1.5)

    # Integer pesos always format distinctly; this is only a safety net.
    paso = float(max(1, math.ceil(valor_max / (divisiones - 1))))
    return tuple(paso * indice for indice in range(divisiones))


# [POO] Widget que hereda de tk.Canvas y encapsula sus datos y su dibujo: se
# redibuja al recibir datos nuevos o al cambiar de tamaño.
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


class GraficaTendencia(tk.Canvas):
    """Smooth 30-day sales area chart with guides, hover and a draw-in reveal."""

    def __init__(self, master, *, alto: int = 240) -> None:
        super().__init__(
            master, height=alto, bg=theme.SURFACE, highlightthickness=0, bd=0
        )
        self._puntos: tuple = ()
        self._area = None
        self._foto = None
        self._geo = None
        self._anim = None
        self._anim_token = 0
        self._tarea = None
        self._querer_anim = False
        self.bind("<Configure>", lambda _e: self._programar())
        self.bind("<Motion>", self._hover)
        self.bind("<Leave>", lambda _e: self.delete("hover"))

    # -- public API ---------------------------------------------------------
    def cargar(self, puntos) -> None:
        self._puntos = tuple(puntos)
        self._programar(animar=True)

    # -- scheduling ---------------------------------------------------------
    def _programar(self, *, animar: bool = False) -> None:
        if animar:
            self._querer_anim = True
        if self._tarea is not None:
            try:
                self.after_cancel(self._tarea)
            except tk.TclError:
                pass
        self._tarea = self.after(60, self._redibujar)

    def _cancelar_anim(self) -> None:
        self._anim_token += 1
        if self._anim is not None:
            try:
                self.after_cancel(self._anim)
            except tk.TclError:
                pass
            self._anim = None

    # -- rendering ----------------------------------------------------------
    def _redibujar(self) -> None:
        self._tarea = None
        ancho = self.winfo_width() or 600
        alto = self.winfo_height() or int(self.cget("height"))
        self.delete("all")
        self._geo = None
        if ancho < 80 or alto < 70:
            return

        m_izq, m_der, m_sup, m_aba = 54, 16, 16, 26
        pw = max(10, ancho - m_izq - m_der)
        ph = max(10, alto - m_sup - m_aba)

        puntos = self._puntos
        n = len(puntos)
        totales = [float(getattr(p, "total", 0) or 0) for p in puntos]
        fechas = [getattr(p, "fecha", None) for p in puntos]
        ventas = [int(getattr(p, "ventas", 0) or 0) for p in puntos]
        ticks = escala_dinero(max(totales) if totales else 0.0)
        tope = ticks[-1]

        self._area = effects.area_suave(
            pw,
            ph,
            totales or [0.0, 0.0],
            color=theme.ACCENT,
            linea=2,
            maximo=tope,
        )
        self._pw, self._ph, self._m_izq, self._m_sup, self._tope = (
            pw,
            ph,
            m_izq,
            m_sup,
            tope,
        )
        self._geo = (m_izq, m_sup, pw, ph, tope, totales, fechas, ventas, n)

        if self._querer_anim:
            self._animar()
        else:
            self._mostrar_area(1.0)
        self._querer_anim = False

        fuente = theme.fuentes()["small"]
        ultimo = max(1, len(ticks) - 1)
        for indice, valor in enumerate(ticks):
            y = m_sup + ph * (1 - indice / ultimo)
            self.create_line(m_izq, y, m_izq + pw, y, fill=theme.BORDER, tags="guia")
            self.create_text(
                m_izq - 8,
                y,
                text=_dinero_compacto(valor),
                anchor="e",
                fill=theme.MUTED,
                font=fuente,
            )

        if n:
            paso = max(1, n // 6)
            indices = sorted(set(list(range(0, n, paso)) + [n - 1]))
            for i in indices:
                fecha = fechas[i]
                if fecha is None:
                    continue
                x = m_izq + (pw * (i / (n - 1) if n > 1 else 0.5))
                # Anchor the last label to the right so it never clips the edge.
                anclaje = "e" if i == n - 1 else "center"
                self.create_text(
                    x,
                    m_sup + ph + 13,
                    text=_fecha_corta(fecha),
                    anchor=anclaje,
                    fill=theme.MUTED,
                    font=fuente,
                )

    def _mostrar_area(self, fraccion: float) -> None:
        if self._area is None:
            return
        ancho_img = max(1, int(self._pw * max(0.0, min(1.0, fraccion))))
        recorte = self._area.crop((0, 0, ancho_img, self._ph))
        self._foto = ImageTk.PhotoImage(recorte)
        self.delete("area")
        self.create_image(
            self._m_izq, self._m_sup, anchor="nw", image=self._foto, tags="area"
        )
        self.tag_lower("area")

    def _animar(self) -> None:
        self._cancelar_anim()
        token = self._anim_token
        total = 24

        def paso(i: int) -> None:
            if token != self._anim_token:
                return
            t = min(1.0, i / total)
            self._mostrar_area(ease_out_expo(t))
            if i < total:
                try:
                    self._anim = self.after(25, lambda: paso(i + 1))
                except tk.TclError:
                    pass
            else:
                self._mostrar_area(1.0)
                self._anim = None

        paso(0)

    # -- hover --------------------------------------------------------------
    def _hover(self, evento) -> None:
        self.delete("hover")
        if not self._geo:
            return
        m_izq, m_sup, pw, ph, tope, totales, fechas, ventas, n = self._geo
        if n == 0:
            return
        rel = (evento.x - m_izq) / pw
        if rel < -0.02 or rel > 1.02:
            return
        rel = 0.0 if rel < 0 else 1.0 if rel > 1 else rel
        i = round(rel * (n - 1))
        x = m_izq + (pw * (i / (n - 1) if n > 1 else 0.5))
        proporcion = (totales[i] / tope) if tope else 0.0
        y = m_sup + (1 - proporcion) * ph

        self.create_line(x, m_sup, x, m_sup + ph, fill=theme.MUTED, dash=(3, 3), tags="hover")
        self.create_oval(
            x - 4,
            y - 4,
            x + 4,
            y + 4,
            fill=theme.ACCENT,
            outline=theme.SURFACE,
            width=2,
            tags="hover",
        )

        fecha = fechas[i]
        etiqueta = _fecha_larga(fecha) if fecha is not None else ""
        monto = formatear_moneda(Decimal(str(round(totales[i], 2))))
        texto = f"{etiqueta} · {monto} · {ventas[i]} ventas"
        self._globo(x, y, texto, ancho=self.winfo_width())

    def _globo(self, x: float, y: float, texto: str, *, ancho: int) -> None:
        familia = theme.fuentes()["small"][0]
        fuente = tkfont.Font(family=familia, size=9)
        tw = fuente.measure(texto) + 18
        th = 26
        bx = x + 14
        if bx + tw > ancho - 4:
            bx = x - tw - 14
        bx = max(4, bx)
        by = max(4, y - th - 10)
        self.create_rectangle(bx, by, bx + tw, by + th, fill=theme.INK, outline="", tags="hover")
        self.create_text(
            bx + tw / 2,
            by + th / 2,
            text=texto,
            fill=theme.SURFACE,
            font=theme.fuentes()["small"],
            tags="hover",
        )

    def destroy(self) -> None:
        self._cancelar_anim()
        if self._tarea is not None:
            try:
                self.after_cancel(self._tarea)
            except tk.TclError:
                pass
            self._tarea = None
        super().destroy()


class GraficaBarrasRedondeadas(tk.Canvas):
    """Top-product bars rendered from anti-aliased Pillow images."""

    def __init__(self, master, *, alto: int = 200) -> None:
        super().__init__(
            master, height=alto, bg=theme.SURFACE, highlightthickness=0, bd=0
        )
        self._items: tuple = ()
        self._filas: list = []
        self._geo: list = []
        self._fotos: list = []
        self._fotos_fill: list = []
        self._anim = None
        self._anim_token = 0
        self._tarea = None
        self._querer_anim = False
        self.bind("<Configure>", lambda _e: self._programar())
        self.bind("<Motion>", self._hover)
        self.bind("<Leave>", lambda _e: self.delete("hover"))

    def cargar(self, items) -> None:
        """``items`` is a sequence of ``(nombre, unidades, ingresos)``."""

        self._items = tuple(items)
        self._querer_anim = True
        self._programar(animar=True)

    def _programar(self, *, animar: bool = False) -> None:
        if animar:
            self._querer_anim = True
        if self._tarea is not None:
            try:
                self.after_cancel(self._tarea)
            except tk.TclError:
                pass
        self._tarea = self.after(50, self._redibujar)

    def _cancelar_anim(self) -> None:
        self._anim_token += 1
        if self._anim is not None:
            try:
                self.after_cancel(self._anim)
            except tk.TclError:
                pass
            self._anim = None

    def _redibujar(self) -> None:
        self._tarea = None
        ancho = self.winfo_width() or 420
        alto = self.winfo_height() or int(self.cget("height"))
        self.delete("all")
        self._fotos = []
        self._fotos_fill = []
        self._geo = []
        self._filas = []
        if ancho < 80 or alto < 50:
            return
        self.delete("vacio")

        items = self._items
        if not items:
            self.create_text(
                ancho // 2,
                alto // 2,
                text="Sin datos para mostrar",
                fill=theme.MUTED,
                font=theme.fuentes()["base"],
                tags="vacio",
            )
            return

        n = len(items)
        gap = 10
        fila_alto = (alto - (n - 1) * gap) / n
        barra_alto = 8
        maximo = max((float(u) for _, u, _ in items), default=0.0) or 1.0
        base_font = theme.fuentes()["base"]
        bold_font = theme.fuentes()["bold"]

        for i, (nombre, unidades, ingresos) in enumerate(items):
            y0 = i * (fila_alto + gap)
            texto = nombre if len(nombre) <= 26 else nombre[:25] + "…"
            self.create_text(
                0, y0 + 2, text=texto, anchor="nw", fill=theme.INK, font=base_font
            )
            self.create_text(
                ancho,
                y0 + 2,
                text=f"{int(unidades)} u.",
                anchor="ne",
                fill=theme.MUTED,
                font=bold_font,
            )
            barra_y = y0 + fila_alto - barra_alto - 2
            pista = effects.barra_redondeada(
                int(ancho), barra_alto, radio=barra_alto // 2, color=theme.SURFACE_ALT
            )
            foto = ImageTk.PhotoImage(pista)
            self.create_image(0, barra_y, anchor="nw", image=foto, tags=("pista", f"r{i}"))
            self._fotos.append(foto)

            self._geo.append((float(unidades) / maximo, barra_y, int(ancho), barra_alto))
            self._filas.append((y0, fila_alto, ingresos, nombre))

        if self._querer_anim:
            self._animar()
        else:
            self._dibujar_fills(999.0)
        self._querer_anim = False

    def _dibujar_fills(self, transcurrido: float) -> None:
        self.delete("fill")
        self._fotos_fill = []
        duracion = 0.5
        retraso = 0.04
        for i, (fraccion, barra_y, ancho, barra_alto) in enumerate(self._geo):
            local = (transcurrido - i * retraso) / duracion
            local = 0.0 if local < 0 else 1.0 if local > 1 else local
            avance = fraccion * ease_out_expo(local)
            if avance <= 0:
                continue
            ancho_barra = max(2, int(ancho * avance))
            imagen = effects.barra_redondeada(
                ancho_barra, barra_alto, radio=barra_alto // 2, color=theme.ACCENT
            )
            foto = ImageTk.PhotoImage(imagen)
            self.create_image(0, barra_y, anchor="nw", image=foto, tags="fill")
            self._fotos_fill.append(foto)

    def _animar(self) -> None:
        self._cancelar_anim()
        token = self._anim_token
        total = 16 * 42

        def paso(ms: int) -> None:
            if token != self._anim_token:
                return
            self._dibujar_fills(ms / 1000.0)
            if ms < total:
                try:
                    self._anim = self.after(16, lambda: paso(ms + 16))
                except tk.TclError:
                    pass
            else:
                self._dibujar_fills(999.0)
                self._anim = None

        paso(0)

    def _hover(self, evento) -> None:
        self.delete("hover")
        if not self._filas:
            return
        for y0, fila_alto, ingresos, nombre in self._filas:
            if y0 <= evento.y <= y0 + fila_alto:
                monto = formatear_moneda(Decimal(str(ingresos)))
                self._globo(evento.x, evento.y, f"{nombre} · {monto}", ancho=self.winfo_width())
                return

    def _globo(self, x: float, y: float, texto: str, *, ancho: int) -> None:
        familia = theme.fuentes()["small"][0]
        fuente = tkfont.Font(family=familia, size=9)
        tw = fuente.measure(texto) + 18
        th = 26
        bx = x + 14
        if bx + tw > ancho - 4:
            bx = x - tw - 14
        bx = max(4, bx)
        by = max(4, y - th - 8)
        self.create_rectangle(bx, by, bx + tw, by + th, fill=theme.INK, outline="", tags="hover")
        self.create_text(
            bx + 9,
            by + th / 2,
            text=texto,
            anchor="w",
            fill=theme.SURFACE,
            font=theme.fuentes()["small"],
            tags="hover",
        )

    def destroy(self) -> None:
        self._cancelar_anim()
        if self._tarea is not None:
            try:
                self.after_cancel(self._tarea)
            except tk.TclError:
                pass
            self._tarea = None
        super().destroy()
