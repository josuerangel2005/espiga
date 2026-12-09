"""Common base class and layout helpers for screens."""

from __future__ import annotations

from tkinter import ttk

from .. import theme


class Pantalla(ttk.Frame):
    def __init__(self, master, app, **kwargs) -> None:
        kwargs.setdefault("padding", (28, 24))
        super().__init__(master, style="TFrame", **kwargs)
        self.app = app

    def sesion_db(self):
        return self.app.db.session()


def encabezado(master, titulo: str, subtitulo: str = "") -> ttk.Frame:
    marco = ttk.Frame(master, style="TFrame")
    ttk.Label(marco, text=titulo, style="H2.TLabel").pack(anchor="w")
    if subtitulo:
        ttk.Label(marco, text=subtitulo, style="Muted.TLabel").pack(anchor="w", pady=(4, 0))
    return marco



def tarjeta(master, **kwargs) -> ttk.Frame:
    kwargs.setdefault("style", "Card.TFrame")
    kwargs.setdefault("padding", theme.PAD)
    return ttk.Frame(master, **kwargs)


def texto_vacio(master, mensaje: str, *, icono: str = "") -> ttk.Frame:
    marco = ttk.Frame(master, style="TFrame")
    if icono:
        ttk.Label(marco, text=icono, style="H1.TLabel").pack(pady=(0, 8))
    ttk.Label(marco, text=mensaje, style="Muted.TLabel").pack()
    return marco
