"""Administrator login."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from app.domain import DomainError
from app.services import ServicioAutenticacion

from .. import theme
from ..widgets import Boton, Campo, Tarjeta
from .base import Pantalla


class LoginScreen(Pantalla):
    def __init__(self, master, app, **kwargs) -> None:
        super().__init__(master, app, padding=0, **kwargs)
        self._construir()
        self.correo.focus()

    def _construir(self) -> None:
        self._panel_marca()

        derecha = ttk.Frame(self, style="TFrame")
        derecha.pack(side="left", fill="both", expand=True)
        derecha.rowconfigure(0, weight=1)
        derecha.rowconfigure(2, weight=1)
        derecha.columnconfigure(0, weight=1)

        tarjeta = Tarjeta(derecha, padding=38)
        tarjeta.grid(row=1, column=0, padx=40)
        tarjeta.columnconfigure(0, weight=1)

        ttk.Label(tarjeta, text="Acceso administrativo", style="CardH3.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            tarjeta,
            text="Ingresa para administrar inventario, ventas y caja.",
            style="CardMuted.TLabel",
            wraplength=340,
        ).grid(row=1, column=0, sticky="w", pady=(4, 18))

        self.correo = Campo(
            tarjeta,
            "Correo electrónico",
            estilo_fondo="Card.TFrame",
            estilo_etiqueta="CardMuted.TLabel",
        )
        self.correo.grid(row=2, column=0, sticky="ew", pady=(0, 12))

        self.password = Campo(
            tarjeta,
            "Contraseña",
            show="•",
            estilo_fondo="Card.TFrame",
            estilo_etiqueta="CardMuted.TLabel",
        )
        self.password.grid(row=3, column=0, sticky="ew")

        self.error = ttk.Label(tarjeta, text="", style="Error.TLabel", wraplength=340)
        self.error.grid(row=4, column=0, sticky="w", pady=(10, 0))

        Boton(
            tarjeta,
            text="Entrar",
            style="Accent.TButton",
            command=self._enviar,
        ).grid(row=5, column=0, sticky="ew", pady=(16, 0))

        if self.app.config_app.allow_dev_seed_password:
            ttk.Label(
                tarjeta,
                text="Desarrollo: admin@example.com / admin123",
                style="CardMuted.TLabel",
                wraplength=340,
            ).grid(row=6, column=0, sticky="w", pady=(16, 0))

        self.correo.entry.bind("<Return>", lambda _e: self.password.focus())
        self.password.entry.bind("<Return>", lambda _e: self._enviar())

    def _panel_marca(self) -> None:
        panel = tk.Frame(self, bg=theme.INK, width=430)
        panel.pack(side="left", fill="y")
        panel.pack_propagate(False)

        interior = tk.Frame(panel, bg=theme.INK, padx=42, pady=48)
        interior.pack(fill="both", expand=True)

        tk.Label(
            interior,
            text="Espiga",
            bg=theme.INK,
            fg=theme.SURFACE,
            font=(self.app.fuentes["h1"][0], 40, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(10, 8))
        tk.Label(
            interior,
            text="Inventario y caja para el día a día.",
            bg=theme.INK,
            fg="#F6E9D9",
            font=(self.app.fuentes["h2"][0], 22, "bold"),
            justify="left",
            wraplength=330,
            anchor="w",
        ).pack(fill="x", pady=(0, 30))

        for texto in (
            "Control de stock y bajo inventario",
            "Ventas en efectivo con cálculo de cambio",
            "Historial, reportes y exportación CSV",
        ):
            tk.Label(
                interior,
                text=f"—  {texto}",
                bg=theme.INK,
                fg="#D8C6B1",
                font=self.app.fuentes["base"],
                justify="left",
                anchor="w",
            ).pack(fill="x", pady=4)

        tk.Label(
            interior,
            text="Sistema interno · acceso solo para administración",
            bg=theme.INK,
            fg="#A99884",
            font=self.app.fuentes["small"],
            justify="left",
            anchor="w",
        ).pack(side="bottom", fill="x")

    def _enviar(self) -> None:
        self.error.configure(text="")
        try:
            with self.app.db.session() as session:
                usuario = ServicioAutenticacion(session).autenticar(
                    self.correo.get(), self.password.get()
                )
        except DomainError as error:
            self.error.configure(text=str(error))
            return
        self.app.iniciar_sesion(usuario)
