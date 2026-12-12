"""Point-of-sale screen: product picker plus the current sale."""

from __future__ import annotations

import shutil
from decimal import Decimal
from pathlib import Path
from tkinter import filedialog, ttk

from app.domain import DomainError
from app.services import ServicioCarrito, ServicioCatalogo, ServicioVentas
from app.services.validacion import decimal_no_negativo, formatear_moneda

from .. import theme
from ..dialogs import confirmar_accion
from ..surfaces import Superficie
from ..widgets import Boton, Campo, DialogoBase, Selector
from .base import Pantalla, encabezado
from .caja_widgets import ListaVenta, RejillaProductos


# [POO] Diálogo que hereda de DialogoBase y muestra el recibo de la venta, con
# acciones para generar el PDF o guardar el XML.
class ReciboDialogo(DialogoBase):
    """Receipt shown after a sale is registered."""

    def __init__(self, master, venta, *, config=None) -> None:
        super().__init__(master, "Venta registrada", ancho=520, alto=520)
        self._venta = venta
        self._config = config

        cuerpo = self.cuerpo
        ttk.Label(
            cuerpo,
            text=f"Venta #{venta.id}",
            style="CardH3.TLabel",
            font=theme.fuentes()["h2"],
        ).pack(anchor="w")
        ttk.Label(
            cuerpo,
            text=f"{venta.fecha:%d/%m/%Y %H:%M} · {venta.vendedor}",
            style="CardMuted.TLabel",
        ).pack(anchor="w", pady=(2, 14))

        for linea in venta.lineas:
            fila = ttk.Frame(cuerpo, style="Card.TFrame")
            fila.pack(fill="x", pady=2)
            ttk.Label(
                fila,
                text=f"{linea.cantidad} × {linea.nombre}",
                style="Card.TLabel",
            ).pack(side="left")
            ttk.Label(
                fila,
                text=formatear_moneda(linea.subtotal),
                style="CardMuted.TLabel",
            ).pack(side="right")

        ttk.Separator(cuerpo, orient="horizontal").pack(fill="x", pady=12)

        total = ttk.Frame(cuerpo, style="Card.TFrame")
        total.pack(fill="x")
        ttk.Label(total, text="Total", style="CardH3.TLabel").pack(side="left")
        ttk.Label(
            total, text=formatear_moneda(venta.total), style="Price.TLabel"
        ).pack(side="right")

        ttk.Label(
            cuerpo,
            text=f"Recibido: {formatear_moneda(venta.monto_recibido)}",
            style="CardMuted.TLabel",
        ).pack(anchor="e", pady=(6, 0))
        ttk.Label(
            cuerpo,
            text=f"Cambio: {formatear_moneda(venta.cambio)}",
            style="CardH3.TLabel",
        ).pack(anchor="e")

        self.boton_secundario("Cerrar", self.destroy)
        if self._config is not None:
            self.boton_secundario("Guardar XML…", self._guardar_xml)
            self.boton_secundario("Ver factura PDF", self._ver_pdf)

    def _generar(self):
        from app.services import ServicioFacturacion

        with self.master.app.db.session() as session:
            return ServicioFacturacion(
                session, config=self._config
            ).generar(self._venta)

    def _ver_pdf(self) -> None:
        from app.services import abrir_archivo

        try:
            factura = self._generar()
        except Exception as error:
            self.master.app.notificar(
                f"No se pudo generar la factura: {error}", "error"
            )
            return
        if not abrir_archivo(factura.pdf_path):
            self.master.app.notificar("No se pudo abrir el PDF.", "error")

    def _guardar_xml(self) -> None:
        try:
            factura = self._generar()
        except Exception as error:
            self.master.app.notificar(
                f"No se pudo generar la factura: {error}", "error"
            )
            return
        destino = filedialog.asksaveasfilename(
            parent=self,
            title="Guardar XML",
            initialfile=Path(factura.xml_path).name,
            defaultextension=".xml",
            filetypes=[("XML", "*.xml")],
        )
        if not destino:
            return
        try:
            shutil.copyfile(factura.xml_path, destino)
        except OSError as error:
            self.master.app.notificar(f"No se pudo guardar el XML: {error}", "error")
            return
        self.master.app.notificar("XML guardado.", "ok")


