"""Administrator login."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from config import ASSETS_DIR
from PIL import Image, ImageTk

from app.domain import DomainError
from app.services import ServicioAutenticacion

from .. import effects, theme
from ..surfaces import Superficie
from ..widgets import Boton, Campo
from .base import Pantalla

# The brand panel is a fixed-width column; its height follows the window.
_PANEL_ANCHO = 430
_PANEL_MARGEN = 42


# [POO] Pantalla que hereda de Pantalla y compone el panel de marca y el formulario
# de acceso; delega la autenticación al servicio correspondiente.
class LoginScreen(Pantalla):
    def __init__(self, master, app, **kwargs) -> None:
        self._foto_base = self._cargar_portada()
        self._portada_cache: dict[tuple[int, int], Image.Image] = {}
        self._portada_tarea = None
        self._portada_imagen = None
        self._portada_panel = None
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

        tarjeta = Superficie(derecha, padding=38)
        tarjeta.grid(row=1, column=0, padx=40)
        cuerpo = tarjeta.cuerpo
        cuerpo.columnconfigure(0, weight=1)

        ttk.Label(
            cuerpo, text="Acceso administrativo", style="CardH3.TLabel"
        ).grid(row=0, column=0, sticky="w")
        ttk.Label(
            cuerpo,
            text="Ingresa para administrar inventario, ventas y caja.",
            style="CardMuted.TLabel",
            wraplength=340,
        ).grid(row=1, column=0, sticky="w", pady=(4, 18))

        self.correo = Campo(
            cuerpo,
            "Correo electrónico",
            estilo_fondo="Card.TFrame",
            estilo_etiqueta="CardMuted.TLabel",
        )
        self.correo.grid(row=2, column=0, sticky="ew", pady=(0, 12))

        self.password = Campo(
            cuerpo,
            "Contraseña",
            show="•",
            estilo_fondo="Card.TFrame",
            estilo_etiqueta="CardMuted.TLabel",
        )
        self.password.grid(row=3, column=0, sticky="ew")

        self.error = ttk.Label(cuerpo, text="", style="Error.TLabel", wraplength=340)
        self.error.grid(row=4, column=0, sticky="w", pady=(10, 0))
        self.error.grid_remove()

        Boton(
            cuerpo,
            text="Entrar",
            style="Accent.TButton",
            command=self._enviar,
        ).grid(row=5, column=0, sticky="ew", pady=(16, 0))

        if self.app.config_app.allow_dev_seed_password:
            ttk.Label(
                cuerpo,
                text="Desarrollo: admin@example.com / admin123",
                style="CardMuted.TLabel",
                wraplength=340,
            ).grid(row=6, column=0, sticky="w", pady=(16, 0))

        self.correo.entry.bind("<Return>", lambda _e: self.password.focus())
        self.password.entry.bind("<Return>", lambda _e: self._enviar())

    # -- brand panel -----------------------------------------------------

    def _panel_marca(self) -> None:
        """Fixed column: real cover photo, warm gradient overlay, light copy."""

        panel = tk.Canvas(
            self,
            bg=theme.INK,
            width=_PANEL_ANCHO,
            highlightthickness=0,
            bd=0,
        )
        panel.pack(side="left", fill="y")
        panel.bind("<Configure>", self._programar_portada)
        self._portada_panel = panel
        self._programar_portada()

    def _cargar_portada(self) -> Image.Image | None:
        for nombre in ("portada.webp", "portada.png"):
            ruta = ASSETS_DIR / "img" / nombre
            try:
                if ruta.exists():
                    with Image.open(ruta) as foto:
                        return foto.convert("RGB").copy()
            except Exception:
                continue
        return None

    def _programar_portada(self, _event=None) -> None:
        if self._portada_tarea is not None:
            try:
                self.after_cancel(self._portada_tarea)
            except tk.TclError:
                pass
        self._portada_tarea = self.after(60, self._render_portada)

    def _render_portada(self) -> None:
        self._portada_tarea = None
        panel = self._portada_panel
        try:
            if panel is None or not panel.winfo_exists():
                return
            ancho = panel.winfo_width()
            alto = panel.winfo_height()
            if ancho < 2 or alto < 2:
                return
            panel.delete("all")
            if self._foto_base is not None:
                compuesta = self._componer_portada(ancho, alto)
                self._portada_imagen = ImageTk.PhotoImage(compuesta)
                panel.create_image(
                    0, 0, anchor="nw", image=self._portada_imagen, tags="foto"
                )
            self._dibujar_textos(ancho, alto)
        except tk.TclError:
            return

    def _componer_portada(self, ancho: int, alto: int) -> Image.Image:
        clave = (ancho, alto)
        cache = self._portada_cache.get(clave)
        if cache is not None:
            return cache

        base = self._foto_base
        escala = max(ancho / base.width, alto / base.height)
        nuevo = (
            max(1, int(base.width * escala + 0.5)),
            max(1, int(base.height * escala + 0.5)),
        )
        try:
            remuestreo = Image.Resampling.LANCZOS
        except AttributeError:  # Pillow < 9.1
            remuestreo = Image.LANCZOS
        foto = base.resize(nuevo, remuestreo)
        x = (foto.width - ancho) // 2
        y = (foto.height - alto) // 2
        foto = foto.crop((x, y, x + ancho, y + alto)).convert("RGBA")

        # Dark, warm gradient overlay so the light copy stays legible.
        capa = effects.degradado(ancho, alto, "#1B120A", "#5C3720", diagonal=True)
        alfa = capa.getchannel("A").point(lambda a: int(a * 0.82))
        capa.putalpha(alfa)

        compuesta = Image.alpha_composite(foto, capa)
        if len(self._portada_cache) >= 2:
            self._portada_cache.clear()
        self._portada_cache[clave] = compuesta
        return compuesta

    def _dibujar_textos(self, ancho: int, alto: int) -> None:
        panel = self._portada_panel
        fuentes = self.app.fuentes
        x = _PANEL_MARGEN

        panel.create_text(
            x,
            52,
            text="Espiga",
            anchor="nw",
            fill=theme.SURFACE,
            font=(fuentes["h1"][0], 40, "bold"),
        )
        panel.create_text(
            x,
            128,
            text="Inventario y caja para el día a día.",
            anchor="nw",
            fill="#F6E9D9",
            font=(fuentes["h2"][0], 22, "bold"),
            width=330,
            justify="left",
        )

        y = 250
        for texto in (
            "Control de stock y bajo inventario",
            "Ventas en efectivo con cálculo de cambio",
            "Historial, reportes y exportación CSV",
        ):
            panel.create_text(
                x,
                y,
                text=f"—  {texto}",
                anchor="nw",
                fill="#E8D9C7",
                font=fuentes["base"],
            )
            y += 26

        panel.create_text(
            x,
            alto - 34,
            text="Sistema interno · acceso solo para administración",
            anchor="sw",
            fill="#CBB69E",
            font=fuentes["small"],
        )

    def destroy(self) -> None:
        if self._portada_tarea is not None:
            try:
                self.after_cancel(self._portada_tarea)
            except tk.TclError:
                pass
            self._portada_tarea = None
        super().destroy()

    # -- authentication --------------------------------------------------

    def _enviar(self) -> None:
        self.error.configure(text="")
        self.error.grid_remove()
        try:
            with self.app.db.session() as session:
                usuario = ServicioAutenticacion(session).autenticar(
                    self.correo.get(), self.password.get()
                )
        except DomainError as error:
            self.error.configure(text=str(error))
            self.error.grid()
            return
        self.app.iniciar_sesion(usuario)
