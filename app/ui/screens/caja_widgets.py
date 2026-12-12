"""Caja-specific widgets: product card grid and current-sale rows.

These build on the shared surface/effect/motion helpers. They own only their
layout and lifecycle; services stay in :mod:`app.ui.screens.caja`.
"""

from __future__ import annotations

import time
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageTk

from app.services.validacion import formatear_moneda

from .. import effects, theme
from ..imagenes_remotas import ruta_imagen_producto
from ..motion import Animador
from ..surfaces import Pildora, Superficie
from ..widgets import Boton, ScrollableFrame, Stepper


# Reflow guard: never shrink a card below this width when choosing columns.
_ANCHO_MINIMO_TARJETA = 176
_SEPARACION = 12
_ALTO_IMAGEN = 92

_VERDE_FONDO, _VERDE_TEXTO = "#E4F5E6", "#22662A"
_AMBAR_FONDO, _AMBAR_TEXTO = "#FCEBC8", "#8A5A00"
_ROJO_FONDO = "#FBE3E3"


def _ruta_imagen(imagen: str):
    ruta = ruta_imagen_producto(imagen)
    if ruta is None or not ruta.is_file() or ruta.suffix.lower() == ".svg":
        return None
    return ruta


# [Funcional] Función pura que decide si un producto necesita píldora de stock
# (solo para excepciones) y devuelve sus datos de color.
def _estado_stock(producto) -> tuple[str, str, str] | None:
    """Pill data only for exceptions; healthy stock shows no pill."""

    if producto.stock <= 0:
        return "Agotado", _ROJO_FONDO, theme.WARN
    if producto.stock < 5:
        return f"{producto.stock} u.", _AMBAR_FONDO, _AMBAR_TEXTO
    return None


# [POO] Tarjeta que hereda de Superficie y encapsula la interacción de clic y los
# estados de disponibilidad de un producto.
class TarjetaCaja(Superficie):
    """Product card: rounded photo, name, price and stock pill.

    The whole card is one click target (with a short debounce so a double click
    still adds a single unit). Out-of-stock cards are dimmed and not addable.
    """

    def __init__(self, master, app, producto, *, on_agregar) -> None:
        self.app = app
        self.producto = producto
        self._on_agregar = on_agregar
        self._disponible = bool(producto.disponible and producto.stock > 0)
        self._ultimo_clic = 0.0
        self._ancho_imagen = 0
        self._wrap = 0
        self._foto_producto: ImageTk.PhotoImage | None = None
        self._leave: str | None = None

        super().__init__(master, padding=12, margen=8, radio=14)

        self._animador = Animador(self)
        cuerpo = self.cuerpo
        cuerpo.columnconfigure(0, weight=1)
        # Reserve two text lines so prices line up across cards with short names.
        cuerpo.grid_rowconfigure(1, minsize=40)

        # NOTE: do not reuse ``self._lienzo`` — that name belongs to the
        # inherited ``Superficie`` background canvas. Use a distinct one.
        self._lienzo_foto = tk.Canvas(
            cuerpo,
            width=120,
            height=_ALTO_IMAGEN,
            bg=theme.SURFACE,
            highlightthickness=0,
            bd=0,
        )
        self._lienzo_foto.grid(row=0, column=0, columnspan=2, sticky="ew")

        self._nombre = ttk.Label(
            cuerpo,
            text=producto.nombre,
            style="CardH3.TLabel",
            wraplength=150,
            justify="left",
        )
        self._nombre.grid(row=1, column=0, columnspan=2, sticky="w", pady=(8, 2))

        self._precio = ttk.Label(
            cuerpo,
            text=formatear_moneda(producto.precio),
            style="Price.TLabel",
        )
        self._precio.grid(row=2, column=0, sticky="w")

        estado = _estado_stock(producto)
        self._pildora = None
        if estado is not None:
            texto, fondo, color = estado
            self._pildora = Pildora(
                cuerpo, texto, fondo=fondo, color=color, bg=theme.SURFACE, alto=22
            )
            self._pildora.grid(row=2, column=1, sticky="e")

        if not self._disponible:
            self._nombre.configure(foreground=theme.MUTED)
            self._precio.configure(foreground=theme.MUTED)

        self.configure(cursor="hand2" if self._disponible else "")
        self._lienzo_foto.configure(cursor="hand2" if self._disponible else "")

        interactivos = [
            self,
            cuerpo,
            self._lienzo_foto,
            self._nombre,
            self._precio,
        ]
        if self._pildora is not None:
            interactivos.append(self._pildora)
        for widget in interactivos:
            self._conectar(widget)

        self.bind("<Configure>", self._al_configurar, add="+")
        self._lienzo_foto.bind("<Configure>", self._al_configurar, add="+")
        self.bind("<Destroy>", self._al_destruir, add="+")

    # -- interaction --------------------------------------------------------
    def _conectar(self, widget) -> None:
        widget.bind("<Button-1>", self._clic, add="+")
        widget.bind("<Enter>", self._entrar, add="+")
        widget.bind("<Leave>", self._salir, add="+")

    def _clic(self, _event=None) -> None:
        if not self._disponible:
            return
        ahora = time.monotonic()
        # A double click fires two button presses; keep it a single unit.
        if ahora - self._ultimo_clic < 0.28:
            return
        self._ultimo_clic = ahora
        self._on_agregar(self.producto.id)

    def _entrar(self, _event=None) -> None:
        self._cancelar_leave()
        if not self._disponible:
            return
        self._animador.color(
            lambda color: self._precio.configure(foreground=color),
            theme.ACCENT_DARK,
            theme.ACCENT,
            duracion=theme.TOKENS.motion_fast,
        )

    def _salir(self, _event=None) -> None:
        if not self._disponible:
            return
        self._cancelar_leave()
        self._leave = self.after(60, self._restaurar)

    def _restaurar(self) -> None:
        self._leave = None
        if not self._disponible or not self.winfo_exists():
            return
        self._animador.color(
            lambda color: self._precio.configure(foreground=color),
            theme.ACCENT,
            theme.ACCENT_DARK,
            duracion=theme.TOKENS.motion_fast,
        )

    def _cancelar_leave(self) -> None:
        if self._leave is not None:
            try:
                self.after_cancel(self._leave)
            except tk.TclError:
                pass
            self._leave = None

    # -- rendering ----------------------------------------------------------
    def _al_configurar(self, event) -> None:
        if event.widget not in (self, self._lienzo_foto):
            return
        ancho_tarjeta = self.winfo_width()
        if ancho_tarjeta > 1:
            wrap = max(110, ancho_tarjeta - 2 * (8 + 12) - 4)
            if wrap != self._wrap:
                self._wrap = wrap
                self._nombre.configure(wraplength=wrap)
        ancho = self._lienzo_foto.winfo_width()
        if ancho > 1 and abs(ancho - self._ancho_imagen) > 1:
            self._ancho_imagen = ancho
            self._pintar_imagen(ancho)

    def _pintar_imagen(self, ancho: int) -> None:
        alto = _ALTO_IMAGEN
        ruta = _ruta_imagen(self.producto.imagen)
        imagen = effects.miniatura(ruta, (ancho, alto), radio=10)
        if not self._disponible:
            blanco = Image.new("RGBA", imagen.size, (255, 255, 255, 255))
            imagen = Image.blend(imagen.convert("RGBA"), blanco, 0.55)
        self._foto_producto = ImageTk.PhotoImage(imagen)
        self._lienzo_foto.delete("all")
        self._lienzo_foto.create_image(
            ancho // 2, alto // 2, image=self._foto_producto
        )
        if ruta is None:
            self._lienzo_foto.create_text(
                ancho // 2,
                alto // 2,
                text=(self.producto.nombre or "?").strip()[:1].upper(),
                fill=theme.ACCENT_DARK if self._disponible else theme.MUTED,
                font=(theme.fuentes()["h2"][0], 22, "bold"),
            )

    def _al_destruir(self, event=None) -> None:
        if event is not None and event.widget is not self:
            return
        self._cancelar_leave()
        self._animador.cancelar()


