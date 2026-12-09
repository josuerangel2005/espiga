"""Sales history and annulment screen."""

from __future__ import annotations

from tkinter import ttk

from app.domain import DomainError, EstadoVenta
from app.services import ServicioVentas, formatear_moneda

from ..dialogs import confirmar_accion, pedir_texto
from ..widgets import Boton, Selector, Tabla, Tarjeta, etiqueta_estado
from .base import Pantalla, encabezado

ESTADOS = {
    "Todas": None,
    "Completadas": EstadoVenta.COMPLETADA.value,
    "Anuladas": EstadoVenta.ANULADA.value,
}


class VentasScreen(Pantalla):
    def __init__(self, master, app, **kwargs) -> None:
        super().__init__(master, app, **kwargs)
        self._ventas: dict[int, object] = {}
        self._construir()
        self._cargar()

    def _construir(self) -> None:
        cabecera = ttk.Frame(self, style="TFrame")
        cabecera.pack(fill="x", pady=(0, 16))
        encabezado(
            cabecera,
            "Ventas",
            "Consulta el historial y anula ventas cuando sea necesario.",
        ).pack(side="left")
        acciones = ttk.Frame(cabecera, style="TFrame")
        acciones.pack(side="right")
        self.estado = Selector(acciones, values=tuple(ESTADOS), width=16)
        self.estado.set("Todas")
        self.estado.bind("<<ComboboxSelected>>", lambda _e: self._cargar())
        self.estado.pack(side="left", padx=(0, 8))
        Boton(
            acciones,
            text="Actualizar",
            style="Accent.TButton",
            command=self._cargar,
        ).pack(side="left")

        self.tabla = Tabla(
            self,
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

        self.panel = Tarjeta(self, padding=20)
        self.panel.pack(fill="x", pady=(14, 0))
        self.contenido = ttk.Frame(self.panel, style="Card.TFrame")
        self.contenido.pack(fill="x")
        ttk.Label(
            self.contenido,
            text="Selecciona una venta para ver el detalle.",
            style="CardMuted.TLabel",
        ).pack(anchor="w")

    def _cargar(self) -> None:
        try:
            with self.app.db.session() as session:
                ventas = ServicioVentas(session).listar(estado=ESTADOS[self.estado.get()])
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
                ServicioVentas(session).anular(
                    venta_id,
                    motivo,
                    usuario_id=self.app.sesion.usuario_id,
                )
        except DomainError as error:
            self.app.notificar(str(error), "error")
            return
        self.app.notificar("Venta anulada y stock repuesto.", "ok")
        self._cargar()
