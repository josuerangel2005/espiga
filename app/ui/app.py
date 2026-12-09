"""Tkinter application shell for the internal inventory and cash register."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

import customtkinter as ctk

from app.infrastructure.database import Database
from config import Config

from . import theme
from .motion import Animador
from .widgets import Boton, ImagenCache

ADMIN_SCREENS = {
    "admin_panel",
    "caja",
    "cierre_caja",
    "ventas",
    "productos",
    "categorias",
    "inventario",
    "perfil",
}


class App(tk.Tk):
    def __init__(self, config_app: Config, database: Database) -> None:
        super().__init__()
        self.config_app = config_app
        self.db = database
        from app.sesion import Sesion

        self.sesion = Sesion()
        self.fuentes = theme.aplicar_tema(self)
        self.imagenes = ImagenCache()
        self._actual: ttk.Frame | None = None
        self._pantalla_actual = "login"
        self._toast_after: str | None = None
        self._redimension_after: str | None = None

        self.title("Espiga · Inventario y caja")
        self.geometry("1180x800")
        self.minsize(980, 660)
        self._centrar()
        self._construir()
        self.mostrar("login")
        self.bind("<Configure>", self._programar_redimension, add="+")

    def _centrar(self) -> None:
        self.update_idletasks()
        ancho = self.winfo_screenwidth()
        alto = self.winfo_screenheight()
        x = max(0, (ancho - 1180) // 2)
        y = max(0, (alto - 800) // 2)
        self.geometry(f"1180x800+{x}+{y}")

    def _construir(self) -> None:
        barra = ttk.Frame(self, style="Header.TFrame")
        barra.pack(fill="x")

        superior = ttk.Frame(barra, style="Header.TFrame", padding=(24, 10, 24, 4))
        superior.pack(fill="x")
        self._construir_marca(superior)
        self.cuenta = ttk.Frame(superior, style="Header.TFrame")
        self.cuenta.pack(side="right")

        self.nav = ttk.Frame(barra, style="Header.TFrame", padding=(24, 0, 24, 8))
        self.nav.pack(fill="x")

        ttk.Separator(self, orient="horizontal").pack(fill="x")
        self.contenido = ttk.Frame(self, style="TFrame")
        self.contenido.pack(fill="both", expand=True)

        self.pie = ttk.Frame(self, style="Footer.TFrame", padding=(24, 12))
        self.pie.pack(fill="x", side="bottom")
        self._construir_pie()

        self.toast = ctk.CTkLabel(
            self,
            text="",
            fg_color=theme.INK,
            text_color=theme.SURFACE,
            corner_radius=10,
            height=40,
            width=0,
            font=self.fuentes["bold"],
        )
        self._toast_animador = Animador(self.toast)
        self._refrescar_navegacion()

    def _construir_marca(self, master) -> None:
        marca = tk.Frame(master, bg=theme.SURFACE)
        marca.pack(side="left")
        titulo = tk.Label(
            marca,
            text="Espiga",
            bg=theme.SURFACE,
            fg=theme.INK,
            font=(self.fuentes["h1"][0], 24, "bold"),
        )
        titulo.pack(side="left")
        titulo.configure(cursor="hand2")
        titulo.bind("<Button-1>", lambda _e: self._ir_inicio())
        tk.Label(
            marca,
            text="  inventario y caja",
            bg=theme.SURFACE,
            fg=theme.MUTED,
            font=self.fuentes["small"],
        ).pack(side="left", pady=(8, 0))

    def _ir_inicio(self) -> None:
        self.mostrar("admin_panel" if self.sesion.autenticado else "login")

    def _construir_pie(self) -> None:
        izquierda = ttk.Frame(self.pie, style="Footer.TFrame")
        izquierda.pack(side="left")
        ttk.Label(izquierda, text="Espiga", style="FooterStrong.TLabel").pack(side="left")
        detalles = "   ·   ".join(
            valor for valor in (self.config_app.direccion, self.config_app.horario) if valor
        )
        self._detalle_pie = ttk.Label(
            izquierda,
            text=("   " + detalles) if detalles else "   sistema interno",
            style="Footer.TLabel",
        )
        self._detalle_pie.pack(side="left")

        ttk.Label(
            self.pie,
            text="Acceso administrativo",
            style="Footer.TLabel",
        ).pack(side="right")

    def _programar_redimension(self, event) -> None:
        if event.widget is not self:
            return
        if self._redimension_after is not None:
            self.after_cancel(self._redimension_after)
        self._redimension_after = self.after(140, self._ajustar_responsive)

    def _ajustar_responsive(self) -> None:
        self._redimension_after = None
        detalle = getattr(self, "_detalle_pie", None)
        if detalle is None:
            return
        if self.winfo_width() < 1060:
            if detalle.winfo_manager():
                detalle.pack_forget()
        elif not detalle.winfo_manager():
            detalle.pack(side="left")

    def _refrescar_navegacion(self) -> None:
        for hijo in self.nav.winfo_children():
            hijo.destroy()
        for hijo in self.cuenta.winfo_children():
            hijo.destroy()

        if not self.sesion.autenticado:
            return

        enlaces = (
            ("Panel", "admin_panel"),
            ("Caja", "caja"),
            ("Cierre de caja", "cierre_caja"),
            ("Ventas", "ventas"),
            ("Productos", "productos"),
            ("Categorías", "categorias"),
            ("Inventario", "inventario"),
        )
        for texto, destino in enlaces:
            self._enlace_nav(texto, destino)

        nombre = (self.sesion.usuario.nombre if self.sesion.usuario else "").split()
        saludo = f"Hola, {nombre[0]}" if nombre else "Sesión activa"
        ttk.Label(self.cuenta, text=saludo, style="Muted.TLabel").pack(
            side="left", padx=(0, 12)
        )
        Boton(
            self.cuenta,
            text="Mi cuenta",
            style="Ghost.TButton",
            command=lambda: self.mostrar("perfil"),
        ).pack(side="left", padx=(0, 8))
        Boton(
            self.cuenta,
            text="Salir",
            style="Ghost.TButton",
            command=self.cerrar_sesion,
        ).pack(side="left")

    def _enlace_nav(self, texto: str, destino: str) -> None:
        activo = self._pantalla_actual == destino
        Boton(
            self.nav,
            text=texto,
            style="NavActive.TButton" if activo else "Nav.TButton",
            command=lambda: self.mostrar(destino),
        ).pack(side="left", padx=(0, 4))

    def mostrar(self, nombre: str, **kwargs) -> None:
        if not self.sesion.autenticado and nombre != "login":
            nombre = "login"
        if self.sesion.autenticado and nombre == "login":
            nombre = "admin_panel"
        if nombre in ADMIN_SCREENS and not self.sesion.es_admin:
            nombre = "login"

        fabrica = self._fabricas().get(nombre)
        if fabrica is None:
            return
        if self._actual is not None:
            self._actual.destroy()
        pantalla = fabrica(**kwargs)
        pantalla.pack(fill="both", expand=True)
        self._actual = pantalla
        self._pantalla_actual = nombre
        self._refrescar_navegacion()

    def _fabricas(self):
        from .screens.admin_categorias import AdminCategoriasScreen
        from .screens.admin_panel import AdminPanelScreen
        from .screens.admin_productos import AdminProductosScreen
        from .screens.caja import CajaScreen
        from .screens.caja_cierre import CierreCajaScreen
        from .screens.inventario import InventarioScreen
        from .screens.login import LoginScreen
        from .screens.perfil import PerfilScreen
        from .screens.ventas import VentasScreen

        return {
            "login": lambda **kw: LoginScreen(self.contenido, self, **kw),
            "admin_panel": lambda **kw: AdminPanelScreen(self.contenido, self, **kw),
            "caja": lambda **kw: CajaScreen(self.contenido, self, **kw),
            "cierre_caja": lambda **kw: CierreCajaScreen(self.contenido, self, **kw),
            "ventas": lambda **kw: VentasScreen(self.contenido, self, **kw),
            "productos": lambda **kw: AdminProductosScreen(self.contenido, self, **kw),
            "categorias": lambda **kw: AdminCategoriasScreen(self.contenido, self, **kw),
            "inventario": lambda **kw: InventarioScreen(self.contenido, self, **kw),
            "perfil": lambda **kw: PerfilScreen(self.contenido, self, **kw),
        }

    def iniciar_sesion(self, usuario) -> None:
        self.sesion.iniciar(usuario)
        self._refrescar_navegacion()
        self.mostrar("admin_panel")
        self.notificar(f"Bienvenido, {usuario.nombre}.", "ok")

    def cerrar_sesion(self) -> None:
        self.sesion.cerrar()
        self._refrescar_navegacion()
        self.mostrar("login")
        self.notificar("Sesión cerrada.", "info")

    def refrescar_navegacion(self) -> None:
        self._refrescar_navegacion()

    def notificar(self, mensaje: str, tipo: str = "info") -> None:
        colores = {
            "error": theme.WARN,
            "ok": theme.OK,
            "info": theme.INK,
        }
        self._toast_animador.cancelar()
        if self._toast_after is not None:
            try:
                self.after_cancel(self._toast_after)
            except tk.TclError:
                pass
        self.toast.configure(text=mensaje, fg_color=colores.get(tipo, theme.INK))
        self.toast.place(relx=0.5, rely=0.98, anchor="s")
        self.toast.lift()
        self._toast_animador.valor(
            lambda valor: self.toast.place_configure(rely=valor),
            0.98,
            0.94,
            duracion=theme.TOKENS.motion_base,
        )
        self._toast_after = self.after(4200, self._ocultar_toast)

    def _ocultar_toast(self) -> None:
        self._toast_after = None
        self._toast_animador.valor(
            lambda valor: self.toast.place_configure(rely=valor),
            0.94,
            0.98,
            duracion=theme.TOKENS.motion_fast,
            on_done=self.toast.place_forget,
        )

    def manejar_error(self, error: Exception) -> None:
        messagebox.showerror("Error", str(error), parent=self)
