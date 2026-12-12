"""Tkinter application shell for the internal inventory and cash register."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

import customtkinter as ctk

from app.infrastructure.database import Database
from config import Config

from PIL import ImageTk

from . import effects, theme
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


# [POO] Ventana raíz que hereda de tk.Tk y compone sesión, caché de imágenes,
# animadores y pantallas; centraliza la navegación entre vistas.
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

        self.nav = ttk.Frame(barra, style="Header.TFrame", padding=(20, 0, 20, 6))
        self.nav.pack(fill="x")

        self._sombra = tk.Canvas(self, height=8, bg=theme.BG, highlightthickness=0, bd=0)
        self._sombra.pack(fill="x")
        self._sombra_img = None
        self._sombra.bind("<Configure>", self._pintar_sombra)

        self.contenido = ttk.Frame(self, style="TFrame")
        self.contenido.pack(fill="both", expand=True)

        self.pie = ttk.Frame(self, style="Footer.TFrame", padding=(24, 8))
        self.pie.pack(fill="x", side="bottom")
        self._construir_pie()

        self.toast = ctk.CTkFrame(
            self.contenido,
            fg_color=theme.SURFACE,
            corner_radius=14,
            border_width=1,
            border_color=theme.BORDER,
        )
        self.toast_punto = ctk.CTkFrame(
            self.toast,
            width=10,
            height=10,
            corner_radius=5,
            fg_color=theme.OK,
        )
        self.toast_punto.pack(side="left", padx=(14, 0))
        self.toast_punto.pack_propagate(False)
        self.toast_texto = ctk.CTkLabel(
            self.toast,
            text="",
            text_color=theme.INK,
            font=self.fuentes["bold"],
            anchor="w",
            justify="left",
        )
        self.toast_texto.pack(side="left", padx=(10, 18), pady=12)
        self._toast_animador = Animador(self.toast)
        self._nav_anim = Animador(self)
        self._refrescar_navegacion()

    def _pintar_sombra(self, _event=None) -> None:
        ancho = self._sombra.winfo_width()
        if ancho <= 1:
            return
        imagen = effects.degradado(ancho, 8, "#E9DFD2", theme.BG)
        self._sombra_img = ImageTk.PhotoImage(imagen)
        self._sombra.delete("all")
        self._sombra.create_image(0, 0, image=self._sombra_img, anchor="nw")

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
        saludo = nombre[0] if nombre else "Sesión activa"
        inicial = (saludo[:1] or "E").upper()

        avatar = tk.Canvas(
            self.cuenta,
            width=34,
            height=34,
            bg=theme.SURFACE,
            highlightthickness=0,
            bd=0,
        )
        avatar.create_oval(1, 1, 33, 33, fill=theme.ACCENT_SOFT, outline="")
        avatar.create_text(
            17,
            17,
            text=inicial,
            fill=theme.ACCENT_DARK,
            font=(self.fuentes["base"][0], 13, "bold"),
        )
        avatar.pack(side="left", padx=(0, 8))

        tk.Label(
            self.cuenta,
            text=saludo,
            bg=theme.SURFACE,
            fg=theme.MUTED,
            font=self.fuentes["small"],
        ).pack(side="left", padx=(0, 10))
        Boton(
            self.cuenta,
            text="Mi cuenta",
            style="Link.TButton",
            command=lambda: self.mostrar("perfil"),
        ).pack(side="left", padx=(0, 2))
        Boton(
            self.cuenta,
            text="Salir",
            style="Link.TButton",
            command=self.cerrar_sesion,
        ).pack(side="left")

    def _enlace_nav(self, texto: str, destino: str) -> None:
        activo = self._pantalla_actual == destino
        marco = tk.Frame(self.nav, bg=theme.SURFACE, cursor="hand2")
        marco.pack(side="left", padx=(0, 1))
        etiqueta = tk.Label(
            marco,
            text=texto,
            bg=theme.SURFACE,
            fg=theme.ACCENT_DARK if activo else theme.MUTED,
            font=(self.fuentes["base"][0], 11, "bold" if activo else "normal"),
            padx=9,
            pady=6,
            cursor="hand2",
        )
        etiqueta.pack()
        subrayado = tk.Frame(marco, bg=theme.ACCENT, height=2)

        def paso(valor: float) -> None:
            if not subrayado.winfo_exists():
                return
            if not subrayado.winfo_manager():
                subrayado.place(relx=0.0, rely=1.0, anchor="sw", relwidth=valor)
            else:
                subrayado.place_configure(relwidth=valor)

        if activo:
            subrayado.place(relx=0.0, rely=1.0, anchor="sw", relwidth=0.0)
            self._nav_anim.cancelar()
            self._nav_anim.valor(
                paso,
                0.0,
                1.0,
                duracion=theme.TOKENS.motion_base,
            )

        def entrar(_event=None) -> None:
            if self._pantalla_actual != destino:
                etiqueta.configure(bg=theme.SURFACE_ALT)
                marco.configure(bg=theme.SURFACE_ALT)

        def salir(_event=None) -> None:
            etiqueta.configure(bg=theme.SURFACE)
            marco.configure(bg=theme.SURFACE)

        for widget in (marco, etiqueta):
            widget.bind("<Button-1>", lambda _event, d=destino: self.mostrar(d))
            widget.bind("<Enter>", entrar)
            widget.bind("<Leave>", salir)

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
        # A freshly packed screen stacks above the placed toast; keep the toast
        # on top so it stays visible when navigating while it is showing.
        self.toast.lift()

    # [Funcional] Fábrica basada en un diccionario de lambdas: cada entrada crea
    # una pantalla bajo demanda (imports diferidos para evitar ciclos).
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
            "info": theme.ACCENT,
        }
        self._toast_animador.cancelar()
        if self._toast_after is not None:
            try:
                self.after_cancel(self._toast_after)
            except tk.TclError:
                pass
        self.toast_texto.configure(text=mensaje)
        self.toast_punto.configure(fg_color=colores.get(tipo, theme.ACCENT))
        # Live inside the content area, above the footer. Anchoring the toast
        # to the bottom edge keeps it clear of the screen header actions.
        self.toast.place(relx=1.0, rely=1.0, x=-16, y=8, anchor="se")
        self.toast.lift()
        self._toast_animador.valor(
            lambda valor: self.toast.place_configure(y=valor),
            8,
            -16,
            duracion=theme.TOKENS.motion_base,
        )
        self._toast_after = self.after(4200, self._ocultar_toast)

    def _ocultar_toast(self) -> None:
        self._toast_after = None
        self._toast_animador.valor(
            lambda valor: self.toast.place_configure(y=valor),
            -16,
            8,
            duracion=theme.TOKENS.motion_fast,
            on_done=self.toast.place_forget,
        )

    def manejar_error(self, error: Exception) -> None:
        messagebox.showerror("Error", str(error), parent=self)
