"""Cash closing screen: preview the expected cash, record the count and review history."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from app.domain import DomainError
from app.services import ServicioCaja, formatear_moneda

from .. import theme
from ..surfaces import Superficie
from ..widgets import AreaTexto, Boton, Campo, Tabla
from .base import Pantalla, encabezado_acciones


# [Funcional] Función pura que formatea una fecha opcional para la tabla.
def _formatear_fecha(valor) -> str:
    return valor.strftime("%d/%m/%Y %H:%M") if valor else "Sin cierres previos"


# [POO] Pantalla que hereda de Pantalla y muestra el arqueo, además del historial
# de cierres obtenido del servicio de caja.
class CierreCajaScreen(Pantalla):
    def __init__(self, master, app, **kwargs) -> None:
        super().__init__(master, app, **kwargs)
        self._construir()
        self._previsualizar()
        self._cargar_historial()

    def _construir(self) -> None:
        cabecera, acciones = encabezado_acciones(
            self,
            "Cierre de caja",
            "Compara el efectivo esperado con el contado y guarda el arqueo.",
        )
        cabecera.pack_configure(pady=(0, 16))
        Boton(
            acciones,
            text="Actualizar",
            style="Ghost.TButton",
            command=self._actualizar,
        ).pack(side="left")

        cuerpo = ttk.Frame(self, style="TFrame")
        cuerpo.pack(fill="both", expand=True)
        cuerpo.columnconfigure(0, weight=0, minsize=360)
        cuerpo.columnconfigure(1, weight=1)
        cuerpo.rowconfigure(0, weight=1)

        self._construir_formulario(cuerpo)
        self._construir_historial(cuerpo)

    def _construir_formulario(self, master) -> None:
        tarjeta = Superficie(master, padding=16, margen=8)
        tarjeta.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        contenido = tarjeta.cuerpo
        contenido.columnconfigure(0, weight=1)

        ttk.Label(contenido, text="Arqueo del período", style="CardH3.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            contenido,
            text="El período cubre las ventas completadas desde el último cierre.",
            style="CardMuted.TLabel",
            wraplength=320,
            justify="left",
        ).grid(row=1, column=0, sticky="w", pady=(4, 12))

        resumen = ttk.Frame(contenido, style="Card.TFrame")
        resumen.grid(row=2, column=0, sticky="ew")
        resumen.columnconfigure(1, weight=1)

        self._resumen = {}
        filas = (
            ("desde", "Desde"),
            ("ventas", "Ventas en efectivo"),
            ("numero", "Número de ventas"),
        )
        for indice, (clave, etiqueta) in enumerate(filas):
            ttk.Label(resumen, text=etiqueta, style="CardMuted.TLabel").grid(
                row=indice, column=0, sticky="w", pady=2
            )
            valor = ttk.Label(resumen, text="—", style="CardH3.TLabel")
            valor.grid(row=indice, column=1, sticky="e", pady=2)
            self._resumen[clave] = valor

        ttk.Separator(contenido, orient="horizontal").grid(
            row=3, column=0, sticky="ew", pady=14
        )
        esperado = ttk.Frame(contenido, style="Card.TFrame")
        esperado.grid(row=4, column=0, sticky="ew")
        ttk.Label(esperado, text="Efectivo esperado", style="CardH3.TLabel").pack(
            side="left", anchor="s"
        )
        fuentes = theme.fuentes()
        self.esperado = tk.Label(
            esperado,
            text="—",
            font=fuentes["h2"],
            fg=theme.ACCENT_DARK,
            bg=theme.SURFACE,
        )
        self.esperado.pack(side="right", anchor="s")

        self.fondo = Campo(
            contenido,
            "Fondo inicial",
            valor="0",
            estilo_fondo="Card.TFrame",
            estilo_etiqueta="CardMuted.TLabel",
        )
        self.fondo.grid(row=5, column=0, sticky="ew", pady=(16, 10))
        self.fondo.entry.bind("<Return>", lambda _e: self._previsualizar())

        self.contado = Campo(
            contenido,
            "Efectivo contado",
            estilo_fondo="Card.TFrame",
            estilo_etiqueta="CardMuted.TLabel",
        )
        self.contado.grid(row=6, column=0, sticky="ew", pady=(0, 10))

        self.notas = AreaTexto(
            contenido,
            "Notas (opcional)",
            alto=3,
            estilo_fondo="Card.TFrame",
            estilo_etiqueta="CardMuted.TLabel",
        )
        self.notas.grid(row=7, column=0, sticky="ew", pady=(0, 14))

        botones = ttk.Frame(contenido, style="Card.TFrame")
        botones.grid(row=8, column=0, sticky="ew")
        Boton(
            botones,
            text="Previsualizar",
            style="Ghost.TButton",
            command=self._previsualizar,
        ).pack(side="left", padx=(0, 8))
        Boton(
            botones,
            text="Registrar cierre",
            style="Accent.TButton",
            command=self._cerrar,
        ).pack(side="right")

    def _construir_historial(self, master) -> None:
        tarjeta = Superficie(master, padding=16, margen=8)
        tarjeta.grid(row=0, column=1, sticky="nsew")
        contenido = tarjeta.cuerpo

        ttk.Label(contenido, text="Cierres recientes", style="CardH3.TLabel").pack(
            anchor="w", pady=(0, 10)
        )
        self.tabla = Tabla(
            contenido,
            {
                "fecha": ("Fecha", 150),
                "vendedor": ("Usuario", 106),
                "ventas": ("Ventas", 78),
                "esperado": ("Esperado", 96),
                "contado": ("Contado", 92),
                "diferencia": ("Diferencia", 112),
                "notas": ("Notas", 112),
            },
            alto=14,
            texto_vacio="Aún no hay cierres de caja.",
        )
        self.tabla.pack(fill="x", anchor="n")

    def _actualizar(self) -> None:
        self._previsualizar()
        self._cargar_historial()

    def _previsualizar(self) -> None:
        try:
            with self.app.db.session() as session:
                vista = ServicioCaja(session).previsualizar(
                    fondo_inicial=self.fondo.get()
                )
        except DomainError as error:
            self.app.notificar(str(error), "error")
            return
        self._resumen["desde"].configure(text=_formatear_fecha(vista.fecha_apertura))
        self._resumen["ventas"].configure(text=formatear_moneda(vista.ventas_efectivo))
        self._resumen["numero"].configure(text=str(vista.numero_ventas))
        self.esperado.configure(text=formatear_moneda(vista.efectivo_esperado))

    def _cargar_historial(self) -> None:
        with self.app.db.session() as session:
            cierres = ServicioCaja(session).historial()
        filas = []
        for cierre in cierres:
            filas.append(
                (
                    str(cierre.id),
                    (
                        cierre.fecha_cierre.strftime("%d/%m/%Y %H:%M"),
                        cierre.vendedor,
                        str(cierre.numero_ventas),
                        formatear_moneda(cierre.efectivo_esperado),
                        formatear_moneda(cierre.efectivo_contado),
                        formatear_moneda(cierre.diferencia),
                        cierre.notas,
                    ),
                )
            )
        self.tabla.cargar(filas)
        # Only negative differences are exceptions; zero and positive stay INK.
        for cierre in cierres:
            if cierre.diferencia >= 0:
                continue
            iid = str(cierre.id)
            if self.tabla.tree.exists(iid):
                self.tabla.tree.item(iid, tags=("estado_warn",))

    def _cerrar(self) -> None:
        try:
            with self.app.db.session() as session:
                ServicioCaja(session).cerrar(
                    fondo_inicial=self.fondo.get(),
                    efectivo_contado=self.contado.get(),
                    notas=self.notas.get() or None,
                    usuario_id=self.app.sesion.usuario_id,
                )
        except DomainError as error:
            self.app.notificar(str(error), "error")
            return
        self.contado.set("")
        self.notas.set("")
        self.app.notificar("Cierre de caja registrado.", "ok")
        self._actualizar()
