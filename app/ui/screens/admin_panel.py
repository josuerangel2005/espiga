"""Admin dashboard with KPIs, charts, recent sales and CSV export."""

from __future__ import annotations

import tkinter as tk
from datetime import datetime, timedelta, timezone
from tkinter import filedialog, messagebox, ttk

from PIL import ImageTk

from app.domain import DomainError
from app.services import ServicioPanel, formatear_moneda, guardar_csv
from app.services.respaldo import ServicioRespaldo

from .. import effects, theme
from ..imagenes_remotas import ruta_imagen_producto
from ..charts import GraficaBarrasRedondeadas, GraficaTendencia
from ..motion import Animador, interpolar_color
from ..surfaces import Pildora, Superficie, TarjetaKpi
from ..widgets import Boton, ScrollableFrame, Selector
from .base import Pantalla, encabezado

PERIODOS = {"Hoy": "dia", "Esta semana": "semana", "Este mes": "mes"}


def _hora_local(fecha: datetime) -> str:
    """Format a naive-UTC timestamp as local time, relative to today."""
    local = fecha.replace(tzinfo=timezone.utc).astimezone()
    hoy = datetime.now().astimezone().date()
    dia = local.date()
    if dia == hoy:
        return local.strftime("%H:%M")
    if dia == hoy - timedelta(days=1):
        return "ayer " + local.strftime("%H:%M")
    return local.strftime("%d/%m %H:%M")


def _pildora(parent, texto: str, fondo: str, color: str) -> Pildora:
    return Pildora(parent, texto, fondo=fondo, color=color, bg=theme.SURFACE)


# [Funcional] Función pura que mapea un estado a su paleta de colores y etiqueta.
def _colores_estado(estado: str) -> tuple[str, str, str]:
    if estado == "COMPLETADA":
        return "#E4F5E6", "#22662A", "Completada"
    if estado == "ANULADA":
        return "#FBE3E3", theme.WARN, "Anulada"
    return theme.ACCENT_SOFT, theme.ACCENT_DARK, estado.replace("_", " ").title()


# [Funcional] Compone el efecto hover con closures (entrar/salir/salir_ya) y
# callbacks; es de estilo funcional aunque anima widgets de Tk.
def _enlazar_hover(fila: tk.Widget, pintables: list[tk.Widget], todos: list[tk.Widget]) -> None:
    """Tween the row background on hover; pintables change colour, todos receive events."""
    animador = Animador(fila)
    estado = {"activo": False, "pendiente": None}

    def pintar(color: str) -> None:
        for widget in pintables:
            try:
                widget.configure(bg=color)
            except tk.TclError:
                pass

    def cancelar_pendiente() -> None:
        pendiente = estado["pendiente"]
        if pendiente is not None:
            try:
                fila.after_cancel(pendiente)
            except tk.TclError:
                pass
            estado["pendiente"] = None

    def salir_ya() -> None:
        estado["pendiente"] = None
        if not estado["activo"]:
            return
        estado["activo"] = False
        animador.valor(
            lambda t: pintar(interpolar_color(theme.SURFACE, theme.SURFACE_ALT, 1 - t)),
            0,
            1,
            duracion=theme.TOKENS.motion_fast,
        )

    def entrar(_evento=None) -> None:
        cancelar_pendiente()
        if estado["activo"]:
            return
        estado["activo"] = True
        animador.valor(
            lambda t: pintar(interpolar_color(theme.SURFACE, theme.SURFACE_ALT, t)),
            0,
            1,
            duracion=theme.TOKENS.motion_fast,
        )

    def salir(_evento=None) -> None:
        cancelar_pendiente()
        estado["pendiente"] = fila.after(60, salir_ya)

    for widget in todos:
        widget.bind("<Enter>", entrar, add="+")
        widget.bind("<Leave>", salir, add="+")


