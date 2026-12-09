"""Admin dashboard with KPIs, charts, recent sales and CSV export."""

from __future__ import annotations

from datetime import datetime
from tkinter import filedialog, messagebox, ttk

from app.domain import DomainError
from app.services import ServicioPanel, formatear_moneda, guardar_csv
from app.services.respaldo import ServicioRespaldo

from ..charts import GraficaBarras, GraficaDonut
from ..widgets import Boton, Selector, StatCard, Tarjeta
from .base import Pantalla, encabezado

PERIODOS = {"Hoy": "dia", "Esta semana": "semana", "Este mes": "mes"}


class AdminPanelScreen(Pantalla):
    def __init__(self, master, app, **kwargs) -> None:
        super().__init__(master, app, **kwargs)
        self._construir()
        self._cargar()

    def _construir(self) -> None:
        cabecera = ttk.Frame(self, style="TFrame")
        cabecera.pack(fill="x", pady=(0, 18))
        encabezado(cabecera, "Panel", "Resumen operativo de la panadería.").pack(side="left")

        acciones = ttk.Frame(cabecera, style="TFrame")
        acciones.pack(side="right")
        self.periodo = Selector(acciones, width=14, values=list(PERIODOS))
        self.periodo.set("Este mes")
        self.periodo.pack(side="left", padx=(0, 8))
        Boton(
            acciones, text="Exportar CSV", style="Ghost.TButton", command=self._exportar
        ).pack(side="left")
        Boton(
            acciones,
            text="Crear respaldo",
            style="Ghost.TButton",
            command=self._crear_respaldo,
        ).pack(side="left", padx=(8, 0))
        Boton(
            acciones,
            text="Restaurar respaldo",
            style="Ghost.TButton",
            command=self._restaurar_respaldo,
        ).pack(side="left", padx=(8, 0))
        Boton(
            acciones, text="Actualizar", style="Accent.TButton", command=self._cargar
        ).pack(side="left", padx=(8, 0))

        self.kpis = ttk.Frame(self, style="TFrame")
        self.kpis.pack(fill="x")
        for columna in range(4):
            self.kpis.columnconfigure(columna, weight=1, uniform="kpi")

        self.fila_graficas = ttk.Frame(self, style="TFrame")
        self.fila_graficas.pack(fill="both", expand=True, pady=(16, 0))
        self.fila_graficas.columnconfigure(0, weight=3, uniform="graf")
        self.fila_graficas.columnconfigure(1, weight=2, uniform="graf")
        self.fila_graficas.rowconfigure(0, weight=1)

        tarjeta_barras = Tarjeta(self.fila_graficas, padding=18)
        tarjeta_barras.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        ttk.Label(tarjeta_barras, text="Productos más vendidos", style="CardH3.TLabel").pack(
            anchor="w"
        )
        self.barras = GraficaBarras(tarjeta_barras, alto=180)
        self.barras.pack(fill="both", expand=True, pady=(10, 0))

        tarjeta_donut = Tarjeta(self.fila_graficas, padding=18)
        tarjeta_donut.grid(row=0, column=1, sticky="nsew")
        ttk.Label(tarjeta_donut, text="Métodos de pago", style="CardH3.TLabel").pack(
            anchor="w"
        )
        self.donut = GraficaDonut(tarjeta_donut, alto=170)
        self.donut.pack(fill="both", expand=True, pady=(10, 0))

        inferior = ttk.Frame(self, style="TFrame")
        inferior.pack(fill="both", expand=True, pady=(16, 0))
        inferior.columnconfigure(0, weight=1, uniform="inf")
        inferior.columnconfigure(1, weight=1, uniform="inf")
        inferior.rowconfigure(0, weight=1)

        stock = Tarjeta(inferior, padding=18)
        stock.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        ttk.Label(stock, text="Bajo inventario", style="CardH3.TLabel").pack(anchor="w")
        self.lista_stock = ttk.Frame(stock, style="Card.TFrame")
        self.lista_stock.pack(fill="both", expand=True, pady=(10, 0))

        recientes = Tarjeta(inferior, padding=18)
        recientes.grid(row=0, column=1, sticky="nsew")
        ttk.Label(recientes, text="Últimas ventas", style="CardH3.TLabel").pack(anchor="w")
        self.lista_recientes = ttk.Frame(recientes, style="Card.TFrame")
        self.lista_recientes.pack(fill="both", expand=True, pady=(10, 0))

    def _cargar(self) -> None:
        try:
            with self.app.db.session() as session:
                panel = ServicioPanel(
                    session, uploads_dir=self.app.config_app.uploads_dir
                ).resumen()
        except DomainError as error:
            self.app.notificar(str(error), "error")
            return

        for hijo in self.kpis.winfo_children():
            hijo.destroy()
        self._kpi(0, "Ventas hoy", formatear_moneda(panel.ventas_dia))
        self._kpi(1, "Esta semana", formatear_moneda(panel.ventas_semana))
        self._kpi(2, "Este mes", formatear_moneda(panel.ventas_mes))
        self._kpi(3, "Ventas registradas", str(panel.numero_ventas))

        self.barras.datos(
            tuple(item.nombre for item in panel.top_productos),
            tuple(item.unidades for item in panel.top_productos),
            sufijo=" u.",
        )
        self.donut.cargar({"Efectivo": panel.comparacion.get("EFECTIVO", 0)})

        for hijo in self.lista_stock.winfo_children():
            hijo.destroy()
        if not panel.bajo_stock:
            ttk.Label(
                self.lista_stock, text="Todo el inventario está saludable.", style="CardMuted.TLabel"
            ).pack(anchor="w")
        for producto in panel.bajo_stock:
            fila = ttk.Frame(self.lista_stock, style="Card.TFrame")
            fila.pack(fill="x", pady=3)
            ttk.Label(fila, text=producto.nombre, style="Card.TLabel").pack(side="left")
            ttk.Label(
                fila, text=f"{producto.stock} u.", style="CardMuted.TLabel"
            ).pack(side="right")

        for hijo in self.lista_recientes.winfo_children():
            hijo.destroy()
        if not panel.ultimas_ventas:
            ttk.Label(
                self.lista_recientes, text="Aún no hay ventas.", style="CardMuted.TLabel"
            ).pack(anchor="w")
        for venta in panel.ultimas_ventas:
            fila = ttk.Frame(self.lista_recientes, style="Card.TFrame")
            fila.pack(fill="x", pady=3)
            ttk.Label(
                fila,
                text=f"#{venta.id} · {venta.vendedor}",
                style="Card.TLabel",
            ).pack(side="left")
            ttk.Label(
                fila,
                text=f"{venta.estado.replace('_', ' ').title()} · {formatear_moneda(venta.total)}",
                style="CardMuted.TLabel",
            ).pack(side="right")

    def _kpi(self, columna: int, titulo: str, valor: str) -> None:
        tarjeta = StatCard(self.kpis, titulo, valor)
        tarjeta.grid(
            row=0,
            column=columna,
            sticky="nsew",
            padx=(0 if columna == 0 else 6, 0 if columna == 3 else 6),
        )

    def _exportar(self) -> None:
        periodo = PERIODOS.get(self.periodo.get(), "mes")
        destino = filedialog.asksaveasfilename(
            parent=self,
            title="Guardar reporte CSV",
            defaultextension=".csv",
            initialfile=f"reporte-{periodo}.csv",
            filetypes=[("CSV", "*.csv")],
        )
        if not destino:
            return
        try:
            with self.app.db.session() as session:
                guardar_csv(destino, session, periodo)
        except (DomainError, OSError) as error:
            self.app.notificar(f"No se pudo exportar: {error}", "error")
            return
        self.app.notificar("Reporte CSV guardado.", "ok")

    def _crear_respaldo(self) -> None:
        marca = datetime.now().strftime("%Y%m%d-%H%M%S")
        destino = filedialog.asksaveasfilename(
            parent=self,
            title="Guardar respaldo",
            defaultextension=".db",
            initialdir=str(self.app.config_app.backups_dir),
            initialfile=f"panaderia-{marca}.db",
            filetypes=[("Base de datos SQLite", "*.db")],
        )
        if not destino:
            return
        try:
            ServicioRespaldo(
                self.app.db, backups_dir=self.app.config_app.backups_dir
            ).crear(destino)
        except (DomainError, OSError) as error:
            self.app.notificar(f"No se pudo crear el respaldo: {error}", "error")
            return
        self.app.notificar("Respaldo creado.", "ok")

    def _restaurar_respaldo(self) -> None:
        origen = filedialog.askopenfilename(
            parent=self,
            title="Seleccionar respaldo",
            initialdir=str(self.app.config_app.backups_dir),
            filetypes=[("Base de datos SQLite", "*.db"), ("Todos los archivos", "*.*")],
        )
        if not origen:
            return
        confirmado = messagebox.askyesno(
            "Restaurar respaldo",
            "Se reemplazarán los datos actuales por los del respaldo seleccionado.\n"
            "Se guardará una copia de seguridad antes de continuar.\n\n"
            "¿Deseas restaurar el respaldo?",
            parent=self,
        )
        if not confirmado:
            return
        try:
            ServicioRespaldo(
                self.app.db, backups_dir=self.app.config_app.backups_dir
            ).restaurar(origen)
        except (DomainError, OSError) as error:
            self.app.notificar(f"No se pudo restaurar el respaldo: {error}", "error")
            return
        self.app.cerrar_sesion()
        self.app.notificar("Respaldo restaurado. Inicia sesión nuevamente.", "ok")
