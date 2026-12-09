"""Internal point of sale: product lookup, current sale and cash checkout."""

from __future__ import annotations

from decimal import Decimal

from tkinter import ttk

from app.domain import DomainError
from app.services import ServicioCarrito, ServicioCatalogo, ServicioVentas
from app.services.validacion import decimal_no_negativo, formatear_moneda

from ..dialogs import confirmar_accion
from ..widgets import Boton, Campo, DialogoBase, Selector, Tabla, Tarjeta
from .base import Pantalla, encabezado


class ReciboDialogo(DialogoBase):
    def __init__(self, master, venta) -> None:
        super().__init__(master, "Venta registrada", ancho=520, alto=520)
        ttk.Label(
            self.cuerpo,
            text=f"Venta #{venta.id}",
            style="H2.TLabel",
        ).pack(anchor="w")
        ttk.Label(
            self.cuerpo,
            text=f"{venta.fecha:%d/%m/%Y %H:%M} · {venta.vendedor}",
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(2, 14))

        for linea in venta.lineas:
            fila = ttk.Frame(self.cuerpo, style="TFrame")
            fila.pack(fill="x", pady=2)
            ttk.Label(
                fila,
                text=f"{linea.cantidad} × {linea.nombre}",
                style="TLabel",
            ).pack(side="left")
            ttk.Label(
                fila,
                text=formatear_moneda(linea.subtotal),
                style="Muted.TLabel",
            ).pack(side="right")

        ttk.Separator(self.cuerpo, orient="horizontal").pack(fill="x", pady=12)
        total = ttk.Frame(self.cuerpo, style="TFrame")
        total.pack(fill="x")
        ttk.Label(total, text="Total", style="CardH3.TLabel").pack(side="left")
        ttk.Label(total, text=formatear_moneda(venta.total), style="Price.TLabel").pack(
            side="right"
        )
        ttk.Label(
            self.cuerpo,
            text=f"Recibido: {formatear_moneda(venta.monto_recibido)}",
            style="Muted.TLabel",
        ).pack(anchor="e", pady=(6, 0))
        ttk.Label(
            self.cuerpo,
            text=f"Cambio: {formatear_moneda(venta.cambio)}",
            style="CardH3.TLabel",
        ).pack(anchor="e")

        self.boton_secundario("Cerrar", self.destroy)


