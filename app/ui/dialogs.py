"""Themed modal dialogs for text input and destructive confirmations."""

from __future__ import annotations

from tkinter import ttk

from . import theme
from .widgets import Campo, DialogoBase


# [POO] Diálogo que hereda de DialogoBase y reutiliza su estructura modal; añade
# un campo de texto y su validación.
class DialogoTexto(DialogoBase):
    def __init__(
        self,
        master,
        titulo: str,
        etiqueta: str,
        *,
        valor: str = "",
        ayuda: str = "",
        ancho: int = 480,
        alto: int = 280,
    ) -> None:
        super().__init__(master, titulo, ancho=ancho, alto=alto)
        self.resultado: str | None = None

        if ayuda:
            ttk.Label(
                self.cuerpo,
                text=ayuda,
                style="CardMuted.TLabel",
                wraplength=ancho - 80,
            ).pack(anchor="w", pady=(0, 14))

        self.campo = Campo(
            self.cuerpo,
            etiqueta,
            valor=valor,
            estilo_fondo="Card.TFrame",
            estilo_etiqueta="CardMuted.TLabel",
        )
        self.campo.pack(fill="x")
        self.campo.focus()

        self.error = ttk.Label(
            self.cuerpo,
            text="",
            style="CardMuted.TLabel",
            foreground=theme.WARN,
            wraplength=ancho - 80,
        )
        self.error.pack(anchor="w", pady=(8, 0))

        self.boton_secundario("Cancelar", self.destroy)
        self.boton("Guardar", self._aceptar)
        self.bind("<Return>", lambda _e: self._aceptar())
        self.bind("<Escape>", lambda _e: self.destroy())

    def _aceptar(self) -> None:
        valor = self.campo.get().strip()
        if not valor:
            self.error.configure(text="Escribe un valor para continuar.")
            return
        self.resultado = valor
        self.destroy()


# [POO] Variante del diálogo modal base para confirmar acciones destructivas.
class DialogoConfirmacion(DialogoBase):
    def __init__(
        self,
        master,
        titulo: str,
        mensaje: str,
        *,
        detalle: str = "",
        texto: str = "Confirmar",
        peligro: bool = False,
        ancho: int = 500,
        alto: int = 250,
    ) -> None:
        super().__init__(master, titulo, ancho=ancho, alto=alto)
        self.confirmado = False

        ttk.Label(
            self.cuerpo, text=mensaje, style="CardH3.TLabel", wraplength=ancho - 80
        ).pack(anchor="w")
        if detalle:
            ttk.Label(
                self.cuerpo,
                text=detalle,
                style="CardMuted.TLabel",
                wraplength=ancho - 80,
            ).pack(anchor="w", pady=(10, 0))

        self.boton_secundario("Cancelar", self.destroy)
        self.boton(
            texto,
            self._aceptar,
            estilo="Danger.TButton" if peligro else "Accent.TButton",
        )
        self.bind("<Escape>", lambda _e: self.destroy())

    def _aceptar(self) -> None:
        self.confirmado = True
        self.destroy()


def pedir_texto(
    master,
    titulo: str,
    etiqueta: str,
    *,
    valor: str = "",
    ayuda: str = "",
) -> str | None:
    dialogo = DialogoTexto(master, titulo, etiqueta, valor=valor, ayuda=ayuda)
    dialogo.wait_window()
    return dialogo.resultado


def confirmar_accion(
    master,
    titulo: str,
    mensaje: str,
    *,
    detalle: str = "",
    texto: str = "Confirmar",
    peligro: bool = False,
) -> bool:
    dialogo = DialogoConfirmacion(
        master,
        titulo,
        mensaje,
        detalle=detalle,
        texto=texto,
        peligro=peligro,
    )
    dialogo.wait_window()
    return dialogo.confirmado
