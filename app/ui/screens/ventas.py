"""Sales history and annulment screen."""

from __future__ import annotations

import shutil
from datetime import date, datetime
from pathlib import Path
from tkinter import filedialog, ttk

from app.domain import DomainError, EstadoVenta
from app.services import ServicioVentas, formatear_moneda

from ..dialogs import confirmar_accion, pedir_texto
from ..surfaces import Superficie
from ..widgets import Boton, Campo, Selector, Tabla, etiqueta_estado
from .base import Pantalla, encabezado_acciones

ESTADOS = {
    "Todas": None,
    "Completadas": EstadoVenta.COMPLETADA.value,
    "Anuladas": EstadoVenta.ANULADA.value,
}


# [Funcional] Función pura que convierte el texto dd/mm/aaaa en fecha o lanza
# DomainError si no es válida.
def _parsear_fecha(valor: str, etiqueta: str) -> date | None:
    """Parse a local ``dd/mm/aaaa`` date, returning ``None`` when empty."""
    texto = (valor or "").strip()
    if not texto:
        return None
    try:
        return datetime.strptime(texto, "%d/%m/%Y").date()
    except ValueError as error:
        raise DomainError(
            f"{etiqueta} no es válida. Usa el formato dd/mm/aaaa."
        ) from error


# [POO] Pantalla que hereda de Pantalla y muestra el historial, el detalle y la
# anulación de ventas usando el servicio de ventas.
class VentasScreen(Pantalla):
    def __init__(self, master, app, **kwargs) -> None:
        super().__init__(master, app, **kwargs)
        self._ventas: dict[int, object] = {}
        self._construir()
        self._cargar()

    def _construir(self) -> None:
        cabecera, acciones = encabezado_acciones(
            self,
            "Ventas",
            "Consulta el historial y anula ventas cuando sea necesario.",
        )
        cabecera.pack_configure(pady=(0, 16))
        Boton(
            acciones,
            text="Actualizar",
            style="Accent.TButton",
            command=self._cargar,
        ).pack(side="left")

        filtros = Superficie(self, padding=12, margen=8)
        filtros.pack(fill="x", pady=(0, 12))
        fila = ttk.Frame(filtros.cuerpo, style="Card.TFrame")
        fila.pack(fill="x")

        estado_marco = ttk.Frame(fila, style="Card.TFrame")
        estado_marco.pack(side="left", padx=(0, 8))
        ttk.Label(
            estado_marco, text="Estado", style="CardMuted.TLabel"
        ).pack(anchor="w", pady=(0, 4))
        self.estado = Selector(estado_marco, values=tuple(ESTADOS), width=16)
        self.estado.set("Todas")
        self.estado.bind("<<ComboboxSelected>>", lambda _e: self._cargar())
        self.estado.pack(anchor="w")

        self.desde = Campo(
            fila,
            "Desde (dd/mm/aaaa)",
            ancho=10,
            estilo_fondo="Card.TFrame",
            estilo_etiqueta="CardMuted.TLabel",
        )
        self.desde.pack(side="left", padx=(0, 8))
        self.hasta = Campo(
            fila,
            "Hasta (dd/mm/aaaa)",
            ancho=10,
            estilo_fondo="Card.TFrame",
            estilo_etiqueta="CardMuted.TLabel",
        )
        self.hasta.pack(side="left", padx=(0, 8))
        self.texto = Campo(
            fila,
            "Buscar venta o vendedor",
            ancho=20,
            estilo_fondo="Card.TFrame",
            estilo_etiqueta="CardMuted.TLabel",
        )
        self.texto.pack(side="left", padx=(0, 8))
        Boton(
            fila,
            text="Buscar",
            style="Accent.TButton",
            command=self._cargar,
        ).pack(side="left", padx=(0, 8), pady=(18, 0))
        Boton(
            fila,
            text="Limpiar filtros",
            style="Ghost.TButton",
            command=self._limpiar_filtros,
        ).pack(side="left", pady=(18, 0))
        for campo in (self.desde, self.hasta, self.texto):
            campo.entry.bind("<Return>", lambda _e: self._cargar())

        tarjeta_tabla = Superficie(self, padding=12, margen=8)
        tarjeta_tabla.pack(fill="both", expand=True)
        self.tabla = Tabla(
            tarjeta_tabla.cuerpo,
            {
                "venta": ("Venta", 90),
                "fecha": ("Fecha", 150),
                "estado": ("Estado", 120),
                "metodo": ("Método", 110),
                "vendedor": ("Vendedor", 170),
                "total": ("Total", 130),
            },
            alto=10,
            texto_vacio="Aún no hay ventas registradas.",
        )
        self.tabla.pack(fill="both", expand=True)
        self.tabla.tree.bind("<<TreeviewSelect>>", self._mostrar_detalle)

        self.panel = Superficie(self, padding=16, margen=8)
        self.panel.pack(fill="x", pady=(12, 0))
        self.contenido = ttk.Frame(self.panel.cuerpo, style="Card.TFrame")
        self.contenido.pack(fill="x")
        ttk.Label(
            self.contenido,
            text="Selecciona una venta para ver el detalle.",
            style="CardMuted.TLabel",
        ).pack(anchor="w")

    def _cargar(self) -> None:
        try:
            desde = _parsear_fecha(self.desde.get(), "La fecha inicial")
            hasta = _parsear_fecha(self.hasta.get(), "La fecha final")
            with self.app.db.session() as session:
                ventas = ServicioVentas(session).listar(
                    estado=ESTADOS[self.estado.get()],
                    desde=desde,
                    hasta=hasta,
                    texto=self.texto.get(),
                )
        except DomainError as error:
            self.app.notificar(str(error), "error")
            return
        self._ventas = {venta.id: venta for venta in ventas}
        filas = [
            (
                venta.id,
                (
                    f"#{venta.id}",
                    venta.fecha.strftime("%d/%m/%Y %H:%M"),
                    venta.estado.title(),
                    venta.metodo_pago.title(),
                    venta.vendedor,
                    formatear_moneda(venta.total),
                ),
            )
            for venta in ventas
        ]
        self.tabla.cargar(filas)
        self._limpiar_detalle()

    def _limpiar_filtros(self) -> None:
        self.estado.set("Todas")
        self.desde.set("")
        self.hasta.set("")
        self.texto.set("")
        self._cargar()

    def _limpiar_detalle(self) -> None:
        for hijo in self.contenido.winfo_children():
            hijo.destroy()
        ttk.Label(
            self.contenido,
            text="Selecciona una venta para ver el detalle.",
            style="CardMuted.TLabel",
        ).pack(anchor="w")

    def _mostrar_detalle(self, _event=None) -> None:
        seleccion = self.tabla.seleccion()
        if not seleccion:
            return
        venta_id = int(seleccion)
        try:
            with self.app.db.session() as session:
                venta = ServicioVentas(session).obtener(venta_id)
        except DomainError as error:
            self.app.notificar(str(error), "error")
            return
        for hijo in self.contenido.winfo_children():
            hijo.destroy()

        fila = ttk.Frame(self.contenido, style="Card.TFrame")
        fila.pack(fill="x")
        ttk.Label(fila, text=f"Venta #{venta.id}", style="CardH3.TLabel").pack(side="left")
        etiqueta_estado(fila, venta.estado).pack(side="left", padx=(10, 0))
        ttk.Label(
            fila,
            text=f"{venta.fecha.strftime('%d/%m/%Y %H:%M')} · {venta.metodo_pago.title()}",
            style="CardMuted.TLabel",
        ).pack(side="right")

        ttk.Label(
            self.contenido,
            text=f"Vendedor: {venta.vendedor}",
            style="CardMuted.TLabel",
        ).pack(anchor="w", pady=(6, 0))

        for linea in venta.lineas:
            fila_linea = ttk.Frame(self.contenido, style="Card.TFrame")
            fila_linea.pack(fill="x", pady=(8, 0))
            ttk.Label(
                fila_linea,
                text=f"{linea.cantidad} × {linea.nombre}",
                style="Card.TLabel",
            ).pack(side="left")
            ttk.Label(
                fila_linea,
                text=formatear_moneda(linea.subtotal),
                style="CardMuted.TLabel",
            ).pack(side="right")

        ttk.Separator(self.contenido, orient="horizontal").pack(fill="x", pady=10)
        montos = ttk.Frame(self.contenido, style="Card.TFrame")
        montos.pack(fill="x")
        ttk.Label(montos, text="Total", style="CardH3.TLabel").pack(side="left")
        ttk.Label(
            montos, text=formatear_moneda(venta.total), style="Price.TLabel"
        ).pack(side="right")
        ttk.Label(
            self.contenido,
            text=f"Recibido: {formatear_moneda(venta.monto_recibido)} · Cambio: {formatear_moneda(venta.cambio)}",
            style="CardMuted.TLabel",
        ).pack(anchor="w", pady=(4, 0))

        factura_acciones = ttk.Frame(self.contenido, style="Card.TFrame")
        factura_acciones.pack(fill="x", pady=(14, 0))
        Boton(
            factura_acciones,
            text="Ver factura PDF",
            command=lambda: self._ver_factura_pdf(venta.id),
        ).pack(side="left")
        Boton(
            factura_acciones,
            text="Guardar XML…",
            command=lambda: self._guardar_factura_xml(venta.id),
        ).pack(side="left", padx=(8, 0))

        if venta.estado == EstadoVenta.ANULADA.value:
            ttk.Label(
                self.contenido,
                text=f"Anulada el {venta.fecha_anulacion.strftime('%d/%m/%Y %H:%M') if venta.fecha_anulacion else '—'} · {venta.motivo_anulacion}",
                style="Error.TLabel",
            ).pack(anchor="w", pady=(8, 0))

        if venta.estado == EstadoVenta.COMPLETADA.value:
            acciones = ttk.Frame(self.contenido, style="Card.TFrame")
            acciones.pack(fill="x", pady=(14, 0))
            Boton(
                acciones,
                text="Anular venta",
                style="Danger.TButton",
                command=lambda: self._anular(venta.id),
            ).pack(side="right")

    def _factura_de(self, venta_id: int):
        from app.services import ServicioFacturacion

        with self.app.db.session() as session:
            venta = ServicioVentas(session).obtener(venta_id)
            return ServicioFacturacion(
                session, config=self.app.config_app
            ).generar(venta)

    def _ver_factura_pdf(self, venta_id: int) -> None:
        from app.services import abrir_archivo

        try:
            factura = self._factura_de(venta_id)
        except Exception as error:
            self.app.notificar(f"No se pudo generar la factura: {error}", "error")
            return
        if not abrir_archivo(factura.pdf_path):
            self.app.notificar("No se pudo abrir el PDF.", "error")

    def _guardar_factura_xml(self, venta_id: int) -> None:
        try:
            factura = self._factura_de(venta_id)
        except Exception as error:
            self.app.notificar(f"No se pudo generar la factura: {error}", "error")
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
            self.app.notificar(f"No se pudo guardar el XML: {error}", "error")
            return
        self.app.notificar("XML guardado.", "ok")

    def _anular(self, venta_id: int) -> None:
        if not confirmar_accion(
            self,
            "Anular venta",
            f"¿Anular la venta #{venta_id}?",
            detalle="El stock de los productos se repondrá automáticamente.",
            texto="Anular",
            peligro=True,
        ):
            return
        motivo = pedir_texto(
            self,
            "Motivo de anulación",
            "Motivo",
            ayuda="Describe por qué se anula la venta. Quedará registrado en el historial.",
        )
        if not motivo:
            return
        try:
            with self.app.db.session() as session:
                servicio = ServicioVentas(session, config=self.app.config_app)
                servicio.anular(
                    venta_id,
                    motivo,
                    usuario_id=self.app.sesion.usuario_id,
                )
                error_factura = servicio.ultimo_error_factura
        except DomainError as error:
            self.app.notificar(str(error), "error")
            return
        self.app.notificar("Venta anulada y stock repuesto.", "ok")
        if error_factura:
            self.app.notificar(error_factura, "error")
        self._cargar()
