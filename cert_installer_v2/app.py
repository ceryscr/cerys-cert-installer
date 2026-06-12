from __future__ import annotations

import sys
from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt, QMetaObject, Q_ARG, Slot
from PySide6.QtGui import QFont, QFontDatabase, QGuiApplication
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QMainWindow,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from cert_installer.config import load_config, load_preferences, save_preferences
from cert_installer_v2.platform import get_backend
from cert_installer_v2.theme import LIGHT, DARK, Palette, build_qss, palette_for
from cert_installer_v2.views.backup import BackupView
from cert_installer_v2.views.base import BaseView
from cert_installer_v2.views.convert import ConvertView
from cert_installer_v2.views.dashboard import DashboardView
from cert_installer_v2.views.generate import GenerateView
from cert_installer_v2.views.install import InstallView
from cert_installer_v2.views.manage import ManageView
from cert_installer_v2.views.pkcs11 import Pkcs11View
from cert_installer_v2.widgets.header import Header
from cert_installer_v2.widgets.sidebar import BannerPanel, Sidebar


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.project_root = Path(__file__).resolve().parents[1]
        self.config = load_config(self.project_root)
        self.preferences = load_preferences(self.project_root)
        self.backend = get_backend()

        preferred = self.preferences.get("theme_v2") or self.config.theme.default
        if preferred not in ("dark", "light"):
            preferred = "dark"
        self.current_theme = preferred
        self.palette_obj: Palette = palette_for(preferred, self.config.theme.primary_color)

        self.views: dict[str, BaseView] = {}

        self.setWindowTitle(self.config.brand.app_title)
        self.resize(1380, 880)
        self.setMinimumSize(1140, 740)

        self._build_ui()
        self._apply_theme()
        self.show_view("dashboard")

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        h = QHBoxLayout(central)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)

        # === Sidebar ===
        banner_path = self.config.resolve_asset(self.config.banner.image_path)
        self.banner_panel = BannerPanel(
            image_path=banner_path,
            brand_name=self.config.brand.name,
            placeholder_title=self.config.banner.placeholder_title,
            placeholder_subtitle=self.config.banner.placeholder_subtitle,
            placeholder_footer=self.config.banner.placeholder_footer,
            accent_color=self.palette_obj.accent,
            on_color=self.palette_obj.on_accent,
            text_secondary=self.palette_obj.text_secondary,
        )
        self.sidebar = Sidebar(
            brand_name=self.config.brand.name,
            brand_tagline=self.config.brand.tagline,
            site_label=self.config.brand.site_label,
            cta_text=self.config.banner.cta_text,
            powered_by=self.config.brand.powered_by or f"Powered by {self.config.brand.name}",
            banner=self.banner_panel,
        )
        self.sidebar.nav_changed.connect(self.show_view)
        self.sidebar.brand_clicked.connect(lambda: self.open_url(self.config.brand.site_url))
        self.sidebar.banner_clicked.connect(self._on_banner_click)
        self.sidebar.cta_clicked.connect(self._on_banner_click)
        h.addWidget(self.sidebar)

        # === Main column (header + scrollable content) ===
        main_col = QWidget()
        mv = QVBoxLayout(main_col)
        mv.setContentsMargins(0, 0, 0, 0)
        mv.setSpacing(0)

        self.header = Header()
        self.header.back_clicked.connect(lambda: self.show_view("dashboard"))
        self.header.theme_toggled.connect(self._toggle_theme)
        mv.addWidget(self.header)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.stack = QStackedWidget()
        self.scroll.setWidget(self.stack)
        mv.addWidget(self.scroll, 1)

        h.addWidget(main_col, 1)

        self._register_views()

    def _register_views(self) -> None:
        for cls in (DashboardView, InstallView, ManageView, ConvertView, GenerateView, Pkcs11View, BackupView):
            view = cls(self)
            self.views[view.nav_key] = view
            self.stack.addWidget(view)

    def show_view(self, key: str) -> None:
        if key not in self.views:
            return
        view = self.views[key]
        self.stack.setCurrentWidget(view)
        self.sidebar.select(key)
        if key == "dashboard":
            self.header.set_breadcrumb(
                self.config.brand.hero_title,
                self.config.brand.hero_subtitle,
                show_back=False,
            )
        else:
            self.header.set_breadcrumb(view.title, view.subtitle, show_back=True)
        view.on_show()
        self.scroll.verticalScrollBar().setValue(0)

    def _on_banner_click(self) -> None:
        url = self.config.banner.cta_url or self.config.brand.site_url
        self.open_url(url)

    def open_url(self, url: str) -> bool:
        return self.backend.open_url(url)

    def _toggle_theme(self) -> None:
        self.current_theme = "light" if self.current_theme == "dark" else "dark"
        self.palette_obj = palette_for(self.current_theme, self.config.theme.primary_color)
        self.preferences["theme_v2"] = self.current_theme
        save_preferences(self.project_root, self.preferences)
        self._apply_theme()

    def _apply_theme(self) -> None:
        qss = build_qss(self.palette_obj)
        self.setStyleSheet(qss)
        self.header.set_theme_label("Modo claro" if self.current_theme == "dark" else "Modo escuro")
        self.header.spinner.set_color(self.palette_obj.accent)
        if hasattr(self, "banner_panel"):
            banner_path = self.config.resolve_asset(self.config.banner.image_path)
            self.banner_panel.update_palette(
                image_path=banner_path,
                accent_color=self.palette_obj.accent,
                on_color=self.palette_obj.on_accent,
                text_secondary=self.palette_obj.text_secondary,
            )

    # === Thread-safe helpers para workers ===
    @Slot(object, str, str)
    def _do_log(self, target_widget, message: str, level: str) -> None:
        colors = {
            "info": self.palette_obj.text_secondary,
            "success": self.palette_obj.success,
            "warning": self.palette_obj.warning,
            "error": self.palette_obj.danger,
        }
        color = colors.get(level, self.palette_obj.text)
        escaped = message.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br>")
        target_widget.appendHtml(f'<span style="color:{color}">{escaped}</span>')

    def thread_safe_log(self, target_widget, message: str, level: str = "info") -> None:
        # Run on main thread via QMetaObject
        QMetaObject.invokeMethod(
            self,
            "_do_log",
            Qt.QueuedConnection,
            Q_ARG(object, target_widget),
            Q_ARG(str, message),
            Q_ARG(str, level),
        )

    @Slot(object)
    def _do_call(self, fn) -> None:
        try:
            fn()
        except Exception:  # noqa: BLE001 — best-effort callback
            pass

    def thread_safe_call(self, fn: Callable[[], None]) -> None:
        QMetaObject.invokeMethod(self, "_do_call", Qt.QueuedConnection, Q_ARG(object, fn))


def _setup_app_fonts(app: QApplication) -> None:
    # Tenta Inter; senao fica nas fontes do sistema (Segoe UI, Cantarell, etc.)
    family = "Inter"
    if family not in QFontDatabase.families():
        # fallback ja esta no QSS via font-family stack
        pass
    app.setFont(QFont(family, 10))


def main() -> int:
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName("Cerys Cert Installer v2")
    app.setOrganizationName("Cerys")
    _setup_app_fonts(app)

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
