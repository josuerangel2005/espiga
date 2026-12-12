"""Shared design tokens, typography and hybrid CTk/ttk styling."""

from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from tkinter import font as tkfont
from tkinter import ttk

import customtkinter as ctk
import ttkbootstrap as tb

BG = "#FBF7F1"
SURFACE = "#FFFFFF"
SURFACE_ALT = "#F4ECE0"
INK = "#2B2118"
MUTED = "#7A6A58"
ACCENT = "#B5651D"
ACCENT_DARK = "#8C4A12"
ACCENT_SOFT = "#F3E2CE"
OK = "#2E7D32"
WARN = "#C62828"
BORDER = "#E4D7C6"
WHATSAPP = "#1F8A4C"
WHATSAPP_DARK = "#166B3A"

PAD = 20
PAD_SM = 10
RADIUS = 10
RADIUS_LG = 16


# [Funcional] Dataclass inmutable (frozen) que reúne los design tokens en un
# valor de solo lectura. Toma sus valores de las constantes del módulo, que
# también se usan directamente en la interfaz.
@dataclass(frozen=True, slots=True)
class Tokens:
    bg: str = BG
    surface: str = SURFACE
    surface_alt: str = SURFACE_ALT
    ink: str = INK
    muted: str = MUTED
    accent: str = ACCENT
    accent_dark: str = ACCENT_DARK
    accent_soft: str = ACCENT_SOFT
    ok: str = OK
    warn: str = WARN
    border: str = BORDER
    whatsapp: str = WHATSAPP
    whatsapp_dark: str = WHATSAPP_DARK
    pad: int = PAD
    pad_sm: int = PAD_SM
    radius: int = RADIUS
    radius_lg: int = RADIUS_LG
    space_xs: int = 4
    space_sm: int = 8
    space_md: int = 16
    space_lg: int = 24
    space_xl: int = 32
    motion_fast: int = 120
    motion_base: int = 180


TOKENS = Tokens()
_tema_registrado = False


def _pick(candidates: tuple[str, ...], fallback: str) -> str:
    available = set(tkfont.families())
    return next((name for name in candidates if name in available), fallback)


def fuentes() -> dict[str, tuple]:
    base = _pick(("Inter", "Segoe UI", "DejaVu Sans", "Noto Sans"), "Helvetica")
    title = _pick(("Georgia", "DejaVu Serif", "Noto Serif"), base)
    return {
        "base": (base, 11),
        "small": (base, 9),
        "bold": (base, 11, "bold"),
        "h1": (title, 30, "bold"),
        "h2": (title, 20, "bold"),
        "h3": (base, 14, "bold"),
        "price": (base, 14, "bold"),
    }


def _registrar_tema() -> None:
    global _tema_registrado
    if _tema_registrado:
        return
    tb.Theme(
        "espiga",
        primary=ACCENT,
        success=OK,
        info=WHATSAPP,
        warning="#C77D0A",
        danger=WARN,
        secondary=MUTED,
        neutral=MUTED,
        light={"background": BG, "foreground": INK},
    ).register()
    _tema_registrado = True


