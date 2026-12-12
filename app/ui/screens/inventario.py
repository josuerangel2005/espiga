"""Inventory screen with manual stock adjustments and movement history."""

from __future__ import annotations

from tkinter import ttk

from app.domain import DomainError
from app.services import ServicioInventario, ServicioProductos
from app.services.validacion import entero_no_negativo, entero_positivo

from ..surfaces import Superficie
from ..widgets import Boton, Campo, DialogoBase, Selector, Tabla
from .base import Pantalla, encabezado


# [POO] Diálogo que hereda de DialogoBase y valida el nuevo stock antes de llamar
# al servicio de inventario.
class AjusteStockDialogo(DialogoBase):
    def __init__(self, master, app, producto) -> None:
        super().__init__(master, "Ajustar stock", ancho=500, alto=350)
        self.app = app
        self.producto = producto
        self.guardado = False
        self.cuerpo.columnconfigure(0, weight=1)
        ttk.Label(
            self.cuerpo, text=producto.nombre, style="H3.TLabel"
        ).grid(row=0, column=0, sticky="w")
        ttk.Label(
            self.cuerpo,
            text=f"Stock actual: {producto.stock} unidades",
            style="Muted.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(0, 14))
        self.stock = Campo(self.cuerpo, "Nuevo stock", valor=str(producto.stock))
        self.stock.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        self.motivo = Campo(self.cuerpo, "Motivo del ajuste")
        self.motivo.grid(row=3, column=0, sticky="ew")
        self.error = ttk.Label(self.cuerpo, text="", style="Error.TLabel", wraplength=420)
        self.error.grid(row=4, column=0, sticky="w", pady=(10, 0))
        self.boton_secundario("Cancelar", self.destroy)
        self.boton("Guardar ajuste", self._guardar)

    def _guardar(self) -> None:
        self.error.configure(text="")
        try:
            nuevo = entero_no_negativo(self.stock.get(), campo="El stock")
            motivo = self.motivo.get().strip()
            if not motivo:
                raise DomainError("Indica el motivo del ajuste.")
            with self.app.db.session() as session:
                ServicioInventario(session).ajustar(
                    self.producto.id,
                    nuevo,
                    motivo,
                    usuario_id=self.app.sesion.usuario_id,
                )
        except DomainError as error:
            self.error.configure(text=str(error))
            return
        self.guardado = True
        self.destroy()


class EntradaMercanciaDialogo(DialogoBase):
    def __init__(self, master, app, productos, producto=None) -> None:
        super().__init__(master, "Entrada de mercancía", ancho=500, alto=400)
        self.app = app
        self.productos = list(productos)
        self.guardado = False
        self.cuerpo.columnconfigure(0, weight=1)
        ttk.Label(
            self.cuerpo, text="Registrar entrada", style="H3.TLabel"
        ).grid(row=0, column=0, sticky="w")
        ttk.Label(
            self.cuerpo,
            text="Suma reposición o producción al stock del producto.",
            style="Muted.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(0, 14))

        etiquetas = []
        for item in self.productos:
            repetidos = sum(1 for otro in self.productos if otro.nombre == item.nombre)
            etiquetas.append(
                f"{item.nombre} (#{item.id})" if repetidos > 1 else item.nombre
            )
        self.etiquetas = dict(zip(etiquetas, self.productos))

        self.producto = Selector(
            self.cuerpo, width=52, values=etiquetas
        )
        self.producto.grid(row=2, column=0, sticky="w", pady=(0, 12))
        if producto is not None:
            seleccion = next(
                (
                    etiqueta
                    for etiqueta, item in self.etiquetas.items()
                    if item.id == producto.id
                ),
                etiquetas[0],
            )
        else:
            seleccion = etiquetas[0]
        self.producto.set(seleccion)

        self.cantidad = Campo(self.cuerpo, "Cantidad", valor="1")
        self.cantidad.grid(row=3, column=0, sticky="ew", pady=(0, 12))
        self.motivo = Campo(self.cuerpo, "Motivo (opcional)")
        self.motivo.grid(row=4, column=0, sticky="ew")
        self.error = ttk.Label(self.cuerpo, text="", style="Error.TLabel", wraplength=420)
        self.error.grid(row=5, column=0, sticky="w", pady=(10, 0))
        self.boton_secundario("Cancelar", self.destroy)
        self.boton("Registrar entrada", self._guardar)

    def _guardar(self) -> None:
        self.error.configure(text="")
        try:
            producto = self.etiquetas.get(self.producto.get())
            if producto is None:
                raise DomainError("Selecciona un producto.")
            cantidad = entero_positivo(self.cantidad.get(), campo="La cantidad")
            with self.app.db.session() as session:
                ServicioInventario(session).registrar_entrada(
                    producto.id,
                    cantidad,
                    self.motivo.get(),
                    usuario_id=self.app.sesion.usuario_id,
                )
        except DomainError as error:
            self.error.configure(text=str(error))
            return
        self.guardado = True
        self.destroy()


# [POO] Tabla que hereda de Tabla y sobrescribe el tinte de filas: los movimientos
# nunca se colorean para no ocultar las excepciones reales.
class TablaMovimientos(Tabla):
    """Movement table that never tints rows.

    Sales are the normal case, so tinting every negative quantity red hides the
    real exceptions. The sign in the Cantidad column is enough; rows stay INK.
    """

    def _etiqueta_estado(self, valores) -> str | None:
        return None


# [POO] Pantalla que hereda de Pantalla y combina el listado de productos con su
# historial de movimientos.
class InventarioScreen(Pantalla):
    def __init__(self, master, app, **kwargs) -> None:
        super().__init__(master, app, **kwargs)
        self.productos: dict[int, object] = {}
        self._construir()
        self._cargar()

    def _construir(self) -> None:
        cabecera = ttk.Frame(self, style="TFrame")
        cabecera.pack(fill="x", pady=(0, 14))
        encabezado(
            cabecera,
            "Inventario",
            "Controla el stock y revisa cada movimiento.",
        ).pack(side="left")
        acciones = ttk.Frame(cabecera, style="TFrame")
        acciones.pack(side="right")
        Boton(
            acciones,
            text="Entrada de mercancía",
            style="Accent.TButton",
            command=self._entrada,
        ).pack(side="left", padx=(0, 8))
        Boton(
            acciones,
            text="Ajustar stock",
            style="Ghost.TButton",
            command=self._ajustar,
        ).pack(side="left", padx=(0, 8))
        Boton(
            acciones,
            text="Actualizar",
            style="Ghost.TButton",
            command=self._cargar,
        ).pack(side="left")

        tarjeta = Superficie(self, padding=16, margen=10)
        tarjeta.pack(fill="x")
        self.tabla = Tabla(
            tarjeta.cuerpo,
            {
                "producto": ("Producto", 280),
                "categoria": ("Categoría", 160),
                "stock": ("Stock", 90),
                "estado": ("Estado", 120),
            },
            alto=6,
            texto_vacio="Aún no hay productos.",
        )
        self.tabla.pack(fill="both", expand=True)
        self.tabla.tree.bind("<<TreeviewSelect>>", lambda _e: self._cargar_movimientos())

        movimientos = Superficie(self, padding=16, margen=10)
        movimientos.pack(fill="both", expand=True, pady=(16, 0))
        ttk.Label(
            movimientos.cuerpo, text="Movimientos recientes", style="CardH3.TLabel"
        ).pack(anchor="w", pady=(0, 10))
        self.tabla_movimientos = TablaMovimientos(
            movimientos.cuerpo,
            {
                "fecha": ("Fecha", 132),
                "producto": ("Producto", 180),
                "tipo": ("Tipo", 96),
                "cantidad": ("Cantidad", 84),
                "stock": ("Stock final", 92),
                "motivo": ("Motivo", 180),
                "usuario": ("Usuario", 120),
            },
            alto=5,
            texto_vacio="Selecciona un producto para ver sus movimientos.",
        )
        self.tabla_movimientos.pack(fill="both", expand=True)

    def _cargar(self) -> None:
        with self.app.db.session() as session:
            productos = ServicioProductos(
                session, self.app.config_app.uploads_dir
            ).listar()
        self.productos = {producto.id: producto for producto in productos}
        filas = []
        for producto in productos:
            if not producto.activo:
                estado = "Inactivo"
            elif producto.disponible:
                estado = "Disponible"
            else:
                estado = "Agotado"
            filas.append(
                (
                    str(producto.id),
                    (
                        producto.nombre,
                        producto.categoria.title(),
                        producto.stock,
                        estado,
                    ),
                )
            )
        self.tabla.cargar(filas)
        self._cargar_movimientos()

    def _seleccionado(self):
        seleccion = self.tabla.seleccion()
        return self.productos.get(int(seleccion)) if seleccion else None

    def _cargar_movimientos(self) -> None:
        producto = self._seleccionado()
        with self.app.db.session() as session:
            movimientos = ServicioInventario(session).movimientos(
                producto.id if producto else None, limit=25
            )
        filas = []
        for movimiento in movimientos:
            signo = "+" if movimiento.cantidad > 0 else ""
            filas.append(
                (
                    str(movimiento.id),
                    (
                        movimiento.fecha.strftime("%d/%m/%Y %H:%M"),
                        movimiento.producto,
                        movimiento.tipo.title(),
                        f"{signo}{movimiento.cantidad}",
                        movimiento.stock_resultante,
                        movimiento.motivo or "",
                        movimiento.usuario or "Sistema",
                    ),
                )
            )
        self.tabla_movimientos.cargar(filas)

    def _ajustar(self) -> None:
        producto = self._seleccionado()
        if producto is None:
            self.app.notificar("Selecciona un producto para ajustar el stock.", "error")
            return
        dialogo = AjusteStockDialogo(self, self.app, producto)
        dialogo.wait_window()
        if dialogo.guardado:
            self.app.notificar("Stock actualizado.", "ok")
            self._cargar()

    def _entrada(self) -> None:
        with self.app.db.session() as session:
            productos = ServicioProductos(
                session, self.app.config_app.uploads_dir
            ).listar()
        if not productos:
            self.app.notificar(
                "No hay productos para registrar una entrada.", "error"
            )
            return
        dialogo = EntradaMercanciaDialogo(
            self, self.app, productos, self._seleccionado()
        )
        dialogo.wait_window()
        if dialogo.guardado:
            self.app.notificar("Entrada registrada.", "ok")
            self._cargar()
