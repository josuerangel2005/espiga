"""Admin category management with a card grid."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from PIL import ImageTk

from app.domain import DomainError
from app.services import ServicioCategorias, ServicioProductos

from .. import effects, theme
from ..dialogs import confirmar_accion, pedir_texto
from ..imagenes_remotas import ruta_imagen_producto
from ..surfaces import Pildora, Superficie
from ..widgets import Boton, ScrollableFrame
from .base import Pantalla, encabezado


# [Funcional] Función pura de pluralización usada para la etiqueta de la tarjeta.
def _plural_productos(cantidad: int) -> str:
    return "1 producto" if cantidad == 1 else f"{cantidad} productos"


# [POO] Tarjeta que hereda de Superficie y reutiliza su lienzo redondeado, añadiendo
# la lógica de selección y el tinte de fondo al pasar el cursor.
class TarjetaCategoria(Superficie):
    """Category card: name, product count and a strip of product thumbnails."""

    ANCHO_MINI = 44
    PADDING = 16
    MARGEN = 10

    def __init__(self, master, categoria, imagenes, on_seleccionar) -> None:
        super().__init__(master, padding=self.PADDING, margen=self.MARGEN)
        self.categoria = categoria
        self._imagenes = list(imagenes)
        self._on_seleccionar = on_seleccionar
        self._seleccionada = False
        self._fotos: list[ImageTk.PhotoImage] = []
        self._fondo = theme.SURFACE

        # The inherited body is a ttk frame with a fixed white style. Replace it
        # with a plain frame so the whole card (body and every child) can follow
        # the hover/selection color without leaving an inner white rectangle.
        self.cuerpo.destroy()
        self.cuerpo = tk.Frame(self, bg=self._fondo)
        self.cuerpo.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=self.MARGEN + self.PADDING,
            pady=self.MARGEN + self.PADDING,
        )

        cuerpo = self.cuerpo
        cuerpo.columnconfigure(0, weight=1)

        self._cabecera = tk.Frame(cuerpo, bg=self._fondo)
        cabecera = self._cabecera
        cabecera.grid(row=0, column=0, sticky="ew")
        cabecera.columnconfigure(0, weight=1)
        self.nombre = tk.Label(
            cabecera,
            text=categoria.nombre.title(),
            bg=self._fondo,
            fg=theme.INK,
            font=theme.fuentes()["h3"],
            anchor="w",
            justify="left",
            wraplength=200,
        )
        self.nombre.grid(row=0, column=0, sticky="w")
        self.pildora = Pildora(
            cabecera,
            _plural_productos(categoria.productos),
            fondo=theme.BORDER,
            color=theme.MUTED,
            bg=self._fondo,
        )
        self.pildora.grid(row=0, column=1, sticky="e", padx=(8, 0))

        self.tira = tk.Frame(cuerpo, bg=self._fondo)
        self.tira.grid(row=1, column=0, sticky="w", pady=(12, 0))
        self._lienzos: list[tk.Canvas] = []
        self._vacio: tk.Label | None = None
        if self._imagenes:
            for relativa in self._imagenes[:4]:
                lienzo = tk.Canvas(
                    self.tira,
                    width=self.ANCHO_MINI,
                    height=self.ANCHO_MINI,
                    bg=self._fondo,
                    highlightthickness=0,
                    bd=0,
                )
                foto = ImageTk.PhotoImage(
                    effects.miniatura(
                        ruta_imagen_producto(relativa),
                        (self.ANCHO_MINI, self.ANCHO_MINI),
                        radio=10,
                    )
                )
                self._fotos.append(foto)
                lienzo.create_image(0, 0, anchor="nw", image=foto)
                lienzo.pack(side="left", padx=(0, 6))
                self._lienzos.append(lienzo)
                self._enlazar_click(lienzo)
        else:
            self._vacio = tk.Label(
                self.tira,
                text="Sin productos",
                bg=self._fondo,
                fg=theme.MUTED,
                font=theme.fuentes()["small"],
            )
            self._vacio.pack(side="left")

        self._enlazar_click(self)
        self._enlazar_click(cabecera)
        self._enlazar_click(self.nombre)
        self._enlazar_click(self.pildora)
        self._enlazar_click(self.tira)

        for widget in (self, cabecera, self.nombre, self.pildora, self.tira):
            widget.bind("<Enter>", self._entrar, add="+")
            widget.bind("<Leave>", self._salir, add="+")

    def _enlazar_click(self, widget) -> None:
        widget.configure(cursor="hand2")
        widget.bind("<Button-1>", lambda _event: self._on_seleccionar(self.categoria.id))

    def _fijar_fondo(self, color: str) -> None:
        """Retint the card background and every inner child as one surface."""

        self._fondo = color
        self._relleno = color
        # Repaint the outer surface right away instead of waiting for the
        # 60 ms debounce; otherwise hover briefly shows a white card with a
        # tinted inner rectangle.
        if self._tarea is not None:
            try:
                self.after_cancel(self._tarea)
            except tk.TclError:
                pass
            self._tarea = None
        self._redibujar()
        self.cuerpo.configure(bg=color)
        self._cabecera.configure(bg=color)
        self.nombre.configure(bg=color)
        self.pildora.configure(bg=color)
        self.tira.configure(bg=color)
        for lienzo in self._lienzos:
            lienzo.configure(bg=color)
        if self._vacio is not None:
            self._vacio.configure(bg=color)

    def _entrar(self, _event=None) -> None:
        if not self._seleccionada:
            self._fijar_fondo(theme.SURFACE_ALT)

    def _salir(self, _event=None) -> None:
        if not self._seleccionada:
            self._fijar_fondo(theme.SURFACE)

    def marcar(self, seleccionada: bool) -> None:
        self._seleccionada = seleccionada
        self._fijar_fondo(theme.ACCENT_SOFT if seleccionada else theme.SURFACE)


# [POO] Pantalla que hereda de Pantalla y orquesta el CRUD de categorías a través
# de los servicios, refrescando la rejilla tras cada cambio.
class AdminCategoriasScreen(Pantalla):
    COLUMNAS = 3

    def __init__(self, master, app, **kwargs) -> None:
        super().__init__(master, app, **kwargs)
        self.categorias: dict[int, object] = {}
        self._seleccionada_id: int | None = None
        self._tarjetas: list[TarjetaCategoria] = []
        self._construir()
        self._cargar()

    def _construir(self) -> None:
        cabecera = ttk.Frame(self, style="TFrame")
        cabecera.pack(fill="x", pady=(0, 14))
        encabezado(cabecera, "Categorías", "Organiza los productos del catálogo.").pack(
            side="left"
        )
        acciones = ttk.Frame(cabecera, style="TFrame")
        acciones.pack(side="right")
        Boton(acciones, text="Nueva", style="Accent.TButton", command=self._nueva).pack(
            side="left", padx=(0, 8)
        )
        Boton(acciones, text="Renombrar", style="Ghost.TButton", command=self._renombrar).pack(
            side="left", padx=(0, 8)
        )
        Boton(acciones, text="Eliminar", style="Danger.TButton", command=self._eliminar).pack(
            side="left", padx=(0, 8)
        )
        Boton(acciones, text="Actualizar", style="Ghost.TButton", command=self._cargar).pack(
            side="left"
        )

        scroll = ScrollableFrame(self)
        scroll.pack(fill="both", expand=True)
        self._scroll = scroll
        self._grid = ttk.Frame(scroll.contenido, style="TFrame")
        self._grid.pack(fill="both", expand=True)
        for columna in range(self.COLUMNAS):
            self._grid.columnconfigure(columna, weight=1, uniform="categoria")

    def _cargar(self) -> None:
        try:
            with self.app.db.session() as session:
                categorias = ServicioCategorias(session).listar()
                productos = ServicioProductos(
                    session, uploads_dir=self.app.config_app.uploads_dir
                ).listar()
        except DomainError as error:
            self.app.notificar(str(error), "error")
            return

        por_categoria: dict[int, list[str]] = {}
        for producto in productos:
            if producto.imagen:
                por_categoria.setdefault(producto.categoria_id, []).append(producto.imagen)

        self.categorias = {categoria.id: categoria for categoria in categorias}
        if self._seleccionada_id not in self.categorias:
            self._seleccionada_id = None

        for hijo in self._grid.winfo_children():
            hijo.destroy()
        self._tarjetas = []

        if not categorias:
            ttk.Label(
                self._grid, text="Aún no hay categorías.", style="Muted.TLabel"
            ).grid(row=0, column=0, sticky="w", padx=8, pady=8)
            return

        for indice, categoria in enumerate(categorias):
            fila, columna = divmod(indice, self.COLUMNAS)
            tarjeta = TarjetaCategoria(
                self._grid,
                categoria,
                por_categoria.get(categoria.id, []),
                self._seleccionar,
            )
            tarjeta.grid(row=fila, column=columna, sticky="nsew", padx=4, pady=4)
            tarjeta.marcar(categoria.id == self._seleccionada_id)
            self._tarjetas.append(tarjeta)

    def _seleccionar(self, categoria_id: int) -> None:
        self._seleccionada_id = categoria_id
        for tarjeta in self._tarjetas:
            tarjeta.marcar(tarjeta.categoria.id == categoria_id)

    def _seleccionada(self):
        if self._seleccionada_id is None:
            return None
        return self.categorias.get(self._seleccionada_id)

    def _nueva(self) -> None:
        nombre = pedir_texto(self, "Nueva categoría", "Nombre de la categoría")
        if not nombre:
            return
        try:
            with self.app.db.session() as session:
                ServicioCategorias(session).crear(nombre)
        except DomainError as error:
            self.app.notificar(str(error), "error")
            return
        self._cargar()

    def _renombrar(self) -> None:
        categoria = self._seleccionada()
        if categoria is None:
            self.app.notificar("Selecciona una categoría.", "error")
            return
        nombre = pedir_texto(
            self,
            "Renombrar categoría",
            "Nuevo nombre",
            valor=categoria.nombre,
        )
        if not nombre:
            return
        try:
            with self.app.db.session() as session:
                ServicioCategorias(session).renombrar(categoria.id, nombre)
        except DomainError as error:
            self.app.notificar(str(error), "error")
            return
        self._cargar()

    def _eliminar(self) -> None:
        categoria = self._seleccionada()
        if categoria is None:
            self.app.notificar("Selecciona una categoría.", "error")
            return
        if not confirmar_accion(
            self,
            "Eliminar categoría",
            f"¿Eliminar «{categoria.nombre}»?",
            detalle="Solo se puede eliminar una categoría sin productos asignados.",
            texto="Eliminar",
            peligro=True,
        ):
            return
        try:
            with self.app.db.session() as session:
                ServicioCategorias(session).eliminar(categoria.id)
        except DomainError as error:
            self.app.notificar(str(error), "error")
            return
        self.app.notificar("Categoría eliminada.", "ok")
        self._cargar()