def aplicar_tema(root: tk.Misc) -> dict[str, tuple]:
    fuentes_ = fuentes()
    ctk.set_appearance_mode("light")
    style = tb.Style(theme="flatly")
    _registrar_tema()
    style.theme_use("espiga-light")

    root.configure(background=BG)
    style.configure(".", background=BG, foreground=INK, font=fuentes_["base"])
    style.configure("TFrame", background=BG)
    style.configure("Card.TFrame", background=SURFACE)
    style.configure("Alt.TFrame", background=SURFACE_ALT)
    style.configure("Header.TFrame", background=SURFACE)
    style.configure("Footer.TFrame", background=INK)

    style.configure("TLabel", background=BG, foreground=INK)
    style.configure("Card.TLabel", background=SURFACE, foreground=INK)
    style.configure("Muted.TLabel", background=BG, foreground=MUTED, font=fuentes_["small"])
    style.configure("CardMuted.TLabel", background=SURFACE, foreground=MUTED, font=fuentes_["small"])
    style.configure("H1.TLabel", background=BG, foreground=INK, font=fuentes_["h1"])
    style.configure("H2.TLabel", background=BG, foreground=INK, font=fuentes_["h2"])
    style.configure("H3.TLabel", background=BG, foreground=INK, font=fuentes_["h3"])
    style.configure("CardH3.TLabel", background=SURFACE, foreground=INK, font=fuentes_["h3"])
    style.configure("Price.TLabel", background=SURFACE, foreground=ACCENT_DARK, font=fuentes_["price"])
    style.configure(
        "Kpi.TLabel",
        background=SURFACE,
        foreground=INK,
        font=(fuentes_["base"][0], 24, "bold"),
    )
    style.configure("Accent.TLabel", background=BG, foreground=ACCENT_DARK, font=fuentes_["bold"])
    style.configure("Footer.TLabel", background=INK, foreground="#E9DFD2", font=fuentes_["small"])
    style.configure("FooterStrong.TLabel", background=INK, foreground=SURFACE, font=fuentes_["bold"])
    style.configure("Error.TLabel", background=BG, foreground=WARN, font=fuentes_["small"])
    style.configure("Success.TLabel", background=BG, foreground=OK, font=fuentes_["small"])

    style.configure(
        "TButton",
        background=SURFACE_ALT,
        foreground=INK,
        borderwidth=0,
        focusthickness=1,
        padding=(14, 9),
        font=fuentes_["bold"],
    )
    style.map("TButton", background=[("active", BORDER), ("disabled", SURFACE_ALT)])
    style.configure(
        "Accent.TButton",
        background=ACCENT,
        foreground=SURFACE,
        padding=(18, 11),
        font=fuentes_["bold"],
    )
    style.map(
        "Accent.TButton",
        background=[("active", ACCENT_DARK), ("disabled", "#D8C6B1")],
        foreground=[("disabled", "#FFFFFF")],
    )
    style.configure(
        "Ghost.TButton",
        background=SURFACE,
        foreground=INK,
        bordercolor=BORDER,
        borderwidth=1,
        padding=(14, 9),
    )
    style.map("Ghost.TButton", background=[("active", SURFACE_ALT)])
    style.configure(
        "Danger.TButton",
        background="#FBEAEA",
        foreground=WARN,
        padding=(14, 9),
    )
    style.map("Danger.TButton", background=[("active", "#F5D6D6")])
    style.configure(
        "WhatsApp.TButton",
        background=WHATSAPP,
        foreground=SURFACE,
        padding=(18, 11),
        font=fuentes_["bold"],
    )
    style.map("WhatsApp.TButton", background=[("active", WHATSAPP_DARK)])
    style.configure(
        "Link.TButton",
        background=BG,
        foreground=ACCENT_DARK,
        borderwidth=0,
        padding=(4, 2),
        font=fuentes_["bold"],
    )
    style.map("Link.TButton", background=[("active", BG)], foreground=[("active", ACCENT)])
    style.configure(
        "Nav.TButton",
        background=SURFACE,
        foreground=MUTED,
        borderwidth=0,
        padding=(12, 8),
        font=fuentes_["bold"],
    )
    style.map(
        "Nav.TButton",
        background=[("active", SURFACE_ALT)],
        foreground=[("active", ACCENT_DARK)],
    )

    style.configure(
        "TEntry",
        fieldbackground=SURFACE,
        foreground=INK,
        bordercolor=BORDER,
        lightcolor=BORDER,
        darkcolor=BORDER,
        insertcolor=INK,
        padding=8,
    )
    style.map(
        "TEntry",
        bordercolor=[("focus", ACCENT)],
        fieldbackground=[("disabled", SURFACE_ALT)],
        foreground=[("disabled", MUTED)],
    )
    style.configure(
        "TCombobox",
        fieldbackground=SURFACE,
        background=SURFACE,
        foreground=INK,
        bordercolor=BORDER,
        arrowcolor=INK,
        padding=6,
    )
    style.map(
        "TCombobox",
        bordercolor=[("focus", ACCENT)],
        fieldbackground=[("disabled", SURFACE_ALT)],
        foreground=[("disabled", MUTED)],
    )
    style.configure("TSpinbox", fieldbackground=SURFACE, bordercolor=BORDER, padding=6)

    style.configure(
        "TCheckbutton", background=BG, foreground=INK, focuscolor=BG, font=fuentes_["base"]
    )
    style.map("TCheckbutton", background=[("active", BG)])
    style.configure("TRadiobutton", background=BG, foreground=INK, focuscolor=BG)
    style.map("TRadiobutton", background=[("active", BG)])

    style.configure(
        "Treeview",
        background=SURFACE,
        fieldbackground=SURFACE,
        foreground=INK,
        rowheight=32,
        borderwidth=0,
        font=fuentes_["base"],
    )
    style.map(
        "Treeview",
        background=[("selected", ACCENT_SOFT)],
        foreground=[("selected", INK)],
    )
    style.configure(
        "Treeview.Heading",
        background=SURFACE_ALT,
        foreground=INK,
        font=fuentes_["bold"],
        relief="flat",
        padding=(8, 8),
    )
    style.map("Treeview.Heading", background=[("active", BORDER)])

    style.configure("TNotebook", background=BG, borderwidth=0)
    style.configure("TNotebook.Tab", background=SURFACE_ALT, padding=(16, 8), font=fuentes_["bold"])
    style.map("TNotebook.Tab", background=[("selected", SURFACE)], foreground=[("selected", ACCENT_DARK)])

    style.configure(
        "TScrollbar",
        background=SURFACE_ALT,
        troughcolor=BG,
        bordercolor=BG,
        arrowcolor=MUTED,
    )
    style.configure("Vertical.TScrollbar", background=SURFACE_ALT)
    return fuentes_