# [POO] Contenedor con estado propio que reacomoda las tarjetas en columnas según
# el ancho disponible.
class RejillaProductos(ttk.Frame):
    """Scrollable, responsive grid of :class:`TarjetaCaja`."""

    def __init__(self, master, app) -> None:
        super().__init__(master, style="TFrame")
        self.app = app
        self._columnas = 0
        self._tarjetas: list[TarjetaCaja] = []
        self._vacio = ttk.Label(
            self, text="No hay productos para mostrar.", style="Muted.TLabel"
        )

        self._scroll = ScrollableFrame(self, fondo=theme.BG)
        self._scroll.pack(fill="both", expand=True)
        self._contenido = self._scroll.contenido
        self._vacio.place(relx=0.5, rely=0.32, anchor="center")
        self._contenido.bind("<Configure>", self._reacomodar, add="+")

    def cargar(self, productos, on_agregar) -> None:
        for tarjeta in self._tarjetas:
            tarjeta.destroy()
        self._tarjetas = []
        self._columnas = 0
        self._tarjetas = [
            TarjetaCaja(self._contenido, self.app, producto, on_agregar=on_agregar)
            for producto in productos
        ]
        if self._tarjetas:
            self._vacio.place_forget()
        else:
            self._vacio.place(relx=0.5, rely=0.32, anchor="center")
        self._reacomodar()
        self._scroll.ir_arriba()

    def _reacomodar(self, _event=None) -> None:
        if not self._tarjetas:
            return
        ancho = self._contenido.winfo_width()
        if ancho <= 1:
            return
        columnas = max(1, (ancho + _SEPARACION) // (_ANCHO_MINIMO_TARJETA + _SEPARACION))
        if columnas == self._columnas:
            return
        self._columnas = columnas
        limite = max(columnas, 6)
        for columna in range(limite):
            self._contenido.grid_columnconfigure(
                columna,
                weight=1 if columna < columnas else 0,
                uniform="caja" if columna < columnas else "",
            )
        for indice, tarjeta in enumerate(self._tarjetas):
            tarjeta.grid(
                row=indice // columnas,
                column=indice % columnas,
                sticky="nsew",
                padx=_SEPARACION // 2,
                pady=_SEPARACION // 2,
            )


class FilaCarrito(ttk.Frame):
    """One cart line: thumbnail, name, quantity stepper, subtotal and remove."""

    def __init__(self, master, app, linea, *, on_cantidad, on_quitar) -> None:
        super().__init__(master, style="Card.TFrame", padding=(4, 8))
        self.app = app
        self.linea = linea
        self.columnconfigure(1, weight=1)
        self._foto: ImageTk.PhotoImage | None = None

        miniatura = tk.Canvas(
            self,
            width=44,
            height=44,
            bg=theme.SURFACE,
            highlightthickness=0,
            bd=0,
        )
        miniatura.grid(row=0, column=0, rowspan=2, sticky="nw", padx=(0, 10))
        self._pintar_miniatura(miniatura, linea.imagen, linea.nombre)

        ttk.Label(
            self,
            text=linea.nombre,
            style="Card.TLabel",
            wraplength=190,
            justify="left",
        ).grid(row=0, column=1, sticky="w")

        subtotal = ttk.Label(
            self, text=formatear_moneda(linea.subtotal), style="Price.TLabel"
        )
        subtotal.grid(row=0, column=2, sticky="e")
        if not linea.disponible:
            subtotal.configure(foreground=theme.WARN)

        variable = tk.IntVar(value=linea.cantidad)
        maximo = max(linea.cantidad, linea.stock, 1)
        stepper = Stepper(self, variable, maximo=maximo, minimo=0, ancho=40)
        stepper.grid(row=1, column=1, sticky="w", pady=(6, 0))
        stepper.menos.configure(
            command=lambda: on_cantidad(linea.producto_id, linea.cantidad - 1)
        )
        stepper.mas.configure(
            command=lambda: on_cantidad(linea.producto_id, linea.cantidad + 1)
        )

        def al_escribir(_event=None) -> None:
            on_cantidad(linea.producto_id, stepper.get())

        stepper.entrada.unbind("<Return>")
        stepper.entrada.unbind("<FocusOut>")
        stepper.entrada.bind("<Return>", al_escribir)
        stepper.entrada.bind("<FocusOut>", al_escribir)

        Boton(
            self,
            text="Quitar",
            style="Link.TButton",
            height=24,
            command=lambda: on_quitar(linea.producto_id),
        ).grid(row=1, column=2, sticky="e", pady=(2, 0))

    def _pintar_miniatura(self, canvas: tk.Canvas, imagen: str, nombre: str) -> None:
        ruta = _ruta_imagen(imagen)
        foto = ImageTk.PhotoImage(effects.miniatura(ruta, (44, 44), radio=8))
        self._foto = foto
        canvas.create_image(22, 22, image=foto)
        if ruta is None:
            canvas.create_text(
                22,
                22,
                text=(nombre or "?").strip()[:1].upper(),
                fill=theme.ACCENT_DARK,
                font=theme.fuentes()["bold"],
            )


class ListaVenta(ttk.Frame):
    """Scrollable list of inventory lines for the current sale."""

    def __init__(self, master, app) -> None:
        super().__init__(master, style="Card.TFrame")
        self.app = app
        self._hijos: list[tk.Widget] = []

        self._scroll = ScrollableFrame(self, fondo=theme.SURFACE)
        self._scroll.pack(fill="both", expand=True)
        self._contenido = self._scroll.contenido
        self._contenido.configure(style="Card.TFrame")

        self._vacio = ttk.Label(
            self._contenido,
            text="Agrega productos para iniciar la venta.",
            style="CardMuted.TLabel",
        )
        self._vacio.pack(pady=30)

    def cargar(self, lineas, on_cantidad, on_quitar) -> None:
        posicion = self._scroll.canvas.yview()
        for hijo in self._hijos:
            hijo.destroy()
        self._hijos = []
        lineas = tuple(lineas)
        self._vacio.pack_forget()
        if not lineas:
            self._vacio.pack(pady=30)
            return
        for indice, linea in enumerate(lineas):
            if indice:
                separador = tk.Frame(self._contenido, bg=theme.BORDER, height=1)
                separador.pack(fill="x", padx=4)
                self._hijos.append(separador)
            fila = FilaCarrito(
                self._contenido,
                self.app,
                linea,
                on_cantidad=on_cantidad,
                on_quitar=on_quitar,
            )
            fila.pack(fill="x")
            self._hijos.append(fila)
        inicio = posicion[0] if posicion else 0.0
        self.after_idle(lambda: self._restaurar_vista(inicio))

    def _restaurar_vista(self, inicio: float) -> None:
        if not self.winfo_exists():
            return
        try:
            self._scroll.canvas.yview_moveto(inicio)
        except tk.TclError:
            pass
