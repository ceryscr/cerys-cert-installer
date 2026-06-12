from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from tkinter import ttk


@dataclass(slots=True, frozen=True)
class Palette:
    name: str
    background: str
    panel: str
    panel_alt: str
    sidebar: str
    sidebar_border: str
    text_primary: str
    text_secondary: str
    text_muted: str
    accent: str
    accent_hover: str
    accent_text: str
    button_secondary: str
    button_secondary_hover: str
    button_secondary_text: str
    input_bg: str
    input_fg: str
    log_bg: str
    log_fg: str
    notebook_tab_bg: str
    notebook_tab_fg: str
    notebook_tab_active_bg: str
    notebook_tab_active_fg: str
    treeview_bg: str
    treeview_fg: str
    treeview_heading_bg: str
    treeview_heading_fg: str
    treeview_selected_bg: str
    treeview_selected_fg: str
    expired_bg: str
    expired_fg: str
    success: str
    warning: str
    error: str
    border: str
    placeholder_bg: str
    placeholder_fg: str
    placeholder_accent_fg: str
    chip_bg: str
    chip_fg: str


DARK = Palette(
    name="dark",
    background="#0A1322",
    panel="#101D33",
    panel_alt="#16263F",
    sidebar="#0D1A2E",
    sidebar_border="#1A2E48",
    text_primary="#F8FAFC",
    text_secondary="#CBD5E1",
    text_muted="#8AA0B8",
    accent="#14B8A6",
    accent_hover="#2DD4BF",
    accent_text="#04111B",
    button_secondary="#1B2F4A",
    button_secondary_hover="#243F61",
    button_secondary_text="#E2E8F0",
    input_bg="#F8FAFC",
    input_fg="#111827",
    log_bg="#070F1C",
    log_fg="#D8E4F0",
    notebook_tab_bg="#16263F",
    notebook_tab_fg="#CBD5E1",
    notebook_tab_active_bg="#14B8A6",
    notebook_tab_active_fg="#04111B",
    treeview_bg="#F8FAFC",
    treeview_fg="#111827",
    treeview_heading_bg="#16263F",
    treeview_heading_fg="#F8FAFC",
    treeview_selected_bg="#99F6E4",
    treeview_selected_fg="#04111B",
    expired_bg="#FDE2E2",
    expired_fg="#7F1D1D",
    success="#5EEAD4",
    warning="#FBBF24",
    error="#FCA5A5",
    border="#1F2E47",
    placeholder_bg="#0B3B36",
    placeholder_fg="#F8FAFC",
    placeholder_accent_fg="#5EEAD4",
    chip_bg="#14B8A6",
    chip_fg="#04111B",
)


LIGHT = Palette(
    name="light",
    background="#F1F5F9",
    panel="#FFFFFF",
    panel_alt="#F8FAFC",
    sidebar="#FFFFFF",
    sidebar_border="#E2E8F0",
    text_primary="#0F172A",
    text_secondary="#334155",
    text_muted="#64748B",
    accent="#0F766E",
    accent_hover="#0D9488",
    accent_text="#FFFFFF",
    button_secondary="#E2E8F0",
    button_secondary_hover="#CBD5E1",
    button_secondary_text="#0F172A",
    input_bg="#FFFFFF",
    input_fg="#0F172A",
    log_bg="#0F172A",
    log_fg="#F1F5F9",
    notebook_tab_bg="#E2E8F0",
    notebook_tab_fg="#475569",
    notebook_tab_active_bg="#0F766E",
    notebook_tab_active_fg="#FFFFFF",
    treeview_bg="#FFFFFF",
    treeview_fg="#0F172A",
    treeview_heading_bg="#0F172A",
    treeview_heading_fg="#F8FAFC",
    treeview_selected_bg="#99F6E4",
    treeview_selected_fg="#04111B",
    expired_bg="#FEE2E2",
    expired_fg="#7F1D1D",
    success="#0F766E",
    warning="#B45309",
    error="#B91C1C",
    border="#CBD5E1",
    placeholder_bg="#0F766E",
    placeholder_fg="#FFFFFF",
    placeholder_accent_fg="#A7F3D0",
    chip_bg="#0F766E",
    chip_fg="#FFFFFF",
)