# [POO] Pantalla que hereda de Pantalla y compone KPIs, gráficas y servicios para
# mostrar el resumen operativo.
class AdminPanelScreen(Pantalla):
    def __init__(self, master, app, **kwargs) -> None:
        super().__init__(master, app, **kwargs)
        self._construir()
        self._cargar()

    def _construir(self) -> None:
        scroll = ScrollableFrame(self)
        scroll.pack(fill="both", expand=True)
        self._scroll = scroll
        cuerpo = scroll.contenido

        cabecera = ttk.Frame(cuerpo, style="TFrame")
        cabecera.pack(fill="x", pady=(0, 18))
        encabezado(cabecera, "Panel", "Resumen operativo de la panadería.").pack(
            anchor="w"
        )

        # Actions live on their own row: on narrow or high-DPI windows the
        # title block used to squeeze the right-aligned buttons out of view.
        acciones = ttk.Frame(cabecera, style="TFrame")
        acciones.pack(fill="x", pady=(12, 0))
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

        self.kpis = ttk.Frame(cuerpo, style="TFrame")
        self.kpis.pack(fill="x")
        for columna in range(4):
            self.kpis.columnconfigure(columna, weight=1, uniform="kpi")
        self.kpis.rowconfigure(0, weight=1)

        comun = self._tamano_kpi_comun
        self.kpi_hoy = TarjetaKpi(
            self.kpis, "Ventas hoy", primario=True, compartir=comun
        )
        self.kpi_semana = TarjetaKpi(self.kpis, "Esta semana", compartir=comun)
        self.kpi_mes = TarjetaKpi(self.kpis, "Este mes", compartir=comun)
        self.kpi_ventas = TarjetaKpi(
            self.kpis, "Ventas registradas", dinero=False, compartir=comun
        )
        for columna, tarjeta in enumerate(
            (self.kpi_hoy, self.kpi_semana, self.kpi_mes, self.kpi_ventas)
        ):
            tarjeta.grid(
                row=0,
                column=columna,
                sticky="nsew",
                padx=(0 if columna == 0 else 8, 0 if columna == 3 else 8),
            )

        self.fila_graficas = ttk.Frame(cuerpo, style="TFrame")
        self.fila_graficas.pack(fill="x", pady=(16, 0))
        self.fila_graficas.columnconfigure(0, weight=3, uniform="graf")
        self.fila_graficas.columnconfigure(1, weight=2, uniform="graf")
        self.fila_graficas.rowconfigure(0, weight=1)

        tarjeta_tendencia = Superficie(self.fila_graficas, padding=16, margen=10)
        tarjeta_tendencia.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        ttk.Label(
            tarjeta_tendencia.cuerpo,
            text="Ventas de los últimos 30 días",
            style="CardH3.TLabel",
        ).pack(anchor="w")
        self.tendencia = GraficaTendencia(tarjeta_tendencia.cuerpo, alto=200)
        self.tendencia.pack(fill="both", expand=True, pady=(12, 0))

        tarjeta_productos = Superficie(self.fila_graficas, padding=16, margen=10)
        tarjeta_productos.grid(row=0, column=1, sticky="nsew")
        ttk.Label(
            tarjeta_productos.cuerpo,
            text="Productos más vendidos",
            style="CardH3.TLabel",
        ).pack(anchor="w")
        self.barras = GraficaBarrasRedondeadas(tarjeta_productos.cuerpo, alto=190)
        self.barras.pack(fill="both", expand=True, pady=(12, 0))

        inferior = ttk.Frame(cuerpo, style="TFrame")
        inferior.pack(fill="x", pady=(16, 0))
        inferior.columnconfigure(0, weight=1, uniform="inf")
        inferior.columnconfigure(1, weight=1, uniform="inf")
        inferior.rowconfigure(0, weight=1)

        stock = Superficie(inferior, padding=16, margen=10)
        stock.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        ttk.Label(stock.cuerpo, text="Bajo inventario", style="CardH3.TLabel").pack(
            anchor="w"
        )
        self.lista_stock = tk.Frame(stock.cuerpo, bg=theme.SURFACE)
        self.lista_stock.pack(fill="both", expand=True, pady=(10, 0))

        recientes = Superficie(inferior, padding=16, margen=10)
        recientes.grid(row=0, column=1, sticky="nsew")
        ttk.Label(recientes.cuerpo, text="Últimas ventas", style="CardH3.TLabel").pack(
            anchor="w"
        )
        self.lista_recientes = tk.Frame(recientes.cuerpo, bg=theme.SURFACE)
        self.lista_recientes.pack(fill="both", expand=True, pady=(10, 0))

    def _tamano_kpi_comun(self) -> int | None:
        """One value font size shared by the four KPIs (largest that all fit)."""

        nombres = ("kpi_hoy", "kpi_semana", "kpi_mes", "kpi_ventas")
        tarjetas = [getattr(self, nombre, None) for nombre in nombres]
        if any(tarjeta is None for tarjeta in tarjetas):
            return None
        if any(tarjeta.winfo_width() < 30 for tarjeta in tarjetas):
            return None
        return min(tarjeta.calcular_fit() for tarjeta in tarjetas)

    def _cargar(self) -> None:
        try:
            with self.app.db.session() as session:
                panel = ServicioPanel(
                    session, uploads_dir=self.app.config_app.uploads_dir
                ).resumen()
        except DomainError as error:
            self.app.notificar(str(error), "error")
            return

        self.kpi_hoy.actualizar(
            float(panel.ventas_dia), detalle=f"{panel.ventas_dia_count} ventas"
        )
        self.kpi_semana.actualizar(
            float(panel.ventas_semana), detalle=f"{panel.ventas_semana_count} ventas"
        )
        self.kpi_mes.actualizar(
            float(panel.ventas_mes), detalle=f"{panel.ventas_mes_count} ventas"
        )
        self.kpi_ventas.actualizar(
            float(panel.numero_ventas), detalle="en total"
        )

        self.tendencia.cargar(panel.ventas_por_dia)
        self.barras.cargar(
            tuple(
                (item.nombre, item.unidades, item.ingresos)
                for item in panel.top_productos
            )
        )

        self._llenar_stock(panel.bajo_stock)
        self._llenar_recientes(panel.ultimas_ventas)

    def _llenar_stock(self, productos) -> None:
        for hijo in self.lista_stock.winfo_children():
            hijo.destroy()
        fuentes = theme.fuentes()
        if not productos:
            tk.Label(
                self.lista_stock,
                text="Todo el inventario está saludable.",
                bg=theme.SURFACE,
                fg=theme.MUTED,
                font=fuentes["small"],
                anchor="w",
            ).pack(anchor="w")
            return
        for producto in productos:
            fila = tk.Frame(self.lista_stock, bg=theme.SURFACE)
            fila.pack(fill="x", pady=(0, 8))

            lienzo = tk.Canvas(
                fila, width=36, height=36, bg=theme.SURFACE, highlightthickness=0, bd=0
            )
            fuente = ruta_imagen_producto(producto.imagen)
            foto = ImageTk.PhotoImage(effects.miniatura(fuente, (36, 36), radio=9))
            fila._foto = foto  # keep a reference so it is not garbage collected
            lienzo.create_image(0, 0, anchor="nw", image=foto)
            lienzo.pack(side="left", padx=(0, 8))

            textos = tk.Frame(fila, bg=theme.SURFACE)
            textos.pack(side="left", fill="x", expand=True)
            nombre = tk.Label(
                textos,
                text=producto.nombre,
                bg=theme.SURFACE,
                fg=theme.INK,
                font=fuentes["base"],
                anchor="w",
            )
            nombre.pack(anchor="w")
            categoria = tk.Label(
                textos,
                text=producto.categoria or "Sin categoría",
                bg=theme.SURFACE,
                fg=theme.MUTED,
                font=fuentes["small"],
                anchor="w",
            )
            categoria.pack(anchor="w")

            if producto.stock == 0:
                pildora = _pildora(fila, "Agotado", "#FBE3E3", theme.WARN)
            else:
                pildora = _pildora(
                    fila, f"{producto.stock} u.", theme.ACCENT_SOFT, theme.ACCENT_DARK
                )
            pildora.pack(side="right")

            _enlazar_hover(
                fila,
                [fila, textos, nombre, categoria, pildora],
                [fila, lienzo, textos, nombre, categoria, pildora],
            )

    def _llenar_recientes(self, ventas) -> None:
        for hijo in self.lista_recientes.winfo_children():
            hijo.destroy()
        fuentes = theme.fuentes()
        if not ventas:
            tk.Label(
                self.lista_recientes,
                text="Aún no hay ventas.",
                bg=theme.SURFACE,
                fg=theme.MUTED,
                font=fuentes["small"],
                anchor="w",
            ).pack(anchor="w")
            return
        for venta in ventas:
            fila = tk.Frame(self.lista_recientes, bg=theme.SURFACE)
            fila.pack(fill="x", pady=(0, 8))

            izquierda = tk.Frame(fila, bg=theme.SURFACE)
            izquierda.pack(side="left", fill="x", expand=True)
            principal = tk.Label(
                izquierda,
                text=f"#{venta.id} · {venta.vendedor}",
                bg=theme.SURFACE,
                fg=theme.INK,
                font=fuentes["base"],
                anchor="w",
            )
            principal.pack(anchor="w")
            hora = tk.Label(
                izquierda,
                text=_hora_local(venta.fecha),
                bg=theme.SURFACE,
                fg=theme.MUTED,
                font=fuentes["small"],
                anchor="w",
            )
            hora.pack(anchor="w")

            derecha = tk.Frame(fila, bg=theme.SURFACE)
            derecha.pack(side="right")
            monto = tk.Label(
                derecha,
                text=formatear_moneda(venta.total),
                bg=theme.SURFACE,
                fg=theme.INK,
                font=fuentes["bold"],
            )
            monto.pack(side="right", padx=(8, 0))
            fondo, color, texto = _colores_estado(venta.estado)
            pildora = _pildora(derecha, texto, fondo, color)
            pildora.pack(side="right")

            _enlazar_hover(
                fila,
                [fila, izquierda, principal, hora, derecha, monto, pildora],
                [fila, izquierda, principal, hora, derecha, monto, pildora],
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