# [POO] Pantalla que hereda de Pantalla y coordina catálogo, carrito y cobro,
# apoyándose en los servicios de ventas y carrito.
class CajaScreen(Pantalla):
    """Sell products: search the catalog, build a cart and charge in cash."""

    def __init__(self, master, app) -> None:
        super().__init__(master, app)
        self._productos: dict[int, object] = {}
        self._categorias: dict[str, int] = {}
        self._total_actual = Decimal("0.00")

        self._construir()
        self._cargar_categorias()
        self._buscar()
        self._refrescar_venta()

    # -- layout -------------------------------------------------------------
    def _construir(self) -> None:
        encabezado(
            self,
            "Caja",
            "Selecciona productos, cobra en efectivo y entrega el cambio.",
        ).pack(fill="x", pady=(0, 14))

        cuerpo = ttk.Frame(self, style="TFrame")
        cuerpo.pack(fill="both", expand=True)
        cuerpo.grid_columnconfigure(0, weight=3, uniform="caja")
        cuerpo.grid_columnconfigure(1, weight=2, uniform="caja")
        cuerpo.grid_rowconfigure(0, weight=1)

        self._construir_catalogo(cuerpo)
        self._construir_venta(cuerpo)

    def _construir_catalogo(self, master) -> None:
        columna = ttk.Frame(master, style="TFrame")
        columna.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        columna.grid_columnconfigure(0, weight=1)
        columna.grid_rowconfigure(1, weight=1)

        filtros = Superficie(columna, padding=14, margen=8)
        filtros.grid(row=0, column=0, sticky="ew")
        fila = filtros.cuerpo
        fila.columnconfigure(0, weight=1)

        self.busqueda = Campo(
            fila,
            "Buscar producto",
            estilo_fondo="Card.TFrame",
            estilo_etiqueta="CardMuted.TLabel",
        )
        self.busqueda.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        self.busqueda.entry.bind("<Return>", lambda _event: self._buscar())

        self.categoria = Selector(fila, values=["Todas las categorías"], width=20)
        self.categoria.grid(row=0, column=1, sticky="s", padx=(0, 10))
        self.categoria.bind("<<ComboboxSelected>>", lambda _event: self._buscar())

        Boton(
            fila,
            text="Buscar",
            style="Accent.TButton",
            width=110,
            command=self._buscar,
        ).grid(row=0, column=2, sticky="s")

        self.conteo = ttk.Label(fila, text="", style="CardMuted.TLabel")
        self.conteo.grid(row=1, column=0, columnspan=3, sticky="w", pady=(8, 0))

        self.rejilla = RejillaProductos(columna, self.app)
        self.rejilla.grid(row=1, column=0, sticky="nsew", pady=(10, 0))

    def _construir_venta(self, master) -> None:
        tarjeta = Superficie(master, padding=18, margen=8)
        tarjeta.grid(row=0, column=1, sticky="nsew")
        cuerpo = tarjeta.cuerpo
        cuerpo.grid_columnconfigure(0, weight=1)
        cuerpo.grid_rowconfigure(1, weight=1)

        cabecera = ttk.Frame(cuerpo, style="Card.TFrame")
        cabecera.grid(row=0, column=0, sticky="ew")
        ttk.Label(cabecera, text="Venta actual", style="CardH3.TLabel").pack(
            side="left"
        )
        self.vaciar = Boton(
            cabecera, text="Vaciar", style="Link.TButton", command=self._vaciar
        )
        self.vaciar.pack(side="right")

        self.lista = ListaVenta(cuerpo, self.app)
        self.lista.grid(row=1, column=0, sticky="nsew", pady=(10, 0))

        ttk.Separator(cuerpo, orient="horizontal").grid(
            row=2, column=0, sticky="ew", pady=(10, 10)
        )

        total_fila = ttk.Frame(cuerpo, style="Card.TFrame")
        total_fila.grid(row=3, column=0, sticky="ew")
        ttk.Label(total_fila, text="Total", style="CardH3.TLabel").pack(side="left")
        self.total = ttk.Label(
            total_fila,
            text=formatear_moneda(Decimal("0.00")),
            style="Price.TLabel",
            font=(theme.fuentes()["h2"][0], 24, "bold"),
        )
        self.total.pack(side="right")

        self.efectivo = Campo(
            cuerpo,
            "Efectivo recibido",
            estilo_fondo="Card.TFrame",
            estilo_etiqueta="CardMuted.TLabel",
        )
        self.efectivo.grid(row=4, column=0, sticky="ew", pady=(14, 0))
        self.efectivo.entry.bind("<KeyRelease>", lambda _event: self._actualizar_cambio())

        self.cambio = ttk.Label(
            cuerpo, text="Cambio: —", style="CardMuted.TLabel", anchor="e"
        )
        self.cambio.grid(row=5, column=0, sticky="ew", pady=(6, 0))

        self.cobrar = Boton(
            cuerpo, text="Registrar venta", style="Accent.TButton", command=self._cobrar
        )
        self.cobrar.grid(row=6, column=0, sticky="ew", pady=(14, 0))
        self.cobrar.configure(
            state="disabled",
            fg_color=theme.SURFACE_ALT,
            hover_color=theme.SURFACE_ALT,
            text_color=theme.MUTED,
            text_color_disabled=theme.MUTED,
        )

    # -- catalog ------------------------------------------------------------
    def _cargar_categorias(self) -> None:
        with self.app.db.session() as session:
            categorias = ServicioCatalogo(session).categorias()
        self._categorias = {categoria.nombre: categoria.id for categoria in categorias}
        valores = ["Todas las categorías", *self._categorias]
        self.categoria.configure(values=valores)
        if self.categoria.get() not in valores:
            self.categoria.set(valores[0])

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
        self.rejilla.cargar(productos, self._agregar_producto)
        cantidad = len(productos)
        self.conteo.configure(
            text=f"{cantidad} producto{'s' if cantidad != 1 else ''}"
        )

    def _agregar_producto(self, producto_id: int) -> None:
        try:
            with self.app.db.session() as session:
                ServicioCarrito(session, self.app.sesion.carrito).agregar(
                    int(producto_id), 1
                )
        except DomainError as error:
            self.app.notificar(str(error), "error")
            return
        self._refrescar_venta()

    # -- current sale -------------------------------------------------------
    def _refrescar_venta(self) -> None:
        with self.app.db.session() as session:
            vista = ServicioCarrito(session, self.app.sesion.carrito).vista()
        self._total_actual = vista.total
        self.lista.cargar(vista.lineas, self._ajustar_linea, self._quitar_linea)
        self.total.configure(text=formatear_moneda(vista.total))
        puede = vista.puede_confirmar
        self.cobrar.configure(state="normal" if puede else "disabled")
        self.cobrar.configure(
            fg_color=theme.ACCENT if puede else theme.SURFACE_ALT,
            hover_color=theme.ACCENT_DARK if puede else theme.SURFACE_ALT,
            text_color=theme.SURFACE if puede else theme.MUTED,
            text_color_disabled=theme.SURFACE if puede else theme.MUTED,
        )
        self.vaciar.configure(state="normal" if vista.lineas else "disabled")
        self._actualizar_cambio()

    def _ajustar_linea(self, producto_id: int, nueva: int) -> None:
        carrito = self.app.sesion.carrito
        actual = carrito.cantidades.get(int(producto_id), 0)
        if int(nueva) == actual:
            return
        try:
            with self.app.db.session() as session:
                servicio = ServicioCarrito(session, carrito)
                if int(nueva) <= 0:
                    servicio.quitar(int(producto_id))
                else:
                    servicio.establecer(int(producto_id), int(nueva))
        except DomainError as error:
            self.app.notificar(str(error), "error")
            return
        self._refrescar_venta()

    def _quitar_linea(self, producto_id: int) -> None:
        try:
            with self.app.db.session() as session:
                ServicioCarrito(session, self.app.sesion.carrito).quitar(
                    int(producto_id)
                )
        except DomainError as error:
            self.app.notificar(str(error), "error")
            return
        self._refrescar_venta()

    def _vaciar(self) -> None:
        carrito = self.app.sesion.carrito
        if carrito.items and confirmar_accion(
            self,
            "Vaciar venta",
            "¿Quitar todos los productos de la venta actual?",
            texto="Vaciar",
            peligro=True,
        ):
            with self.app.db.session() as session:
                ServicioCarrito(session, carrito).vaciar()
            self._refrescar_venta()

    def _actualizar_cambio(self) -> None:
        texto = self.efectivo.get().strip()
        if not texto:
            self._poner_cambio("Cambio: —", theme.MUTED)
            return
        try:
            recibido = decimal_no_negativo(texto, campo="El efectivo recibido")
        except DomainError:
            self._poner_cambio("Cambio: —", theme.MUTED)
            return
        diferencia = recibido - self._total_actual
        if diferencia < 0:
            self._poner_cambio(f"Falta: {formatear_moneda(-diferencia)}", theme.WARN)
        else:
            self._poner_cambio(f"Cambio: {formatear_moneda(diferencia)}", theme.OK)

    def _poner_cambio(self, texto: str, color: str) -> None:
        self.cambio.configure(text=texto, foreground=color)

    def _cobrar(self) -> None:
        carrito = self.app.sesion.carrito
        if not carrito.items:
            self.app.notificar("La venta está vacía.", "error")
            return
        try:
            recibido = decimal_no_negativo(
                self.efectivo.get(), campo="El efectivo recibido"
            )
            with self.app.db.session() as session:
                servicio = ServicioVentas(session, config=self.app.config_app)
                venta = servicio.registrar(
                    carrito,
                    monto_recibido=recibido,
                    usuario_id=self.app.sesion.usuario_id,
                )
                error_factura = servicio.ultimo_error_factura
        except DomainError as error:
            self.app.notificar(str(error), "error")
            return

        carrito.vaciar()
        self.efectivo.set("")
        self._refrescar_venta()
        self._buscar()
        ReciboDialogo(self, venta, config=self.app.config_app).wait_window()
        self.app.notificar(f"Venta #{venta.id} registrada.", "ok")
        if error_factura:
            self.app.notificar(error_factura, "error")
