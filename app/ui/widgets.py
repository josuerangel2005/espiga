"""Reusable Tkinter widgets: cards, fields, tables, dialogs and images."""

from __future__ import annotations

import tkinter as tk
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tkinter import ttk
from typing import Callable, Iterable, Mapping

import customtkinter as ctk
from PIL import Image, ImageTk

from config import ASSETS_DIR

from . import effects, surfaces, theme
from .imagenes_remotas import ruta_imagen_producto
from .motion import Animador

PLACEHOLDER = ASSETS_DIR / "img/productos/placeholder.svg"


def _color_fondo(estilo: str) -> str:
    return theme.SURFACE if estilo.startswith("Card") or estilo == "Alt.TFrame" else theme.BG


# [POO] Clase que encapsula el diccionario de caché de miniaturas para que Tk
# mantenga vivas las referencias de las imágenes.
class ImagenCache:
    """Load and cache product thumbnails so Tk keeps the references alive."""

    def __init__(self, base: Path = ASSETS_DIR) -> None:
        self.base = base
        self._cache: dict[tuple[str, tuple[int, int]], ImageTk.PhotoImage] = {}

    def cargar(self, relativa: str, size: tuple[int, int]) -> ImageTk.PhotoImage | None:
        key = (relativa or "", size)
        if key in self._cache:
            return self._cache[key]
        if not relativa:
            return None
        path = ruta_imagen_producto(relativa)
        if path is None or not path.is_file() or path.suffix.lower() == ".svg":
            return None
        try:
            with Image.open(path) as image:
                copia = image.convert("RGB")
                proporcion = max(size[0] / copia.width, size[1] / copia.height)
                escalada = copia.resize(
                    (max(1, round(copia.width * proporcion)), max(1, round(copia.height * proporcion))),
                    Image.LANCZOS,
                )
                izq = max(0, (escalada.width - size[0]) // 2)
                arriba = max(0, (escalada.height - size[1]) // 2)
                recorte = escalada.crop((izq, arriba, izq + size[0], arriba + size[1]))
                photo = ImageTk.PhotoImage(recorte)
        except (OSError, ValueError):
            return None
        self._cache[key] = photo
        return photo


class Tarjeta(ttk.Frame):
    """Rounded surface; children keep using the frame's padding normally."""

    def __init__(self, master, **kwargs) -> None:
        kwargs.pop("style", None)
        kwargs.setdefault("padding", theme.PAD)
        padding = kwargs["padding"]
        if isinstance(padding, (int, float)):
            izquierda = arriba = derecha = abajo = int(padding)
        else:
            valores = [int(valor) for valor in padding]
            if len(valores) == 1:
                izquierda = arriba = derecha = abajo = valores[0]
            elif len(valores) == 2:
                izquierda = derecha = valores[0]
                arriba = abajo = valores[1]
            elif len(valores) == 3:
                izquierda, arriba, derecha = valores
                abajo = valores[1]
            else:
                izquierda, arriba, derecha, abajo = valores[:4]
        super().__init__(master, style="TFrame", **kwargs)
        self._lienzo = tk.Canvas(self, bg=theme.BG, highlightthickness=0, bd=0)
        self._lienzo.place(
            x=-izquierda,
            y=-arriba,
            relwidth=1,
            relheight=1,
            width=izquierda + derecha,
            height=arriba + abajo,
        )
        self._lienzo.tk.call("lower", self._lienzo._w)
        self._imagen = None
        self._redibujo = None
        self._ancho = 0
        self._alto = 0
        self.bind("<Configure>", self._programar_fondo, add="+")
        self.bind("<Destroy>", self._al_cerrar, add="+")

    def _al_cerrar(self, event=None) -> None:
        if event is not None and event.widget is not self:
            return
        if self._redibujo is not None:
            try:
                self.after_cancel(self._redibujo)
            except tk.TclError:
                pass
            self._redibujo = None

    def _programar_fondo(self, event=None) -> None:
        if event is not None and event.widget is not self:
            return
        ancho = self.winfo_width()
        alto = self.winfo_height()
        if ancho <= 1 or alto <= 1:
            return
        if ancho == self._ancho and alto == self._alto:
            return
        self._ancho = ancho
        self._alto = alto
        if self._redibujo is not None:
            try:
                self.after_cancel(self._redibujo)
            except tk.TclError:
                pass
        self._redibujo = self.after(40, self._redibujar)

    def _redibujar(self) -> None:
        self._redibujo = None
        if not self.winfo_exists() or self._ancho <= 1 or self._alto <= 1:
            return
        imagen = effects.superficie_redondeada(
            self._ancho,
            self._alto,
            radio=theme.RADIUS_LG,
            relleno=theme.SURFACE,
            sombra=True,
            margen=8,
        )
        self._imagen = ImageTk.PhotoImage(imagen)
        self._lienzo.delete("all")
        self._lienzo.create_image(0, 0, image=self._imagen, anchor="nw")


# [POO] Botón que hereda de CTkButton y traduce los nombres de estilo ttk a la
# configuración de CustomTkinter, con animación de color al pasar el cursor.
class Boton(ctk.CTkButton):
    """CustomTkinter button that understands the existing ttk style names."""

    _ESTILOS = {
        "Accent.TButton": dict(
            fg_color=theme.ACCENT,
            hover_color=theme.ACCENT_DARK,
            text_color=theme.SURFACE,
            height=42,
        ),
        "Ghost.TButton": dict(
            fg_color=theme.SURFACE,
            hover_color=theme.SURFACE_ALT,
            text_color=theme.INK,
            border_width=1,
            border_color=theme.BORDER,
            height=38,
        ),
        "Danger.TButton": dict(
            fg_color="#FBEAEA",
            hover_color="#F5D6D6",
            text_color=theme.WARN,
            height=38,
        ),
        "WhatsApp.TButton": dict(
            fg_color=theme.WHATSAPP,
            hover_color=theme.WHATSAPP_DARK,
            text_color=theme.SURFACE,
            height=42,
        ),
        "Link.TButton": dict(
            fg_color=theme.SURFACE,
            bg_color=theme.SURFACE,
            hover_color=theme.SURFACE_ALT,
            text_color=theme.ACCENT_DARK,
            height=28,
            corner_radius=6,
        ),
        "Nav.TButton": dict(
            fg_color="transparent",
            hover_color=theme.SURFACE_ALT,
            text_color=theme.MUTED,
            height=32,
            corner_radius=8,
        ),
        "NavActive.TButton": dict(
            fg_color=theme.ACCENT_SOFT,
            hover_color=theme.ACCENT_SOFT,
            text_color=theme.ACCENT_DARK,
            height=32,
            corner_radius=8,
        ),
        "FooterLink.TButton": dict(
            fg_color="transparent",
            hover_color="#3A2C20",
            text_color="#E9DFD2",
            height=28,
            corner_radius=6,
        ),
    }

    _TAMANOS = {
        "sm": (32, 10),
        "md": (38, 11),
        "lg": (46, 12),
    }

    _CON_TWEEN = {"Accent.TButton", "Ghost.TButton", "Danger.TButton", "WhatsApp.TButton"}

    def __init__(self, master, *, style: str = "TButton", **kwargs) -> None:
        ajustes = {
            "corner_radius": 10,
            "border_width": 0,
            "font": theme.fuentes()["bold"],
        }
        ajustes.update(self._ESTILOS.get(style, {}))
        tamano = kwargs.pop("tamano", None)
        if tamano in self._TAMANOS:
            alto, letra = self._TAMANOS[tamano]
            ajustes["height"] = alto
            ajustes["font"] = (theme.fuentes()["base"][0], letra, "bold")
        ajustes.update(kwargs)
        self._base_fg = ajustes.get("fg_color")
        self._hover_fg = ajustes.get("hover_color")
        self._con_tween = style in self._CON_TWEEN and self._base_fg and self._hover_fg
        if self._con_tween:
            ajustes["hover_color"] = self._base_fg
        super().__init__(master, **ajustes)
        self._color_actual = self._base_fg
        self._animador = Animador(self)
        self.bind("<Destroy>", self._al_cerrar, add="+")
        if self._con_tween:
            self.bind("<Enter>", self._entrar, add="+")
            self.bind("<Leave>", self._salir, add="+")

    def _al_cerrar(self, event=None) -> None:
        if event is not None and event.widget is not self:
            return
        self._animador.cancelar()

    def _entrar(self, _event=None) -> None:
        if str(self.cget("state")) == "disabled":
            return
        self._animar_hover(self._hover_fg)

    def _salir(self, _event=None) -> None:
        self._animar_hover(self._base_fg)

    def _animar_hover(self, destino) -> None:
        if destino is None or not self.winfo_exists():
            return
        origen = self._color_actual or self._base_fg
        self._color_actual = destino
        self._animador.color(
            lambda color: self.configure(fg_color=color),
            origen,
            destino,
            duracion=theme.TOKENS.motion_fast,
        )


class Selector(ctk.CTkOptionMenu):
    """Option menu with the get/set/bind surface used by the screens."""

    def __init__(self, master, *, values=(" ",), width: int = 140, **kwargs) -> None:
        self._callback = None
        kwargs.pop("state", None)
        kwargs.pop("height", None)
        super().__init__(
            master,
            values=list(values) or [" "],
            width=max(width * 8, 120),
            height=40,
            corner_radius=10,
            fg_color=theme.SURFACE,
            button_color=theme.SURFACE_ALT,
            button_hover_color=theme.BORDER,
            text_color=theme.INK,
            dropdown_fg_color=theme.SURFACE,
            dropdown_hover_color=theme.ACCENT_SOFT,
            dropdown_text_color=theme.INK,
            font=theme.fuentes()["base"],
            dropdown_font=theme.fuentes()["base"],
            command=self._seleccionado,
            **kwargs,
        )

    def _seleccionado(self, valor: str) -> None:
        if self._callback is None:
            return
        evento = type("EventoSeleccion", (), {"widget": self, "value": valor})()
        self._callback(evento)

    def bind(self, sequence=None, func=None, add=None):
        if sequence == "<<ComboboxSelected>>":
            self._callback = func
            return None
        return super().bind(sequence, func, add)


class Campo(ctk.CTkFrame):
    def __init__(
        self,
        master,
        etiqueta: str,
        *,
        valor: str = "",
        show: str | None = None,
        ancho: int | None = None,
        estilo_etiqueta: str = "Muted.TLabel",
        estilo_fondo: str = "TFrame",
    ) -> None:
        fondo = _color_fondo(estilo_fondo)
        super().__init__(master, fg_color=fondo, bg_color=fondo)
        ttk.Label(self, text=etiqueta, style=estilo_etiqueta).pack(anchor="w", pady=(0, 4))
        self.var = tk.StringVar(value=valor)
        self.entry = ctk.CTkEntry(
            self,
            textvariable=self.var,
            show=show,
            height=40,
            corner_radius=10,
            fg_color=theme.SURFACE,
            bg_color=fondo,
            border_width=1,
            border_color=theme.BORDER,
            text_color=theme.INK,
            font=theme.fuentes()["base"],
        )
        if ancho:
            self.entry.configure(width=max(ancho * 9, 80))
        self.entry.pack(fill="x")
        self.entry.bind(
            "<FocusIn>", lambda _evento: self.entry.configure(border_color=theme.ACCENT)
        )
        self.entry.bind(
            "<FocusOut>", lambda _evento: self.entry.configure(border_color=theme.BORDER)
        )
        self.error = ttk.Label(self, text="", style="Error.TLabel", wraplength=320)

    def get(self) -> str:
        return self.var.get()

    def set(self, valor: object) -> None:
        self.var.set("" if valor is None else str(valor))

    def focus(self) -> None:
        self.entry.focus_set()

    def marcar_error(self, mensaje: str = "") -> None:
        self.error.configure(text=mensaje)
        if mensaje:
            self.error.pack(anchor="w", pady=(4, 0))
        else:
            self.error.pack_forget()


class ScrollableFrame(ttk.Frame):
    """Vertically scrollable container with a ``contenido`` child frame."""

    def __init__(self, master, *, fondo: str = theme.BG) -> None:
        super().__init__(master, style="TFrame")
        self.canvas = tk.Canvas(self, bg=fondo, highlightthickness=0, bd=0)
        self.scrollbar = ctk.CTkScrollbar(
            self,
            orientation="vertical",
            command=self.canvas.yview,
            fg_color=fondo,
            button_color=theme.BORDER,
            button_hover_color=theme.MUTED,
            width=12,
        )
        self.contenido = ttk.Frame(self.canvas, style="TFrame")
        self._window = self.canvas.create_window((0, 0), window=self.contenido, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        self.contenido.bind("<Configure>", self._ajustar_region)
        self.canvas.bind("<Configure>", self._ajustar_ancho)
        self.canvas.bind("<Enter>", self._activar_rueda)
        self.canvas.bind("<Leave>", self._desactivar_rueda)

    def _ajustar_region(self, _event=None) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _ajustar_ancho(self, event) -> None:
        self.canvas.itemconfigure(self._window, width=event.width)

    def _activar_rueda(self, _event=None) -> None:
        self.canvas.bind_all("<MouseWheel>", self._rueda)
        self.canvas.bind_all("<Button-4>", lambda _e: self.canvas.yview_scroll(-1, "units"))
        self.canvas.bind_all("<Button-5>", lambda _e: self.canvas.yview_scroll(1, "units"))

    def _desactivar_rueda(self, _event=None) -> None:
        self.canvas.unbind_all("<MouseWheel>")
        self.canvas.unbind_all("<Button-4>")
        self.canvas.unbind_all("<Button-5>")

    def _rueda(self, event) -> None:
        delta = -1 if event.delta > 0 else 1
        self.canvas.yview_scroll(delta, "units")

    def ir_arriba(self) -> None:
        self.canvas.yview_moveto(0)


class AreaTexto(ttk.Frame):
    def __init__(
        self,
        master,
        etiqueta: str,
        *,
        alto: int = 4,
        estilo_etiqueta: str = "Muted.TLabel",
        estilo_fondo: str = "TFrame",
    ) -> None:
        super().__init__(master, style=estilo_fondo)
        ttk.Label(self, text=etiqueta, style=estilo_etiqueta).pack(anchor="w", pady=(0, 4))
        self.texto = ctk.CTkTextbox(
            self,
            height=max(alto * 26, 70),
            wrap="word",
            corner_radius=10,
            border_width=1,
            border_color=theme.BORDER,
            fg_color=theme.SURFACE,
            text_color=theme.INK,
            font=theme.fuentes()["base"],
        )
        self.texto.pack(fill="both", expand=True)
        self.texto.bind(
            "<FocusIn>", lambda _e: self.texto.configure(border_color=theme.ACCENT)
        )
        self.texto.bind(
            "<FocusOut>", lambda _e: self.texto.configure(border_color=theme.BORDER)
        )

    def get(self) -> str:
        return self.texto.get("1.0", "end").strip()

    def set(self, valor: object) -> None:
        self.texto.delete("1.0", "end")
        if valor:
            self.texto.insert("1.0", str(valor))


class Tabla(ctk.CTkFrame):
    """Treeview with rounded frame, scrollbars, sorting and row hover."""

    def __init__(
        self,
        master,
        columnas: Mapping[str, tuple[str, int]],
        *,
        alto: int = 12,
        texto_vacio: str = "Sin resultados para mostrar.",
    ) -> None:
        super().__init__(
            master,
            fg_color=theme.SURFACE,
            corner_radius=0,
            border_width=0,
            width=0,
            height=0,
        )
        keys = tuple(columnas)
        self._columnas = dict(columnas)
        self._numericas = tuple(self._es_numerica(columnas[k][0]) for k in keys)
        self._filas: list[tuple[str, tuple]] = []
        self._orden_columna: str | None = None
        self._orden_inverso = False
        self._fila_hover: str | None = None
        self._texto_vacio = texto_vacio

        self.tree = ttk.Treeview(
            self, columns=keys, show="headings", height=alto, selectmode="browse"
        )
        for indice, key in enumerate(keys):
            titulo, ancho = columnas[key]
            if titulo.strip().casefold() == "fecha":
                ancho = max(ancho, 150)
            numerica = self._numericas[indice]
            alineacion = "e" if numerica else "w"
            self.tree.heading(
                key,
                text=f"{titulo}{self._PAD}" if numerica else titulo,
                anchor=alineacion,
                command=lambda k=key: self._ordenar(k),
            )
            self.tree.column(key, width=ancho, anchor=alineacion, stretch=True)
        barra = ctk.CTkScrollbar(
            self,
            orientation="vertical",
            command=self.tree.yview,
            fg_color=theme.SURFACE,
            button_color=theme.BORDER,
            button_hover_color=theme.MUTED,
            width=12,
        )
        barra_h = ctk.CTkScrollbar(
            self,
            orientation="horizontal",
            command=self.tree.xview,
            fg_color=theme.SURFACE,
            button_color=theme.BORDER,
            button_hover_color=theme.MUTED,
            height=12,
        )
        self._barra_h = barra_h
        self.tree.configure(
            yscrollcommand=barra.set, xscrollcommand=self._sincronizar_horizontal
        )
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.tree.grid(row=0, column=0, sticky="nsew", padx=(8, 0), pady=(8, 0))
        barra.grid(row=0, column=1, sticky="ns", padx=(4, 4), pady=(8, 0))
        # The horizontal bar stays unmapped until content really overflows, so
        # it never covers rows and its row does not steal height from the table.
        self.tree.tag_configure("hover", background=theme.SURFACE_ALT)
        self.tree.tag_configure("estado_ok", foreground=theme.OK)
        self.tree.tag_configure("estado_warn", foreground=theme.WARN)
        self.tree.tag_configure("estado_amber", foreground="#8A5A00")
        self.tree.bind("<Motion>", self._mover)
        self.tree.bind("<Leave>", lambda _e: self._resaltar(None))

        self._vacio = ctk.CTkLabel(
            self,
            text=texto_vacio,
            fg_color=theme.SURFACE,
            text_color=theme.MUTED,
            font=theme.fuentes()["base"],
        )

    # A single trailing non-breaking space keeps right-aligned numeric cells a
    # few pixels off the column edge without eating their header width.
    _PAD = "\u00a0"

    _NUMERICAS = {
        "precio",
        "stock",
        "cantidad",
        "cant.",
        "subtotal",
        "total",
        "ventas",
        "esperado",
        "contado",
        "diferencia",
        "productos",
        "stock final",
        "monto",
    }
    _OK = {"COMPLETADA", "ACTIVO", "DISPONIBLE", "LISTO", "ENTREGADO", "COMPLETA", "OK"}
    _WARN = {"ANULADA", "INACTIVO", "AGOTADO", "CANCELADO", "VENCIDO"}
    _AMBER = {"PENDIENTE", "EN PREPARACION", "BAJO", "STOCK BAJO"}

    @classmethod
    def _es_numerica(cls, titulo: str) -> bool:
        return titulo.strip().casefold() in cls._NUMERICAS

    def _etiqueta_estado(self, valores: Iterable) -> str | None:
        textos = [str(valor).strip().upper().replace("_", " ") for valor in valores]
        # Only exception states tint a whole row; positive/OK states stay INK.
        if any(texto in self._WARN for texto in textos):
            return "estado_warn"
        if any(texto in self._AMBER for texto in textos):
            return "estado_amber"
        # Low stock (0 < stock < 5) uses the amber tint.
        for indice, (titulo, _ancho) in enumerate(self._columnas.values()):
            if titulo.strip().casefold() not in {"stock", "stock final"}:
                continue
            if indice >= len(textos):
                continue
            try:
                cantidad = float(textos[indice].replace("$", "").replace(" ", ""))
            except ValueError:
                continue
            if 0 < cantidad < 5:
                return "estado_amber"
        return None

    def _sincronizar_horizontal(self, primero=None, ultimo=None) -> None:
        if primero is None or ultimo is None:
            primero, ultimo = self.tree.xview()
        self._barra_h.set(primero, ultimo)
        desborda = float(primero) > 0.001 or float(ultimo) < 0.999
        if desborda:
            if not self._barra_h.winfo_manager():
                self._barra_h.grid(
                    row=1, column=0, sticky="ew", padx=(8, 0), pady=(4, 4)
                )
        elif self._barra_h.winfo_manager():
            self._barra_h.grid_remove()

    def _resaltar(self, iid: str | None) -> None:
        if iid == self._fila_hover:
            return
        if self._fila_hover and self.tree.exists(self._fila_hover):
            etiquetas = tuple(t for t in self.tree.item(self._fila_hover, "tags") if t != "hover")
            self.tree.item(self._fila_hover, tags=etiquetas)
        self._fila_hover = iid if iid and self.tree.exists(iid) else None
        if self._fila_hover:
            etiquetas = tuple(self.tree.item(self._fila_hover, "tags"))
            self.tree.item(self._fila_hover, tags=etiquetas + ("hover",))

    def _mover(self, event) -> None:
        self._resaltar(self.tree.identify_row(event.y) or None)

    def _ordenar(self, columna: str) -> None:
        columnas = tuple(self.tree["columns"])
        if columna not in columnas or not self._filas:
            return
        indice = columnas.index(columna)
        self._orden_inverso = (
            not self._orden_inverso if self._orden_columna == columna else False
        )
        self._orden_columna = columna
        filas = sorted(
            self._filas,
            key=lambda fila: _clave_orden(fila[1][indice]),
            reverse=self._orden_inverso,
        )
        self._pintar(filas)

    def _pintar(self, filas: Iterable[tuple[str, tuple]] | None = None) -> None:
        self.tree.delete(*self.tree.get_children())
        self._fila_hover = None
        visibles = list(self._filas if filas is None else filas)
        for iid, valores in visibles:
            etiqueta = self._etiqueta_estado(valores)
            tags = (etiqueta,) if etiqueta else ()
            mostrados = tuple(
                f"{valor}{self._PAD}"
                if numerica and valor not in (None, "")
                else valor
                for valor, numerica in zip(valores, self._numericas)
            )
            self.tree.insert("", "end", iid=iid, values=mostrados, tags=tags)
        if visibles:
            self._vacio.place_forget()
        else:
            self._vacio.place(relx=0.5, rely=0.5, anchor="center")
        self.after_idle(self._sincronizar_horizontal_seguro)

    def _sincronizar_horizontal_seguro(self) -> None:
        try:
            if self.winfo_exists():
                self._sincronizar_horizontal()
        except tk.TclError:
            pass

    def cargar(self, filas: Iterable[tuple[str, tuple]]) -> None:
        self._filas = list(filas)
        self._orden_columna = None
        self._orden_inverso = False
        self._pintar()

    def limpiar(self) -> None:
        self._filas = []
        self._pintar()

    def seleccion(self) -> str | None:
        seleccion = self.tree.selection()
        return seleccion[0] if seleccion else None


# [Funcional] Función pura que deriva una clave ordenable (fecha o número) a partir
# del texto de una celda, para usar con sorted(key=...).
def _clave_orden(valor) -> tuple:
    texto = str(valor).strip()
    for formato in ("%d/%m/%Y %H:%M", "%d/%m/%Y"):
        try:
            return (0, datetime.strptime(texto, formato).timestamp())
        except ValueError:
            pass
    limpio = texto.replace("$", "").replace(" ", "")
    if "," in limpio and "." in limpio:
        limpio = limpio.replace(".", "").replace(",", ".")
    elif "," in limpio:
        limpio = limpio.replace(",", ".")
    try:
        return (0, float(Decimal(limpio)))
    except (InvalidOperation, ValueError):
        return (1, texto.casefold())

def imagen_en_canvas(
    canvas: tk.Canvas,
    photo: ImageTk.PhotoImage | None,
    *,
    texto: str = "",
) -> None:
    ancho = canvas.winfo_width()
    if ancho <= 1:
        ancho = int(canvas.cget("width")) or 200
    alto = canvas.winfo_height()
    if alto <= 1:
        alto = int(canvas.cget("height")) or 120
    canvas.delete("all")
    if photo is not None:
        canvas.create_image(ancho // 2, alto // 2, image=photo)
    else:
        canvas.create_rectangle(0, 0, ancho, alto, fill=theme.SURFACE_ALT, outline="")
        canvas.create_text(
            ancho // 2,
            alto // 2,
            text=(texto or "?")[:1].upper(),
            fill=theme.ACCENT_DARK,
            font=theme.fuentes()["h1"],
        )


class TarjetaProducto(ttk.Frame):
    def __init__(
        self,
        master,
        app,
        producto,
        *,
        on_ver: Callable[[int], None],
        on_agregar: Callable[[int], None],
        ancho_imagen: int = 220,
        alto_imagen: int = 120,
    ) -> None:
        super().__init__(master, style="TFrame", padding=14)
        self.producto = producto
        self.columnconfigure(0, weight=1)
        self.fondo = ctk.CTkFrame(
            self,
            fg_color=theme.SURFACE,
            bg_color=theme.BG,
            corner_radius=theme.RADIUS,
            border_width=1,
            border_color=theme.BORDER,
            width=0,
            height=0,
        )
        self.fondo.place(x=-14, y=-14)
        self.fondo.lower()
        self.bind(
            "<Configure>",
            lambda e: self.fondo.configure(width=e.width, height=e.height),
            add="+",
        )

        canvas = tk.Canvas(
            self,
            width=ancho_imagen,
            height=alto_imagen,
            bg=theme.SURFACE_ALT,
            highlightthickness=0,
            bd=0,
        )
        imagen_en_canvas(
            canvas,
            app.imagenes.cargar(producto.imagen, (ancho_imagen, alto_imagen)),
            texto=producto.nombre,
        )
        canvas.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        canvas.configure(cursor="hand2")

        def ajustar(event) -> None:
            if event.width > 1:
                imagen_en_canvas(
                    canvas,
                    app.imagenes.cargar(producto.imagen, (event.width, alto_imagen)),
                    texto=producto.nombre,
                )

        canvas.bind("<Configure>", ajustar)
        canvas.bind("<Button-1>", lambda _e: on_ver(producto.id))
        canvas.bind("<Enter>", lambda _e: self.fondo.configure(border_color=theme.ACCENT), add="+")
        canvas.bind("<Leave>", lambda _e: self.fondo.configure(border_color=theme.BORDER), add="+")

        titulo = ttk.Label(
            self, text=producto.nombre, style="CardH3.TLabel", wraplength=ancho_imagen
        )
        titulo.grid(row=1, column=0, columnspan=2, sticky="w")
        titulo.configure(cursor="hand2")
        titulo.bind("<Button-1>", lambda _e: on_ver(producto.id))

        ttk.Label(self, text=producto.categoria.title(), style="CardMuted.TLabel").grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(2, 8)
        )
        ttk.Label(
            self, text=theme_fmt(producto.precio), style="Price.TLabel"
        ).grid(row=3, column=0, sticky="w")
        estado = f"{producto.stock} disp." if producto.disponible else "Agotado"
        ttk.Label(
            self,
            text=estado,
            style="CardMuted.TLabel" if producto.disponible else "Error.TLabel",
        ).grid(row=3, column=1, sticky="e")

        boton = Boton(
            self,
            text="Agregar",
            style="Accent.TButton",
            command=lambda: on_agregar(producto.id),
            state="normal" if producto.disponible else "disabled",
        )
        boton.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(12, 0))


def theme_fmt(precio) -> str:
    from app.services.validacion import formatear_moneda

    return formatear_moneda(precio)


def etiqueta_estado(master, estado: str) -> surfaces.Pildora:
    colores = {
        "COMPLETADA": ("#E4F5E6", "#22662A"),
        "ANULADA": ("#FBE3E3", theme.WARN),
        "PENDIENTE": ("#FFF1D6", "#8A5A00"),
        "EN_PREPARACION": ("#E3EEFF", "#1F4F8A"),
        "LISTO": ("#E4F5E6", "#22662A"),
        "ENTREGADO": ("#E8E8E8", "#4A4A4A"),
        "CANCELADO": ("#FBE3E3", theme.WARN),
    }
    fondo, texto = colores.get(estado, (theme.SURFACE_ALT, theme.MUTED))
    return surfaces.Pildora(
        master,
        estado.replace("_", " ").title(),
        fondo=fondo,
        color=texto,
        bg=theme.SURFACE,
    )


# [POO] Ventana modal base que hereda de CTkToplevel y expone botón primario y
# secundario; los diálogos concretos la extienden.
class DialogoBase(ctk.CTkToplevel):
    """Modal window with a rounded white body and a right-aligned footer."""

    def __init__(self, master, titulo: str, *, ancho: int = 560, alto: int = 560) -> None:
        super().__init__(master, fg_color=theme.BG)
        self.title(titulo)
        self.resizable(False, True)
        self.geometry(f"{ancho}x{alto}")
        self._lienzo = tk.Canvas(self, bg=theme.BG, highlightthickness=0, bd=0)
        self._lienzo.place(x=0, y=0, relwidth=1, relheight=1)
        self._lienzo.tk.call("lower", self._lienzo._w)
        self._imagen = None
        self._redibujo = None
        self.bind("<Configure>", self._programar_fondo, add="+")
        self.bind("<Destroy>", self._al_cerrar, add="+")

        cabecera = ttk.Frame(self, padding=(26, 20, 26, 0), style="Card.TFrame")
        cabecera.pack(fill="x", padx=12, pady=(12, 0))
        ttk.Label(cabecera, text=titulo, style="CardH3.TLabel").pack(anchor="w")

        self.cuerpo = ttk.Frame(self, padding=(26, 14, 26, 0), style="Card.TFrame")
        self.cuerpo.pack(fill="both", expand=True, padx=12)
        self.pie = ttk.Frame(self, padding=(26, 14, 26, 22), style="Card.TFrame")
        self.pie.pack(fill="x", padx=12, pady=(0, 12))
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.after(10, self._preparar)
        self.after(30, self._centrar)
        self.after(0, self._harmonizar_estilos)

    def _programar_fondo(self, event=None) -> None:
        if event is not None and event.widget is not self:
            return
        if self._redibujo is not None:
            try:
                self.after_cancel(self._redibujo)
            except tk.TclError:
                pass
        self._redibujo = self.after(50, self._redibujar_fondo)

    def _redibujar_fondo(self) -> None:
        self._redibujo = None
        if not self.winfo_exists():
            return
        self.update_idletasks()
        ancho, alto = self.winfo_width(), self.winfo_height()
        if ancho <= 1 or alto <= 1:
            return
        imagen = effects.superficie_redondeada(
            ancho,
            alto,
            radio=theme.RADIUS_LG,
            relleno=theme.SURFACE,
            sombra=True,
            margen=12,
        )
        self._imagen = ImageTk.PhotoImage(imagen)
        self._lienzo.delete("all")
        self._lienzo.create_image(0, 0, image=self._imagen, anchor="nw")

    def _al_cerrar(self, event=None) -> None:
        if event is not None and event.widget is not self:
            return
        if self._redibujo is not None:
            try:
                self.after_cancel(self._redibujo)
            except tk.TclError:
                pass
            self._redibujo = None

    def _preparar(self) -> None:
        if not self.winfo_exists():
            return
        padre = self.master.winfo_toplevel()
        if not padre.winfo_exists():
            return
        try:
            self.transient(padre)
            self.grab_set()
        except tk.TclError:
            self.after(50, self._preparar)

    def _centrar(self) -> None:
        if not self.winfo_exists():
            return
        self.update_idletasks()
        ancho = max(self.winfo_width(), self.winfo_reqwidth())
        alto = max(self.winfo_height(), self.winfo_reqheight())
        if (ancho, alto) != (self.winfo_width(), self.winfo_height()):
            self.geometry(f"{ancho}x{alto}")
            self.update_idletasks()
        padre = self.master.winfo_toplevel()
        x = padre.winfo_rootx() + (padre.winfo_width() - ancho) // 2
        y = padre.winfo_rooty() + (padre.winfo_height() - alto) // 2
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    _MAPA_ESTILOS_DIALOGO = {
        "H1.TLabel": "CardH3.TLabel",
        "H3.TLabel": "CardH3.TLabel",
        "Muted.TLabel": "CardMuted.TLabel",
    }

    def _harmonizar_estilos(self) -> None:
        if not self.winfo_exists():
            return
        self._recorrer_estilos(self.cuerpo)

    def _recorrer_estilos(self, padre) -> None:
        for hijo in padre.winfo_children():
            if isinstance(hijo, Campo):
                hijo.configure(fg_color=theme.SURFACE)
            elif isinstance(hijo, ttk.Frame):
                if str(hijo.cget("style")) == "TFrame":
                    hijo.configure(style="Card.TFrame")
            elif isinstance(hijo, ttk.Label):
                estilo = str(hijo.cget("style"))
                if estilo == "Error.TLabel":
                    hijo.configure(style="CardMuted.TLabel", foreground=theme.WARN)
                else:
                    nuevo = self._MAPA_ESTILOS_DIALOGO.get(estilo)
                    if nuevo:
                        hijo.configure(style=nuevo)
            self._recorrer_estilos(hijo)

    def boton(self, texto: str, comando, *, estilo: str = "Accent.TButton") -> Boton:
        boton = Boton(self.pie, text=texto, style=estilo, command=comando)
        secundario = getattr(self, "_boton_secundario", None)
        if secundario is not None and secundario.winfo_exists():
            boton.pack(side="right", padx=(8, 0), before=secundario)
        else:
            boton.pack(side="right", padx=(8, 0))
        self._boton_primario = boton
        return boton

    def boton_secundario(self, texto: str, comando) -> Boton:
        boton = Boton(self.pie, text=texto, style="Ghost.TButton", command=comando)
        primario = getattr(self, "_boton_primario", None)
        if primario is not None and primario.winfo_exists():
            boton.pack(side="right", padx=(8, 0), before=primario)
        else:
            boton.pack(side="right", padx=(8, 0))
        self._boton_secundario = boton
        return boton


class Badge(surfaces.Pildora):
    def __init__(self, master, texto: str, *, fondo: str = theme.ACCENT_SOFT, color: str = theme.ACCENT_DARK) -> None:
        super().__init__(master, texto, fondo=fondo, color=color, bg=theme.SURFACE)


class Tooltip:
    """Lightweight tooltip for any widget that exposes ``bind``."""

    def __init__(self, widget, texto: str, *, retardo: int = 450) -> None:
        self.widget = widget
        self.texto = texto
        self.retardo = retardo
        self._after: str | None = None
        self._ventana: tk.Toplevel | None = None
        widget.bind("<Enter>", self._programar, add="+")
        widget.bind("<Leave>", self._ocultar, add="+")
        widget.bind("<ButtonPress>", self._ocultar, add="+")

    def _programar(self, _event=None) -> None:
        self._cancelar()
        self._after = self.widget.after(self.retardo, self._mostrar)

    def _cancelar(self) -> None:
        if self._after is not None:
            try:
                self.widget.after_cancel(self._after)
            except tk.TclError:
                pass
            self._after = None

    def _mostrar(self) -> None:
        if self._ventana is not None or not self.texto:
            return
        x = self.widget.winfo_rootx() + 12
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        ventana = tk.Toplevel(self.widget)
        ventana.wm_overrideredirect(True)
        ventana.wm_geometry(f"+{x}+{y}")
        tk.Label(
            ventana,
            text=self.texto,
            bg=theme.INK,
            fg=theme.SURFACE,
            font=theme.fuentes()["small"],
            padx=10,
            pady=6,
            justify="left",
        ).pack()
        self._ventana = ventana

    def _ocultar(self, _event=None) -> None:
        self._cancelar()
        if self._ventana is not None:
            self._ventana.destroy()
            self._ventana = None


class Stepper(ctk.CTkFrame):
    """Quantity selector with minus/plus controls and numeric entry."""

    def __init__(
        self,
        master,
        variable: tk.IntVar,
        *,
        maximo: int = 99,
        minimo: int = 1,
        ancho: int = 62,
        estado: str = "normal",
    ) -> None:
        super().__init__(master, fg_color="transparent")
        self.variable = variable
        self.maximo = max(minimo, maximo)
        self.minimo = minimo
        self.menos = Boton(
            self,
            text="−",
            style="Ghost.TButton",
            width=38,
            height=36,
            command=lambda: self._ajustar(-1),
            state=estado,
        )
        self.menos.pack(side="left")
        self.entrada = ctk.CTkEntry(
            self,
            textvariable=variable,
            width=ancho,
            height=36,
            corner_radius=8,
            fg_color=theme.SURFACE,
            border_color=theme.BORDER,
            text_color=theme.INK,
            justify="center",
            font=theme.fuentes()["base"],
            state=estado,
        )
        self.entrada.pack(side="left", padx=6)
        self.mas = Boton(
            self,
            text="+",
            style="Ghost.TButton",
            width=38,
            height=36,
            command=lambda: self._ajustar(1),
            state=estado,
        )
        self.mas.pack(side="left")
        self.entrada.bind("<FocusOut>", self._normalizar)
        self.entrada.bind("<Return>", self._normalizar)

    def get(self) -> int:
        try:
            return int(self.variable.get())
        except (tk.TclError, ValueError):
            return self.minimo

    def set_estado(self, estado: str) -> None:
        for widget in (self.menos, self.entrada, self.mas):
            widget.configure(state=estado)

    def _normalizar(self, _event=None) -> None:
        self.variable.set(max(self.minimo, min(self.maximo, self.get())))

    def _ajustar(self, delta: int) -> None:
        self._normalizar()
        self.variable.set(max(self.minimo, min(self.maximo, self.get() + delta)))


class StatCard(ctk.CTkFrame):
    """KPI card with title, value and optional supporting detail."""

    def __init__(
        self,
        master,
        titulo: str,
        valor: str = "",
        *,
        detalle: str = "",
        acento: str = theme.ACCENT,
    ) -> None:
        super().__init__(
            master,
            fg_color=theme.SURFACE,
            corner_radius=theme.RADIUS,
            border_width=1,
            border_color=theme.BORDER,
            width=0,
            height=0,
        )
        self.contenido = ttk.Frame(self, style="Card.TFrame", padding=18)
        self.contenido.pack(fill="both", expand=True)
        self.acento = tk.Frame(self.contenido, bg=acento, height=4, width=40)
        self.acento.pack(anchor="w", pady=(0, 10))
        self.titulo = ttk.Label(self.contenido, text=titulo, style="CardMuted.TLabel")
        self.titulo.pack(anchor="w")
        self.valor = ttk.Label(self.contenido, text=valor, style="Kpi.TLabel")
        self.valor.pack(anchor="w", pady=(6, 0))
        self.detalle = ttk.Label(self.contenido, text=detalle, style="CardMuted.TLabel")
        if detalle:
            self.detalle.pack(anchor="w", pady=(4, 0))

    def actualizar(self, valor: str, *, detalle: str | None = None) -> None:
        self.valor.configure(text=valor)
        if detalle is not None:
            self.detalle.configure(text=detalle)
            if detalle:
                self.detalle.pack(anchor="w", pady=(4, 0))
            else:
                self.detalle.pack_forget()


class EmptyState(ttk.Frame):
    """Centered empty-state block with an optional action."""

    def __init__(
        self,
        master,
        titulo: str,
        mensaje: str = "",
        *,
        icono: str = "",
        accion: str = "",
        comando=None,
    ) -> None:
        super().__init__(master, style="TFrame")
        if icono:
            circulo = ctk.CTkFrame(
                self,
                width=64,
                height=64,
                corner_radius=32,
                fg_color=theme.ACCENT_SOFT,
            )
            circulo.pack(anchor="center", pady=(0, 12))
            circulo.pack_propagate(False)
            ctk.CTkLabel(
                circulo,
                text=icono,
                text_color=theme.ACCENT_DARK,
                font=(theme.fuentes()["h2"][0], 22, "bold"),
            ).pack(expand=True)
        ttk.Label(self, text=titulo, style="H3.TLabel").pack(anchor="center")
        if mensaje:
            ttk.Label(
                self, text=mensaje, style="Muted.TLabel", wraplength=360, justify="center"
            ).pack(anchor="center", pady=(6, 0))
        if accion and comando is not None:
            Boton(self, text=accion, style="Accent.TButton", command=comando).pack(
                anchor="center", pady=(16, 0)
            )


class Skeleton(ctk.CTkFrame):
    """Pulsing placeholder block used while data is being prepared."""

    def __init__(self, master, *, ancho: int = 220, alto: int = 12) -> None:
        super().__init__(
            master,
            width=ancho,
            height=alto,
            corner_radius=6,
            fg_color=theme.SURFACE_ALT,
            border_width=0,
        )
        self._animador = Animador(self)
        self._vivo = True
        self.bind("<Destroy>", self._detener, add="+")
        self._pulso()

    def _detener(self, _event=None) -> None:
        self._vivo = False
        self._animador.cancelar()

    def _pulso(self) -> None:
        if not self._vivo or not self.winfo_exists():
            return

        def alternar() -> None:
            if not self._vivo or not self.winfo_exists():
                return
            self._animador.color(
                lambda color: self.configure(fg_color=color),
                theme.SURFACE_ALT,
                theme.BORDER,
                duracion=700,
                on_done=lambda: self._animador.color(
                    lambda color: self.configure(fg_color=color),
                    theme.BORDER,
                    theme.SURFACE_ALT,
                    duracion=700,
                    on_done=self._pulso,
                ),
            )

        alternar()