class CajaScreen(Pantalla):
    def __init__(self, master, app, **kwargs) -> None:
        super().__init__(master, app, **kwargs)
        self._productos = {}
        self._categorias = {}
        self._total_actual = Decimal("0.00")
        self._construir()
        self._cargar_categorias()
        self._buscar()
        self._refrescar_venta()

    def _construir(self) -> None:
        encabezado(
            self,
            "Caja",
            "Selecciona productos, cobra en efectivo y entrega el cambio.",
        ).pack(fill="x", pady=(0, 14))

        cuerpo = ttk.Frame(self, style="TFrame")
        cuerpo.pack(fill="both", expand=True)
        cuerpo.columnconfigure(0, weight=3, uniform="caja")
        cuerpo.columnconfigure(1, weight=2, uniform="caja")
        cuerpo.rowconfigure(0, weight=1)

        izquierda = Tarjeta(cuerpo, padding=18)
        izquierda.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        izquierda.columnconfigure(0, weight=1)
        izquierda.rowconfigure(2, weight=1)

        filtros = ttk.Frame(izquierda, style="Card.TFrame")
        filtros.grid(row=0, column=0, sticky="ew")
        filtros.columnconfigure(0, weight=1)

        self.busqueda = Campo(
            filtros,
            "Buscar producto",
            estilo_fondo="Card.TFrame",
            estilo_etiqueta="CardMuted.TLabel",
        )
        self.busqueda.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.busqueda.entry.bind("<Return>", lambda _e: self._buscar())

        self.categoria = Selector(filtros, values=["Todas las categorías"], width=22)
        self.categoria.grid(row=0, column=1, padx=(0, 8), pady=(22, 0))
        self.categoria.bind("<<ComboboxSelected>>", lambda _e: self._buscar())

        Boton(
            filtros,
            text="Buscar",
            style="Accent.TButton",
            command=self._buscar,
        ).grid(row=0, column=2, pady=(22, 0))

        self.conteo = ttk.Label(izquierda, text="", style="CardMuted.TLabel")
        self.conteo.grid(row=1, column=0, sticky="w", pady=(10, 0))

        self.tabla = Tabla(
            izquierda,
            {
                "producto": ("Producto", 230),
                "categoria": ("Categoría", 130),
                "precio": ("Precio", 110),
                "stock": ("Stock", 80),
            },
            alto=14,
            texto_vacio="No hay productos para mostrar.",
        )
        self.tabla.grid(row=2, column=0, sticky="nsew", pady=(8, 0))
        self.tabla.tree.bind("<Double-1>", lambda _e: self._agregar())

        acciones = ttk.Frame(izquierda, style="Card.TFrame")
        acciones.grid(row=3, column=0, sticky="ew", pady=(12, 0))
        Boton(
            acciones,
            text="Agregar a la venta",
            style="Accent.TButton",
            command=self._agregar,
        ).pack(side="left")
        ttk.Label(
            acciones,
            text="Doble clic en un producto para agregarlo.",
            style="CardMuted.TLabel",
        ).pack(side="right")

        derecha = Tarjeta(cuerpo, padding=18)
        derecha.grid(row=0, column=1, sticky="nsew")
        derecha.columnconfigure(0, weight=1)
        derecha.rowconfigure(1, weight=1)

        ttk.Label(derecha, text="Venta actual", style="CardH3.TLabel").grid(
            row=0, column=0, sticky="w"
        )

        self.venta_tabla = Tabla(
            derecha,
            {
                "producto": ("Producto", 190),
                "cantidad": ("Cant.", 55),
                "precio": ("Precio", 100),
                "subtotal": ("Subtotal", 100),
            },
            alto=10,
            texto_vacio="Agrega productos para iniciar la venta.",
        )
        self.venta_tabla.grid(row=1, column=0, sticky="nsew", pady=(10, 0))

        edicion = ttk.Frame(derecha, style="Card.TFrame")
        edicion.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        Boton(edicion, text="−", style="Ghost.TButton", width=38, command=lambda: self._ajustar(-1)).pack(side="left", padx=(0, 6))
        Boton(edicion, text="+", style="Ghost.TButton", width=38, command=lambda: self._ajustar(1)).pack(side="left", padx=(0, 6))
        Boton(edicion, text="Quitar", style="Danger.TButton", command=self._quitar).pack(side="left", padx=(0, 6))
        Boton(edicion, text="Vaciar", style="Link.TButton", command=self._vaciar).pack(side="right")

        total = ttk.Frame(derecha, style="Card.TFrame")
        total.grid(row=3, column=0, sticky="ew", pady=(16, 0))
        ttk.Label(total, text="Total", style="CardH3.TLabel").pack(side="left")
        self.total = ttk.Label(total, text=formatear_moneda("0"), style="Price.TLabel")
        self.total.pack(side="right")

        self.efectivo = Campo(
            derecha,
            "Efectivo recibido",
            estilo_fondo="Card.TFrame",
            estilo_etiqueta="CardMuted.TLabel",
        )
        self.efectivo.grid(row=4, column=0, sticky="ew", pady=(12, 0))
        self.efectivo.entry.bind("<KeyRelease>", lambda _e: self._actualizar_cambio())

        self.cambio = ttk.Label(derecha, text="Cambio: —", style="CardMuted.TLabel")
        self.cambio.grid(row=5, column=0, sticky="e", pady=(6, 0))

        self.cobrar = Boton(
            derecha,
            text="Registrar venta",
            style="Accent.TButton",
            command=self._cobrar,
        )
        self.cobrar.grid(row=6, column=0, sticky="ew", pady=(14, 0))

    def _cargar_categorias(self) -> None:
        with self.app.db.session() as session:
            categorias = ServicioCatalogo(session).categorias()
        self._categorias = {categoria.nombre: categoria.id for categoria in categorias}
        valores = ["Todas las categorías", *self._categorias]
        actual = self.categoria.get()
        self.categoria.configure(values=valores)
        self.categoria.set(actual if actual in valores else valores[0])

    def _buscar(self) -> None:
        nombre_categoria = self.categoria.get()
        categoria_id = self._categorias.get(nombre_categoria)
        with self.app.db.session() as session:
            productos = ServicioCatalogo(session).buscar(
                q=self.busqueda.get().strip(),
                categoria_id=categoria_id,
                orden="nombre",
            )
        self._productos = {producto.id: producto for producto in productos}
        self.tabla.cargar(
            (
                str(producto.id),
                (
                    producto.nombre,
                    producto.categoria,
                    formatear_moneda(producto.precio),
                    str(producto.stock),
                ),
            )
            for producto in productos
        )
        self.conteo.configure(
            text=f"{len(productos)} producto{'s' if len(productos) != 1 else ''}"
        )

    def _agregar(self) -> None:
        seleccion = self.tabla.seleccion()
        if seleccion is None:
            self.app.notificar("Selecciona un producto para agregarlo.", "error")
            return
        try:
            with self.app.db.session() as session:
                ServicioCarrito(session, self.app.sesion.carrito).agregar(int(seleccion), 1)
        except DomainError as error:
            self.app.notificar(str(error), "error")
            return
        self._refrescar_venta()

    def _refrescar_venta(self) -> None:
        with self.app.db.session() as session:
            vista = ServicioCarrito(session, self.app.sesion.carrito).vista()
        self._total_actual = vista.total
        self.venta_tabla.cargar(
            (
                str(linea.producto_id),
                (
                    linea.nombre,
                    str(linea.cantidad),
                    formatear_moneda(linea.precio),
                    formatear_moneda(linea.subtotal),
                ),
            )
            for linea in vista.lineas
        )
        self.total.configure(text=formatear_moneda(vista.total))
        self.cobrar.configure(state="normal" if vista.puede_confirmar else "disabled")
        self._actualizar_cambio()

    def _linea_seleccionada(self) -> int | None:
        seleccion = self.venta_tabla.seleccion()
        return int(seleccion) if seleccion is not None else None

    def _ajustar(self, delta: int) -> None:
        producto_id = self._linea_seleccionada()
        if producto_id is None:
            self.app.notificar("Selecciona una línea de la venta.", "error")
            return
        actual = self.app.sesion.carrito.cantidades.get(producto_id, 0)
        nueva = actual + delta
        try:
            with self.app.db.session() as session:
                servicio = ServicioCarrito(session, self.app.sesion.carrito)
                if nueva <= 0:
                    servicio.quitar(producto_id)
                else:
                    servicio.establecer(producto_id, nueva)
        except DomainError as error:
            self.app.notificar(str(error), "error")
            return
        self._refrescar_venta()

    def _quitar(self) -> None:
        producto_id = self._linea_seleccionada()
        if producto_id is None:
            self.app.notificar("Selecciona una línea de la venta.", "error")
            return
        self.app.sesion.carrito.quitar(producto_id)
        self._refrescar_venta()

    def _vaciar(self) -> None:
        if self.app.sesion.carrito.items and confirmar_accion(
            self,
            "Vaciar venta",
            "¿Quitar todos los productos de la venta actual?",
            texto="Vaciar",
            peligro=True,
        ):
            self.app.sesion.carrito.vaciar()
            self._refrescar_venta()

    def _actualizar_cambio(self) -> None:
        texto = self.efectivo.get().strip()
        if not texto:
            self.cambio.configure(text="Cambio: —")
            return
        try:
            recibido = decimal_no_negativo(texto, campo="El efectivo recibido")
        except DomainError:
            self.cambio.configure(text="Cambio: —")
            return
        diferencia = recibido - self._total_actual
        if diferencia < 0:
            self.cambio.configure(text=f"Falta: {formatear_moneda(-diferencia)}")
        else:
            self.cambio.configure(text=f"Cambio: {formatear_moneda(diferencia)}")

    def _cobrar(self) -> None:
        if not self.app.sesion.carrito.items:
            self.app.notificar("La venta está vacía.", "error")
            return
        try:
            recibido = decimal_no_negativo(
                self.efectivo.get(), campo="El efectivo recibido"
            )
            with self.app.db.session() as session:
                venta = ServicioVentas(session).registrar(
                    self.app.sesion.carrito,
                    monto_recibido=recibido,
                    usuario_id=self.app.sesion.usuario_id,
                )
        except DomainError as error:
            self.app.notificar(str(error), "error")
            return
        self.app.sesion.carrito.vaciar()
        self.efectivo.set("")
        self._refrescar_venta()
        self._buscar()
        ReciboDialogo(self, venta).wait_window()
        self.app.notificar(f"Venta #{venta.id} registrada.", "ok")
