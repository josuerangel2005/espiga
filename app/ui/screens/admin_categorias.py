"""Admin category management."""

from __future__ import annotations

from tkinter import ttk

from app.domain import DomainError
from app.services import ServicioCategorias

from ..dialogs import confirmar_accion, pedir_texto
from ..widgets import Boton, Tabla, Tarjeta
from .base import Pantalla, encabezado


class AdminCategoriasScreen(Pantalla):
    def __init__(self, master, app, **kwargs) -> None:
        super().__init__(master, app, **kwargs)
        self.categorias: dict[int, object] = {}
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

        tarjeta = Tarjeta(self, padding=18)
        tarjeta.pack(fill="both", expand=True)
        self.tabla = Tabla(
            tarjeta,
            {"categoria": ("Categoría", 320), "productos": ("Productos", 120)},
            alto=16,
            texto_vacio="Aún no hay categorías.",
        )
        self.tabla.pack(fill="both", expand=True)

    def _cargar(self) -> None:
        try:
            with self.app.db.session() as session:
                categorias = ServicioCategorias(session).listar()
        except DomainError as error:
            self.app.notificar(str(error), "error")
            return
        self.categorias = {categoria.id: categoria for categoria in categorias}
        self.tabla.cargar(
            [
                (
                    str(categoria.id),
                    (categoria.nombre.title(), str(categoria.productos)),
                )
                for categoria in categorias
            ]
        )

    def _seleccionada(self):
        seleccion = self.tabla.seleccion()
        return self.categorias.get(int(seleccion)) if seleccion else None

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
