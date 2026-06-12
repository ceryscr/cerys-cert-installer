"""Tema QSS moderno - dark e light - inspirado em apps profissionais 2025."""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass


@dataclass(slots=True, frozen=True)
class Palette:
    name: str

    # Base
    bg: str
    bg_alt: str            # superficies elevadas (cards)
    bg_hover: str          # hover de cards/botoes secundarios
    sidebar: str
    sidebar_alt: str

    # Borders
    border: str            # divisores sutis
    border_strong: str     # outlines de inputs em foco

    # Text
    text: str
    text_secondary: str
    text_muted: str
    text_inverted: str

    # Accent (marca Cerys)
    accent: str
    accent_hover: str
    accent_pressed: str
    accent_subtle: str     # background tint quando precisa
    on_accent: str         # texto sobre accent

    # Semantic
    success: str
    warning: str
    danger: str
    info: str

    # Inputs
    input_bg: str
    input_border: str
    input_border_focus: str

    # Status badges
    badge_bg: str
    badge_fg: str

    # Shadows (rgba strings)
    shadow_sm: str
    shadow_md: str
    shadow_lg: str


DARK = Palette(
    name="dark",
    bg="#0B1220",
    bg_alt="#111C30",
    bg_hover="#172841",
    sidebar="#0E1929",
    sidebar_alt="#142235",
    border="#1F2E47",
    border_strong="#2D436B",
    text="#F8FAFC",
    text_secondary="#CBD5E1",
    text_muted="#8AA0B8",
    text_inverted="#0B1220",
    accent="#14B8A6",
    accent_hover="#2DD4BF",
    accent_pressed="#0F9488",
    accent_subtle="#0F2E2A",
    on_accent="#04111B",
    success="#34D399",
    warning="#FBBF24",
    danger="#F87171",
    info="#60A5FA",
    input_bg="#16263F",
    input_border="#243959",
    input_border_focus="#14B8A6",
    badge_bg="#14B8A6",
    badge_fg="#04111B",
    shadow_sm="rgba(0, 0, 0, 0.20)",
    shadow_md="rgba(0, 0, 0, 0.32)",
    shadow_lg="rgba(0, 0, 0, 0.45)",
)


LIGHT = Palette(
    name="light",
    bg="#F6F8FB",
    bg_alt="#FFFFFF",
    bg_hover="#F1F5F9",
    sidebar="#FFFFFF",
    sidebar_alt="#F8FAFC",
    border="#E2E8F0",
    border_strong="#CBD5E1",
    text="#0F172A",
    text_secondary="#334155",
    text_muted="#64748B",
    text_inverted="#FFFFFF",
    accent="#0F766E",
    accent_hover="#0D9488",
    accent_pressed="#115E59",
    accent_subtle="#CCFBF1",
    on_accent="#FFFFFF",
    success="#0F766E",
    warning="#B45309",
    danger="#B91C1C",
    info="#1D4ED8",
    input_bg="#FFFFFF",
    input_border="#CBD5E1",
    input_border_focus="#0F766E",
    badge_bg="#0F766E",
    badge_fg="#FFFFFF",
    shadow_sm="rgba(15, 23, 42, 0.06)",
    shadow_md="rgba(15, 23, 42, 0.10)",
    shadow_lg="rgba(15, 23, 42, 0.16)",
)


def palette_for(name: str, accent_override: str | None = None) -> Palette:
    base = LIGHT if (name or "").lower() == "light" else DARK
    if accent_override:
        return dataclasses.replace(base, accent=accent_override, badge_bg=accent_override)
    return base


# Tipografia: tenta Inter, depois fallback do sistema.
FONT_STACK = (
    '"Inter", "Segoe UI Variable", "Segoe UI", "SF Pro Text", '
    '"Cantarell", "Ubuntu", "Noto Sans", system-ui, sans-serif'
)
MONO_STACK = (
    '"JetBrains Mono", "Fira Code", "SF Mono", "Cascadia Code", '
    '"Consolas", "Menlo", "DejaVu Sans Mono", monospace'
)


