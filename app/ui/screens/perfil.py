"""Administrator account screen."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from app.domain import DomainError
from app.services import ServicioAutenticacion

from .. import theme
from ..widgets import Badge, Boton, Campo, Tarjeta, Tooltip
from .base import Pantalla, encabezado


# [POO] Pantalla que hereda de Pantalla y permite editar los datos y la contraseña
# del usuario autenticado a través del servicio de autenticación.
class PerfilScreen(Pantalla):
    def __init__(self, master, app, **kwargs) -> None:
        self.usuario = None
        super().__init__(master, app, **kwargs)
        self._cargar()
        if self.usuario is not None:
            self._construir()
        else:
            ttk.Label(
                self,
                text="La cuenta ya no existe.",
                style="H2.TLabel",
            ).place(relx=0.5, rely=0.5, anchor="center")

    def _cargar(self) -> None:
        if self.app.sesion.usuario_id is None:
            return
        try:
            with self.app.db.session() as session:
                self.usuario = ServicioAutenticacion(session).obtener(
                    self.app.sesion.usuario_id
                )
        except DomainError:
            self.usuario = None

    def _construir(self) -> None:
        encabezado(
            self,
            "Mi cuenta",
            "Actualiza tus datos de acceso y tu contraseña.",
        ).pack(fill="x", pady=(0, 18))

        resumen = Tarjeta(self, padding=20)
        resumen.pack(fill="x", pady=(0, 16))
        resumen.columnconfigure(1, weight=1)
        iniciales = "".join(parte[0] for parte in self.usuario.nombre.split()[:2]).upper()
        avatar = tk.Canvas(
            resumen,
            width=54,
            height=54,
            bg=theme.SURFACE,
            highlightthickness=0,
            bd=0,
        )
        avatar.create_oval(1, 1, 53, 53, fill=theme.ACCENT_SOFT, outline="")
        avatar.create_text(
            27,
            27,
            text=iniciales or "?",
            fill=theme.ACCENT_DARK,
            font=(self.app.fuentes["base"][0], 18, "bold"),
        )
        avatar.grid(row=0, column=0, rowspan=2, padx=(0, 14))
        ttk.Label(resumen, text=self.usuario.nombre, style="CardH3.TLabel").grid(
            row=0, column=1, sticky="w"
        )
        ttk.Label(resumen, text=self.usuario.correo, style="CardMuted.TLabel").grid(
            row=1, column=1, sticky="w"
        )
        Badge(resumen, "Administrador").grid(row=0, column=2, rowspan=2, sticky="e")

        cuerpo = ttk.Frame(self, style="TFrame")
        cuerpo.pack(fill="both", expand=True)
        cuerpo.columnconfigure(0, weight=1, uniform="perfil")
        cuerpo.columnconfigure(1, weight=1, uniform="perfil")

        datos = Tarjeta(cuerpo, padding=24)
        datos.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        datos.columnconfigure(0, weight=1)
        ttk.Label(datos, text="Datos de la cuenta", style="CardH3.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 14)
        )
        self.nombre = Campo(
            datos,
            "Nombre",
            valor=self.usuario.nombre,
            estilo_fondo="Card.TFrame",
            estilo_etiqueta="CardMuted.TLabel",
        )
        self.nombre.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        self.correo = Campo(
            datos,
            "Correo electrónico",
            valor=self.usuario.correo,
            estilo_fondo="Card.TFrame",
            estilo_etiqueta="CardMuted.TLabel",
        )
        self.correo.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        self.correo.entry.configure(state="disabled")
        Tooltip(self.correo.entry, "El correo de la cuenta no se puede cambiar.")
        self.telefono = Campo(
            datos,
            "Teléfono",
            valor=self.usuario.telefono or "",
            estilo_fondo="Card.TFrame",
            estilo_etiqueta="CardMuted.TLabel",
        )
        self.telefono.grid(row=3, column=0, sticky="ew", pady=(0, 12))
        self.error_datos = ttk.Label(datos, text="", style="Error.TLabel")
        self.error_datos.grid(row=4, column=0, sticky="w")
        self.error_datos.grid_remove()
        Boton(
            datos,
            text="Guardar cambios",
            style="Accent.TButton",
            command=self._guardar,
        ).grid(row=5, column=0, sticky="ew", pady=(14, 0))

        clave = Tarjeta(cuerpo, padding=24)
        clave.grid(row=0, column=1, sticky="nsew", padx=(12, 0))
        clave.columnconfigure(0, weight=1)
        ttk.Label(clave, text="Cambiar contraseña", style="CardH3.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 14)
        )
        self.actual = Campo(
            clave,
            "Contraseña actual",
            show="•",
            estilo_fondo="Card.TFrame",
            estilo_etiqueta="CardMuted.TLabel",
        )
        self.actual.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        self.nueva = Campo(
            clave,
            "Contraseña nueva",
            show="•",
            estilo_fondo="Card.TFrame",
            estilo_etiqueta="CardMuted.TLabel",
        )
        self.nueva.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        self.confirmacion = Campo(
            clave,
            "Confirmar contraseña",
            show="•",
            estilo_fondo="Card.TFrame",
            estilo_etiqueta="CardMuted.TLabel",
        )
        self.confirmacion.grid(row=3, column=0, sticky="ew", pady=(0, 12))
        self.error_clave = ttk.Label(clave, text="", style="Error.TLabel")
        self.error_clave.grid(row=4, column=0, sticky="w")
        self.error_clave.grid_remove()
        Boton(
            clave,
            text="Actualizar contraseña",
            style="Accent.TButton",
            command=self._cambiar_clave,
        ).grid(row=5, column=0, sticky="ew", pady=(14, 0))

    def _guardar(self) -> None:
        self.error_datos.configure(text="")
        self.error_datos.grid_remove()
        try:
            with self.app.db.session() as session:
                usuario = ServicioAutenticacion(session).actualizar_perfil(
                    self.app.sesion.usuario_id,
                    self.nombre.get(),
                    self.telefono.get(),
                )
        except DomainError as error:
            self.error_datos.configure(text=str(error))
            self.error_datos.grid()
            return
        self.usuario = usuario
        self.app.sesion.actualizar(usuario)
        self.app.refrescar_navegacion()
        self.app.notificar("Datos actualizados.", "ok")

    def _cambiar_clave(self) -> None:
        self.error_clave.configure(text="")
        self.error_clave.grid_remove()
        try:
            with self.app.db.session() as session:
                ServicioAutenticacion(session).cambiar_password(
                    self.app.sesion.usuario_id,
                    self.actual.get(),
                    self.nueva.get(),
                    self.confirmacion.get(),
                )
        except DomainError as error:
            self.error_clave.configure(text=str(error))
            self.error_clave.grid()
            return
        self.actual.set("")
        self.nueva.set("")
        self.confirmacion.set("")
        self.app.notificar("Contraseña actualizada.", "ok")