def palette_for(name: str, accent_override: str | None = None) -> Palette:
    base = LIGHT if (name or "").lower() == "light" else DARK
    if accent_override:
        return dataclasses.replace(base, accent=accent_override, chip_bg=accent_override, placeholder_bg=accent_override)
    return base


def apply_styles(style: ttk.Style, palette: Palette) -> None:
    style.theme_use("clam")

    style.configure("App.TFrame", background=palette.background)
    style.configure("Panel.TFrame", background=palette.panel, relief="flat")
    style.configure("PanelAlt.TFrame", background=palette.panel_alt, relief="flat")
    style.configure("Sidebar.TFrame", background=palette.sidebar, relief="flat")
    style.configure("Accent.TFrame", background=palette.accent, relief="flat")
    style.configure("Chip.TFrame", background=palette.chip_bg, relief="flat")

    style.configure(
        "App.TNotebook",
        background=palette.background,
        borderwidth=0,
        tabmargins=(0, 0, 0, 0),
    )
    style.configure(
        "App.TNotebook.Tab",
        background=palette.notebook_tab_bg,
        foreground=palette.notebook_tab_fg,
        padding=(20, 11),
        borderwidth=0,
        font=("DejaVu Sans", 10, "bold"),
    )
    style.map(
        "App.TNotebook.Tab",
        background=[
            ("selected", palette.notebook_tab_active_bg),
            ("active", palette.button_secondary_hover),
        ],
        foreground=[
            ("selected", palette.notebook_tab_active_fg),
            ("active", palette.text_primary),
        ],
    )

    style.configure("CardTitle.TLabel", background=palette.panel, foreground=palette.text_primary, font=("DejaVu Sans", 14, "bold"))
    style.configure("CardSubtitle.TLabel", background=palette.panel, foreground=palette.text_muted, font=("DejaVu Sans", 9))
    style.configure("Body.TLabel", background=palette.panel, foreground=palette.text_secondary, font=("DejaVu Sans", 10))
    style.configure("Muted.TLabel", background=palette.panel, foreground=palette.text_muted, font=("DejaVu Sans", 9))
    style.configure("Value.TLabel", background=palette.panel_alt, foreground=palette.text_primary, font=("DejaVu Sans", 10, "bold"))
    style.configure("AltTitle.TLabel", background=palette.panel_alt, foreground=palette.text_primary, font=("DejaVu Sans", 14, "bold"))
    style.configure("AltBody.TLabel", background=palette.panel_alt, foreground=palette.text_secondary, font=("DejaVu Sans", 10))
    style.configure("AltMuted.TLabel", background=palette.panel_alt, foreground=palette.text_muted, font=("DejaVu Sans", 9))
    style.configure("AltValue.TLabel", background=palette.panel_alt, foreground=palette.text_primary, font=("DejaVu Sans", 10, "bold"))

    style.configure("Hero.TLabel", background=palette.background, foreground=palette.text_primary, font=("DejaVu Sans", 24, "bold"))
    style.configure("HeroBody.TLabel", background=palette.background, foreground=palette.text_secondary, font=("DejaVu Sans", 10))

    style.configure("SidebarTitle.TLabel", background=palette.sidebar, foreground=palette.text_primary, font=("DejaVu Sans", 13, "bold"))
    style.configure("SidebarBody.TLabel", background=palette.sidebar, foreground=palette.text_secondary, font=("DejaVu Sans", 9))
    style.configure("SidebarMuted.TLabel", background=palette.sidebar, foreground=palette.text_muted, font=("DejaVu Sans", 9))
    style.configure("SidebarLink.TLabel", background=palette.sidebar, foreground=palette.accent, font=("DejaVu Sans", 10, "bold"))
    style.configure("Brand.TLabel", background=palette.sidebar, foreground=palette.text_primary, font=("DejaVu Sans", 22, "bold"))
    style.configure("BrandTag.TLabel", background=palette.sidebar, foreground=palette.text_muted, font=("DejaVu Sans", 9))
    style.configure("ChipBrand.TLabel", background=palette.chip_bg, foreground=palette.chip_fg, font=("DejaVu Sans", 9, "bold"))

    style.configure("TCheckbutton", background=palette.panel, foreground=palette.text_primary, font=("DejaVu Sans", 10))
    style.map("TCheckbutton", background=[("active", palette.panel)])

    style.configure(
        "Primary.TButton",
        background=palette.accent,
        foreground=palette.accent_text,
        borderwidth=0,
        focuscolor=palette.accent,
        font=("DejaVu Sans", 10, "bold"),
        padding=(18, 11),
    )
    style.map(
        "Primary.TButton",
        background=[("active", palette.accent_hover), ("disabled", palette.button_secondary)],
        foreground=[("disabled", palette.text_muted)],
    )

    style.configure(
        "Secondary.TButton",
        background=palette.button_secondary,
        foreground=palette.button_secondary_text,
        borderwidth=0,
        focuscolor=palette.button_secondary,
        font=("DejaVu Sans", 10, "bold"),
        padding=(14, 9),
    )
    style.map(
        "Secondary.TButton",
        background=[("active", palette.button_secondary_hover), ("disabled", palette.button_secondary)],
        foreground=[("disabled", palette.text_muted)],
    )

    style.configure(
        "Ghost.TButton",
        background=palette.sidebar,
        foreground=palette.text_secondary,
        borderwidth=0,
        focuscolor=palette.sidebar,
        font=("DejaVu Sans", 9, "bold"),
        padding=(10, 6),
    )
    style.map(
        "Ghost.TButton",
        background=[("active", palette.button_secondary), ("disabled", palette.sidebar)],
        foreground=[("active", palette.text_primary), ("disabled", palette.text_muted)],
    )

    style.configure(
        "CTA.TButton",
        background=palette.accent,
        foreground=palette.accent_text,
        borderwidth=0,
        focuscolor=palette.accent,
        font=("DejaVu Sans", 11, "bold"),
        padding=(14, 12),
    )
    style.map(
        "CTA.TButton",
        background=[("active", palette.accent_hover)],
    )

    style.configure("TLabelframe", background=palette.panel, borderwidth=0)
    style.configure("TLabelframe.Label", background=palette.panel, foreground=palette.text_primary, font=("DejaVu Sans", 11, "bold"))
    style.configure("TEntry", fieldbackground=palette.input_bg, foreground=palette.input_fg, padding=7, borderwidth=0)
    style.map("TEntry", fieldbackground=[("readonly", palette.input_bg)])

    style.configure(
        "Manage.Treeview",
        background=palette.treeview_bg,
        foreground=palette.treeview_fg,
        fieldbackground=palette.treeview_bg,
        rowheight=28,
        borderwidth=0,
        relief="flat",
        font=("DejaVu Sans", 10),
    )
    style.configure(
        "Manage.Treeview.Heading",
        background=palette.treeview_heading_bg,
        foreground=palette.treeview_heading_fg,
        relief="flat",
        font=("DejaVu Sans", 10, "bold"),
    )
    style.map(
        "Manage.Treeview",
        background=[("selected", palette.treeview_selected_bg)],
        foreground=[("selected", palette.treeview_selected_fg)],
    )

    style.configure(
        "Vertical.TScrollbar",
        background=palette.panel_alt,
        troughcolor=palette.background,
        bordercolor=palette.background,
        arrowcolor=palette.text_secondary,
        relief="flat",
        borderwidth=0,
    )
    style.map(
        "Vertical.TScrollbar",
        background=[("active", palette.button_secondary)],
    )