def build_qss(p: Palette) -> str:
    # Cor do checkmark dentro do checkbox (precisa ser sem '#' pra ficar dentro do data URI)
    check_stroke = p.on_accent.lstrip("#")
    check_stroke = f"%23{check_stroke}"  # URL-encoded '#'
    return f"""
* {{
    font-family: {FONT_STACK};
    color: {p.text};
    outline: 0;
}}

QWidget {{
    background-color: {p.bg};
    color: {p.text};
}}

QMainWindow {{ background-color: {p.bg}; }}

/* === Scrollbars === */
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 4px 2px 4px 2px;
    border: 0;
}}
QScrollBar::handle:vertical {{
    background: {p.border};
    border-radius: 5px;
    min-height: 32px;
}}
QScrollBar::handle:vertical:hover {{ background: {p.border_strong}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0; background: transparent; border: 0;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}

QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px 4px;
}}
QScrollBar::handle:horizontal {{
    background: {p.border};
    border-radius: 5px;
    min-width: 32px;
}}
QScrollBar::handle:horizontal:hover {{ background: {p.border_strong}; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0; background: transparent;
}}

/* === Sidebar === */
QWidget#sidebar {{
    background-color: {p.sidebar};
    border-right: 1px solid {p.border};
}}
QWidget#sidebar QLabel {{ background: transparent; }}
QWidget#brandChip {{
    background-color: {p.accent};
    border-radius: 6px;
}}
QLabel#brandChipText {{
    color: {p.on_accent};
    font-weight: 700;
    font-size: 11px;
    padding: 4px 10px;
}}
QLabel#brandName {{
    color: {p.text};
    font-weight: 700;
    font-size: 22px;
}}
QLabel#brandTagline {{
    color: {p.text_muted};
    font-size: 12px;
}}
QLabel.sidebarLink {{
    color: {p.accent};
    font-weight: 600;
    font-size: 12px;
}}
QLabel.sidebarLink:hover {{
    color: {p.accent_hover};
}}
QLabel#sidebarSection {{
    color: {p.text_muted};
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 1px;
    text-transform: uppercase;
}}

/* === Header === */
QWidget#header {{ background-color: {p.bg}; }}
QLabel#breadcrumb {{
    color: {p.text};
    font-size: 22px;
    font-weight: 700;
}}
QLabel#subtitle {{
    color: {p.text_muted};
    font-size: 13px;
}}

/* === Cards === */
QFrame.card {{
    background-color: {p.bg_alt};
    border: 1px solid {p.border};
    border-radius: 12px;
}}
QFrame.card:hover {{
    border-color: {p.border_strong};
}}
QFrame.cardAccent {{
    background-color: {p.bg_alt};
    border: 1px solid {p.accent};
    border-radius: 12px;
}}
QLabel.cardTitle {{
    color: {p.text};
    font-size: 16px;
    font-weight: 700;
    background: transparent;
}}
QLabel.cardSubtitle {{
    color: {p.text_muted};
    font-size: 12px;
    background: transparent;
}}
QLabel.cardBody {{
    color: {p.text_secondary};
    font-size: 13px;
    background: transparent;
}}

/* === Inputs === */
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox, QAbstractSpinBox {{
    background-color: {p.input_bg};
    border: 1px solid {p.input_border};
    border-radius: 8px;
    padding: 9px 12px;
    color: {p.text};
    font-size: 13px;
    selection-background-color: {p.accent};
    selection-color: {p.on_accent};
}}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QComboBox:focus, QSpinBox:focus {{
    border: 1px solid {p.input_border_focus};
}}
QLineEdit[dragHover="true"] {{
    border: 2px dashed {p.accent};
    background-color: {p.accent_subtle};
}}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {{
    color: {p.text_muted};
    background-color: {p.bg};
}}
QPlainTextEdit, QTextEdit {{
    font-family: {MONO_STACK};
    font-size: 12px;
}}
QComboBox::drop-down {{
    border: 0;
    width: 26px;
    subcontrol-origin: padding;
    subcontrol-position: top right;
}}
QComboBox::down-arrow {{
    image: none;
    width: 0; height: 0;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid {p.text_muted};
    margin-right: 10px;
}}
QComboBox QAbstractItemView {{
    background: {p.bg_alt};
    border: 1px solid {p.border};
    border-radius: 8px;
    padding: 6px;
    selection-background-color: {p.accent};
    selection-color: {p.on_accent};
    outline: 0;
}}

/* === Buttons === */
QPushButton {{
    background-color: {p.bg_alt};
    color: {p.text};
    border: 1px solid {p.border};
    border-radius: 8px;
    padding: 9px 18px;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton:hover {{ background-color: {p.bg_hover}; border-color: {p.border_strong}; }}
QPushButton:pressed {{ background-color: {p.bg}; }}
QPushButton:disabled {{ color: {p.text_muted}; background-color: {p.bg}; }}

QPushButton.primary {{
    background-color: {p.accent};
    color: {p.on_accent};
    border: 1px solid {p.accent};
}}
QPushButton.primary:hover {{ background-color: {p.accent_hover}; border-color: {p.accent_hover}; }}
QPushButton.primary:pressed {{ background-color: {p.accent_pressed}; }}
QPushButton.primary:disabled {{ background-color: {p.bg_hover}; color: {p.text_muted}; border-color: {p.border}; }}

QPushButton.ghost {{
    background-color: transparent;
    border: 1px solid transparent;
    color: {p.text_secondary};
}}
QPushButton.ghost:hover {{ background-color: {p.bg_hover}; color: {p.text}; }}

QPushButton.danger {{
    background-color: transparent;
    color: {p.danger};
    border: 1px solid {p.danger};
}}
QPushButton.danger:hover {{ background-color: rgba(248, 113, 113, 0.10); }}

/* === Nav (sidebar items, breadcrumbs) === */
QPushButton.navItem {{
    text-align: left;
    background-color: transparent;
    border: 0;
    border-radius: 8px;
    padding: 10px 14px;
    color: {p.text_secondary};
    font-weight: 600;
}}
QPushButton.navItem:hover {{ background-color: {p.bg_hover}; color: {p.text}; }}
QPushButton.navItem:checked {{
    background-color: {p.accent_subtle};
    color: {p.accent};
}}

/* === Checkboxes / Radio === */
QCheckBox, QRadioButton {{
    color: {p.text_secondary};
    background: transparent;
    spacing: 10px;
    font-size: 13px;
}}
QCheckBox::indicator, QRadioButton::indicator {{
    width: 18px;
    height: 18px;
}}
QCheckBox::indicator:unchecked {{
    border: 1px solid {p.input_border};
    border-radius: 4px;
    background: {p.input_bg};
    image: none;
}}
QCheckBox::indicator:unchecked:hover {{ border-color: {p.accent}; }}
QCheckBox::indicator:checked {{
    border: 1px solid {p.accent};
    border-radius: 4px;
    background: {p.accent};
    image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='18' height='18' viewBox='0 0 18 18'><path d='M4 9.5 L7.5 13 L14 5.5' stroke='{check_stroke}' stroke-width='2.4' fill='none' stroke-linecap='round' stroke-linejoin='round'/></svg>");
}}
QCheckBox::indicator:indeterminate {{
    border: 1px solid {p.accent};
    border-radius: 4px;
    background: {p.accent};
}}
QRadioButton::indicator:unchecked {{
    border: 1px solid {p.input_border};
    border-radius: 9px;
    background: {p.input_bg};
}}
QRadioButton::indicator:unchecked:hover {{ border-color: {p.accent}; }}
QRadioButton::indicator:checked {{
    border: 5px solid {p.accent};
    border-radius: 9px;
    background: {p.input_bg};
}}

/* === Tabs === */
QTabWidget::pane {{ border: 0; background: transparent; top: 0; }}
QTabBar::tab {{
    background: transparent;
    color: {p.text_muted};
    border: 0;
    border-bottom: 2px solid transparent;
    padding: 10px 18px;
    font-weight: 600;
    font-size: 13px;
}}
QTabBar::tab:selected {{ color: {p.text}; border-bottom: 2px solid {p.accent}; }}
QTabBar::tab:hover:!selected {{ color: {p.text_secondary}; }}

/* === Tables === */
QTableView, QTreeView, QListView {{
    background-color: {p.bg_alt};
    alternate-background-color: {p.bg_hover};
    border: 1px solid {p.border};
    border-radius: 10px;
    gridline-color: {p.border};
    color: {p.text};
    selection-background-color: {p.accent};
    selection-color: {p.on_accent};
}}
QHeaderView::section {{
    background-color: {p.sidebar_alt};
    color: {p.text_secondary};
    padding: 10px 12px;
    border: 0;
    border-bottom: 1px solid {p.border};
    font-weight: 600;
    font-size: 12px;
}}
QTableView::item, QTreeView::item, QListView::item {{
    padding: 6px 8px;
    border-bottom: 1px solid {p.border};
}}
QTableView::item:hover, QTreeView::item:hover, QListView::item:hover {{
    background-color: {p.bg_hover};
}}

/* === Status badges === */
QLabel.statusOk {{
    background: {p.accent_subtle};
    color: {p.accent};
    padding: 3px 10px;
    border-radius: 11px;
    font-weight: 600;
    font-size: 11px;
}}
QLabel.statusWarn {{
    background: rgba(251, 191, 36, 0.18);
    color: {p.warning};
    padding: 3px 10px;
    border-radius: 11px;
    font-weight: 600;
    font-size: 11px;
}}
QLabel.statusDanger {{
    background: rgba(248, 113, 113, 0.18);
    color: {p.danger};
    padding: 3px 10px;
    border-radius: 11px;
    font-weight: 600;
    font-size: 11px;
}}

/* === Group boxes === */
QGroupBox {{
    background-color: transparent;
    border: 1px solid {p.border};
    border-radius: 10px;
    margin-top: 18px;
    padding: 22px 14px 14px 14px;
    color: {p.text};
    font-weight: 600;
    font-size: 12px;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 14px;
    padding: 0 8px;
    background-color: {p.bg_alt};
    color: {p.text_secondary};
    text-transform: uppercase;
    letter-spacing: 1px;
}}

/* === Dialog / MessageBox === */
QMessageBox {{ background: {p.bg_alt}; }}
QToolTip {{
    background-color: {p.bg_alt};
    border: 1px solid {p.border};
    color: {p.text};
    padding: 6px 10px;
    border-radius: 6px;
}}

/* === Splitter === */
QSplitter::handle {{ background-color: {p.border}; }}
QSplitter::handle:hover {{ background-color: {p.accent}; }}

/* === Progress === */
QProgressBar {{
    background-color: {p.bg_alt};
    border: 1px solid {p.border};
    border-radius: 6px;
    text-align: center;
    color: {p.text_muted};
    font-size: 11px;
    height: 12px;
}}
QProgressBar::chunk {{
    background-color: {p.accent};
    border-radius: 5px;
}}

/* === Labels semantic === */
QLabel.muted {{ color: {p.text_muted}; background: transparent; }}
QLabel.success {{ color: {p.success}; background: transparent; }}
QLabel.warning {{ color: {p.warning}; background: transparent; }}
QLabel.danger {{ color: {p.danger}; background: transparent; }}
QLabel.h1 {{ font-size: 24px; font-weight: 700; color: {p.text}; background: transparent; }}
QLabel.h2 {{ font-size: 18px; font-weight: 700; color: {p.text}; background: transparent; }}
QLabel.h3 {{ font-size: 14px; font-weight: 700; color: {p.text}; background: transparent; }}
QLabel.body {{ color: {p.text_secondary}; font-size: 13px; background: transparent; }}

/* === Frame separator === */
QFrame.separator {{ background-color: {p.border}; max-height: 1px; min-height: 1px; border: 0; }}
QFrame.vSeparator {{ background-color: {p.border}; max-width: 1px; min-width: 1px; border: 0; }}
"""
