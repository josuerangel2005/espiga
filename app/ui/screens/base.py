"""Common base class and layout helpers for screens."""

from __future__ import annotations

from tkinter import ttk

from .. import theme
from ..widgets import Tarjeta


# [POO] Clase base de todas las pantallas: hereda de ttk.Frame y aporta el acceso
# a la sesión de base de datos, de modo que las vistas concretas la extienden.
class Pantalla(ttk.Frame):
    def __init__(self, master, app, **kwargs) -> None:
        kwargs.setdefault("padding", (28, 24))
        super().__init__(master, style="TFrame", **kwargs)
        self.app = app

    def sesion_db(self):
        return self.app.db.session()


# [Funcional] Helpers de composición que arman grupos de widgets y los devuelven;
# son de estilo funcional, aunque crean objetos de Tk (no son puros).
def encabezado(master, titulo: str, subtitulo: str = "") -> ttk.Frame:
    marco = ttk.Frame(master, style="TFrame")
    ttk.Label(marco, text=titulo, style="H2.TLabel").pack(anchor="w")
    if subtitulo:
        ttk.Label(marco, text=subtitulo, style="Muted.TLabel").pack(anchor="w", pady=(4, 0))
    return marco



def encabezado_acciones(
    master, titulo: str, subtitulo: str = ""
) -> tuple[ttk.Frame, ttk.Frame]:
    cabecera = ttk.Frame(master, style="TFrame")
    cabecera.pack(fill="x")
    encabezado(cabecera, titulo, subtitulo).pack(side="left")
    acciones = ttk.Frame(cabecera, style="TFrame")
    acciones.pack(side="right")
    return cabecera, acciones


def tarjeta(master, **kwargs) -> ttk.Frame:
    kwargs.pop("style", None)
    kwargs.setdefault("padding", theme.PAD)
    return Tarjeta(master, **kwargs)


def texto_vacio(master, mensaje: str, *, icono: str = "") -> ttk.Frame:
    marco = ttk.Frame(master, style="TFrame")
    if icono:
        ttk.Label(marco, text=icono, style="H1.TLabel").pack(pady=(0, 8))
    ttk.Label(marco, text=mensaje, style="Muted.TLabel").pack()
    return marco
