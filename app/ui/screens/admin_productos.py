"""Admin product management with create/edit dialog and image upload."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

import customtkinter as ctk

from app.domain import DomainError
from app.services import (
    ServicioCategorias,
    ServicioProductos,
    formatear_moneda,
)

from .. import theme
from ..dialogs import confirmar_accion
from ..widgets import AreaTexto, Boton, Campo, DialogoBase, Selector, Tabla, Tarjeta
from .base import Pantalla, encabezado


class ProductoDialogo(DialogoBase):
    def __init__(self, master, app, categorias, producto=None) -> None:
        super().__init__(
            master,
            "Editar producto" if producto else "Nuevo producto",
            ancho=620,
            alto=660,
        )
        self.app = app
        self.producto = producto
        self.categorias = categorias
        self.imagen_origen: str | None = None
        self.archivo = None

        self.columnconfigure(0, weight=1)
        cuerpo = self.cuerpo
        cuerpo.columnconfigure(0, weight=1)

        self.nombre = Campo(cuerpo, "Nombre", valor=producto.nombre if producto else "")
        self.nombre.grid(row=0, column=0, sticky="ew", pady=(0, 10))

        ttk.Label(cuerpo, text="Categoría", style="Muted.TLabel").grid(row=1, column=0, sticky="w")
        self.categoria = Selector(
            cuerpo, width=52, values=[item.nombre for item in categorias]
        )
        self.categoria.grid(row=2, column=0, sticky="ew", pady=(2, 10))
        if producto:
            actual = next(
                (item for item in categorias if item.id == producto.categoria_id), None
            )
            if actual:
                self.categoria.set(actual.nombre)
        elif categorias:
            self.categoria.set(categorias[0].nombre)

        precios = ttk.Frame(cuerpo, style="TFrame")
        precios.grid(row=3, column=0, sticky="ew", pady=(0, 10))
        precios.columnconfigure(0, weight=1)
        precios.columnconfigure(1, weight=1)
        self.precio = Campo(
            precios,
            "Precio",
            valor=f"{producto.precio:.2f}" if producto else "",
        )
        self.precio.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.stock = Campo(
            precios, "Stock", valor=str(producto.stock) if producto else "0"
        )
        self.stock.grid(row=0, column=1, sticky="ew", padx=(8, 0))

        self.descripcion = AreaTexto(cuerpo, "Descripción", alto=3)
        self.descripcion.grid(row=4, column=0, sticky="ew", pady=(0, 10))
        if producto:
            self.descripcion.set(producto.descripcion)
        self.ingredientes = AreaTexto(cuerpo, "Ingredientes", alto=2)
        self.ingredientes.grid(row=5, column=0, sticky="ew", pady=(0, 10))
        if producto:
            self.ingredientes.set(producto.ingredientes)

        self.activo = tk.BooleanVar(value=producto.activo if producto else True)
        ctk.CTkCheckBox(
            cuerpo,
            text="Disponible para venta",
            variable=self.activo,
            fg_color=theme.ACCENT,
            hover_color=theme.ACCENT_DARK,
            text_color=theme.INK,
            font=self.app.fuentes["base"],
            checkbox_width=20,
            checkbox_height=20,
            corner_radius=5,
        ).grid(row=6, column=0, sticky="w", pady=(0, 10))

        imagen = ttk.Frame(cuerpo, style="TFrame")
        imagen.grid(row=7, column=0, sticky="ew")
        self.ruta_label = ttk.Label(
            imagen,
            text=self._ruta_actual(),
            style="Muted.TLabel",
        )
        self.ruta_label.pack(side="left")
        Boton(
            imagen, text="Elegir imagen", style="Ghost.TButton", command=self._elegir
        ).pack(side="right")

        self.error = ttk.Label(cuerpo, text="", style="Error.TLabel", wraplength=520)
        self.error.grid(row=8, column=0, sticky="w", pady=(10, 0))

        self.boton_secundario("Cancelar", self.destroy)
        self.boton("Guardar", self._guardar)

    def _ruta_actual(self) -> str:
        if self.imagen_origen:
            return Path(self.imagen_origen).name
        if self.producto and self.producto.imagen:
            return Path(self.producto.imagen).name
        return "Sin imagen (se usará el marcador)"

    def _elegir(self) -> None:
        archivo = filedialog.askopenfilename(
            parent=self,
            title="Seleccionar imagen",
            filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.webp")],
        )
        if archivo:
            self.imagen_origen = archivo
            self._actualizar_etiqueta()

    def _actualizar_etiqueta(self) -> None:
        self.ruta_label.configure(text=self._ruta_actual())

    def _guardar(self) -> None:
        self.error.configure(text="")
        seleccion = self.categoria.get()
        categoria_id = next(
            (item.id for item in self.categorias if item.nombre == seleccion), None
        )
        datos = dict(
            nombre=self.nombre.get(),
            categoria_id=categoria_id,
            precio=self.precio.get(),
            stock=self.stock.get(),
            descripcion=self.descripcion.get(),
            ingredientes=self.ingredientes.get(),
            activo=self.activo.get(),
            imagen_origen=self.imagen_origen,
            usuario_id=self.app.sesion.usuario_id,
        )
        try:
            with self.app.db.session() as session:
                servicio = ServicioProductos(
                    session, uploads_dir=self.app.config_app.uploads_dir
                )
                if self.producto:
                    servicio.actualizar(self.producto.id, **datos)
                else:
                    servicio.crear(**datos)
        except DomainError as error:
            self.error.configure(text=str(error))
            return
        self.destroy()


class AdminProductosScreen(Pantalla):
    def __init__(self, master, app, **kwargs) -> None:
        super().__init__(master, app, **kwargs)
        self.productos: dict[int, object] = {}
        self._construir()
        self._cargar()

    def _construir(self) -> None:
        cabecera = ttk.Frame(self, style="TFrame")
        cabecera.pack(fill="x", pady=(0, 14))
        encabezado(cabecera, "Productos", "Administra el catálogo y el inventario.").pack(
            side="left"
        )
        acciones = ttk.Frame(cabecera, style="TFrame")
        acciones.pack(side="right")
        Boton(acciones, text="Nuevo", style="Accent.TButton", command=self._nuevo).pack(
            side="left", padx=(0, 8)
        )
        Boton(acciones, text="Editar", style="Ghost.TButton", command=self._editar).pack(
            side="left", padx=(0, 8)
        )
        Boton(
            acciones, text="Activar / desactivar", style="Ghost.TButton", command=self._alternar
        ).pack(side="left", padx=(0, 8))
        Boton(acciones, text="Eliminar", style="Danger.TButton", command=self._eliminar).pack(
            side="left", padx=(0, 8)
        )
        Boton(acciones, text="Actualizar", style="Ghost.TButton", command=self._cargar).pack(
            side="left"
        )

        tarjeta = Tarjeta(self, padding=18)
        tarjeta.pack(fill="both", expand=True)
        self.tabla = Tabla(
            tarjeta,
            {
                "producto": ("Producto", 240),
                "categoria": ("Categoría", 140),
                "precio": ("Precio", 120),
                "stock": ("Stock", 80),
                "estado": ("Estado", 110),
            },
            alto=16,
            texto_vacio="Aún no hay productos.",
        )
        self.tabla.pack(fill="both", expand=True)
        self.tabla.tree.bind("<Double-1>", lambda _e: self._editar())

    def _categorias(self):
        with self.app.db.session() as session:
            return ServicioCategorias(session).listar()

    def _cargar(self) -> None:
        try:
            with self.app.db.session() as session:
                productos = ServicioProductos(
                    session, uploads_dir=self.app.config_app.uploads_dir
                ).listar()
        except DomainError as error:
            self.app.notificar(str(error), "error")
            return
        self.productos = {producto.id: producto for producto in productos}
        self.tabla.cargar(
            [
                (
                    str(producto.id),
                    (
                        producto.nombre,
                        producto.categoria.title(),
                        formatear_moneda(producto.precio),
                        str(producto.stock),
                        "Activo" if producto.activo else "Oculto",
                    ),
                )
                for producto in productos
            ]
        )

    def _seleccionado(self):
        seleccion = self.tabla.seleccion()
        return self.productos.get(int(seleccion)) if seleccion else None

    def _nuevo(self) -> None:
        categorias = self._categorias()
        if not categorias:
            self.app.notificar("Crea primero una categoría.", "error")
            return
        ProductoDialogo(self, self.app, categorias).wait_window()
        self._cargar()

    def _editar(self) -> None:
        producto = self._seleccionado()
        if producto is None:
            self.app.notificar("Selecciona un producto.", "error")
            return
        ProductoDialogo(self, self.app, self._categorias(), producto).wait_window()
        self._cargar()

    def _alternar(self) -> None:
        producto = self._seleccionado()
        if producto is None:
            self.app.notificar("Selecciona un producto.", "error")
            return
        try:
            with self.app.db.session() as session:
                ServicioProductos(
                    session, uploads_dir=self.app.config_app.uploads_dir
                ).alternar_activo(producto.id)
        except DomainError as error:
            self.app.notificar(str(error), "error")
            return
        self._cargar()

    def _eliminar(self) -> None:
        producto = self._seleccionado()
        if producto is None:
            self.app.notificar("Selecciona un producto.", "error")
            return
        if not confirmar_accion(
            self,
            "Eliminar producto",
            f"¿Eliminar «{producto.nombre}»?",
            detalle="Si el producto tiene ventas, se desactivará en lugar de borrarse.",
            texto="Eliminar",
            peligro=True,
        ):
            return
        try:
            with self.app.db.session() as session:
                resultado = ServicioProductos(
                    session, uploads_dir=self.app.config_app.uploads_dir
                ).eliminar(producto.id)
        except DomainError as error:
            self.app.notificar(str(error), "error")
            return
        self.app.notificar(
            "Producto desactivado por tener ventas."
            if resultado == "desactivado"
            else "Producto eliminado.",
            "ok",
        )
        self._cargar()
