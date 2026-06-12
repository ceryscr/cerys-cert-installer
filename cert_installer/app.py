from __future__ import annotations

import os
import shutil
import subprocess
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import messagebox, ttk

from cert_installer.config import (
    AppConfig,
    load_config,
    load_preferences,
    save_preferences,
)
from cert_installer.core import InstallerService
from cert_installer.screens.backup import BackupScreen
from cert_installer.screens.base import BaseScreen
from cert_installer.screens.convert import ConvertScreen
from cert_installer.screens.dashboard import DashboardScreen
from cert_installer.screens.generate import GenerateScreen
from cert_installer.screens.install import InstallScreen
from cert_installer.screens.manage import ManageScreen
from cert_installer.screens.pkcs11 import Pkcs11Screen
from cert_installer.theme import Palette, apply_styles, palette_for


BANNER_SIZE = 250
SIDEBAR_WIDTH = 320


class AppShell:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.project_root = Path(__file__).resolve().parents[1]
        self.config: AppConfig = load_config(self.project_root)
        self.preferences = load_preferences(self.project_root)
        self.service = InstallerService(self.project_root)

        preferred_theme = self.preferences.get("theme") or self.config.theme.default
        if preferred_theme not in ("dark", "light"):
            preferred_theme = "dark"
        self.current_theme: str = preferred_theme
        self.palette: Palette = palette_for(self.current_theme, self.config.theme.primary_color)

        self._banner_image: tk.PhotoImage | None = None
        self._themable_tk_widgets: list[tuple[tk.Widget, dict[str, str]]] = []

        self.screens: dict[str, BaseScreen] = {}
        self.current_screen_key: str = "dashboard"

        self.breadcrumb_var = tk.StringVar(value=self.config.brand.hero_title)
        self.hero_subtitle_var = tk.StringVar(value=self.config.brand.hero_subtitle)
        self.theme_button_var = tk.StringVar(value=self._theme_button_label())

        self.style = ttk.Style()
        self._configure_root()
        self._build_ui()
        self._apply_theme(self.palette)

    def _configure_root(self) -> None:
        self.root.title(self.config.brand.app_title)
        self.root.geometry("1320x860")
        self.root.minsize(1140, 740)

    def _build_ui(self) -> None:
        shell = ttk.Frame(self.root, style="App.TFrame")
        shell.pack(fill="both", expand=True)
        shell.columnconfigure(0, weight=1)
        shell.columnconfigure(1, weight=0)
        shell.rowconfigure(0, weight=1)

        main_area = ttk.Frame(shell, style="App.TFrame")
        main_area.grid(row=0, column=0, sticky="nsew")
        main_area.columnconfigure(0, weight=1)
        main_area.columnconfigure(1, weight=0)
        main_area.rowconfigure(1, weight=1)

        self._build_header(main_area)

        canvas_holder = ttk.Frame(main_area, style="App.TFrame")
        canvas_holder.grid(row=1, column=0, columnspan=2, sticky="nsew")
        canvas_holder.columnconfigure(0, weight=1)
        canvas_holder.columnconfigure(1, weight=0)
        canvas_holder.rowconfigure(0, weight=1)

        self.canvas = tk.Canvas(canvas_holder, highlightthickness=0, borderwidth=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self._register_tk_widget(self.canvas, background="background")

        scrollbar = ttk.Scrollbar(canvas_holder, orient="vertical", command=self.canvas.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=scrollbar.set)

        self.scroll_frame = ttk.Frame(self.canvas, style="App.TFrame")
        self.canvas_window = self.canvas.create_window((0, 0), window=self.scroll_frame, anchor="nw")
        self.scroll_frame.bind("<Configure>", self._sync_scroll_region)
        self.canvas.bind("<Configure>", self._resize_scroll_window)
        self.root.bind_all("<MouseWheel>", self._on_mousewheel, add="+")
        self.root.bind_all("<Button-4>", self._on_mousewheel, add="+")
        self.root.bind_all("<Button-5>", self._on_mousewheel, add="+")

        self.content_container = ttk.Frame(self.scroll_frame, style="App.TFrame", padding=(28, 8, 28, 28))
        self.content_container.pack(fill="both", expand=True)

        self.sidebar = ttk.Frame(shell, style="Sidebar.TFrame", width=SIDEBAR_WIDTH)
        self.sidebar.grid(row=0, column=1, sticky="ns")
        self.sidebar.grid_propagate(False)
        self._build_sidebar(self.sidebar)

        self._register_screens()
        self.show_screen("dashboard")

    def _build_header(self, parent: ttk.Frame) -> None:
        header = ttk.Frame(parent, style="App.TFrame", padding=(28, 24, 28, 18))
        header.grid(row=0, column=0, columnspan=2, sticky="ew")
        header.columnconfigure(1, weight=1)
        header.columnconfigure(2, weight=0)

        self.back_button = ttk.Button(
            header,
            text="< Painel",
            style="Ghost.TButton",
            command=lambda: self.show_screen("dashboard"),
        )
        # not gridded by default — shown by _refresh_back_button

        title_box = ttk.Frame(header, style="App.TFrame")
        title_box.grid(row=0, column=1, sticky="w")
        title_box.columnconfigure(0, weight=1)
        ttk.Label(title_box, textvariable=self.breadcrumb_var, style="Hero.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            title_box,
            textvariable=self.hero_subtitle_var,
            style="HeroBody.TLabel",
            wraplength=820,
        ).grid(row=1, column=0, sticky="w", pady=(6, 0))

        self.theme_toggle_button = ttk.Button(
            header,
            textvariable=self.theme_button_var,
            style="Secondary.TButton",
            command=self._toggle_theme,
        )
        self.theme_toggle_button.grid(row=0, column=2, sticky="ne", padx=(16, 0))

        self.header_frame = header

    def _build_sidebar(self, sidebar: ttk.Frame) -> None:
        sidebar.columnconfigure(0, weight=1)
        sidebar.rowconfigure(99, weight=1)

        top_divider = tk.Frame(sidebar, height=1)
        top_divider.grid(row=0, column=0, sticky="ew", padx=22)
        self._register_tk_widget(top_divider, background="sidebar_border")

        brand_section = ttk.Frame(sidebar, style="Sidebar.TFrame")
        brand_section.grid(row=1, column=0, sticky="ew", padx=22, pady=(24, 14))
        brand_section.columnconfigure(0, weight=1)

        chip = ttk.Frame(brand_section, style="Chip.TFrame", padding=(10, 4))
        chip.grid(row=0, column=0, sticky="w")
        ttk.Label(chip, text=self.config.brand.name.upper(), style="ChipBrand.TLabel").pack()

        ttk.Label(brand_section, text=self.config.brand.name, style="Brand.TLabel").grid(
            row=1, column=0, sticky="w", pady=(10, 0)
        )
        ttk.Label(brand_section, text=self.config.brand.tagline, style="BrandTag.TLabel").grid(
            row=2, column=0, sticky="w", pady=(2, 0)
        )

        if self.config.brand.site_label:
            self.brand_site_link = ttk.Label(
                brand_section,
                text=self.config.brand.site_label,
                style="SidebarLink.TLabel",
                cursor="hand2",
            )
            self.brand_site_link.grid(row=3, column=0, sticky="w", pady=(8, 0))
            self.brand_site_link.bind(
                "<Button-1>", lambda _e: self.open_url(self.config.brand.site_url)
            )

        divider_mid = tk.Frame(sidebar, height=1)
        divider_mid.grid(row=2, column=0, sticky="ew", padx=22, pady=(6, 18))
        self._register_tk_widget(divider_mid, background="sidebar_border")

        banner_section = ttk.Frame(sidebar, style="Sidebar.TFrame")
        banner_section.grid(row=3, column=0, sticky="ew", padx=22)
        banner_section.columnconfigure(0, weight=1)

        ttk.Label(
            banner_section,
            text="Vitrine de certificados",
            style="SidebarMuted.TLabel",
        ).grid(row=0, column=0, sticky="w", pady=(0, 8))

        self.banner_canvas = tk.Canvas(
            banner_section,
            width=BANNER_SIZE,
            height=BANNER_SIZE,
            highlightthickness=0,
            borderwidth=0,
            cursor="hand2",
        )
        self.banner_canvas.grid(row=1, column=0, sticky="w")
        self.banner_canvas.bind("<Button-1>", self._on_banner_click)
        self._register_tk_widget(self.banner_canvas, background="placeholder_bg")

        self.cta_button = ttk.Button(
            banner_section,
            text=self.config.banner.cta_text,
            style="CTA.TButton",
            command=self._on_cta_click,
        )
        self.cta_button.grid(row=2, column=0, sticky="ew", pady=(14, 0))

        site_row = ttk.Frame(banner_section, style="Sidebar.TFrame")
        site_row.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        site_row.columnconfigure(0, weight=1)
        ttk.Label(
            site_row,
            text="Conheca o portfolio completo:",
            style="SidebarBody.TLabel",
        ).grid(row=0, column=0, sticky="w")
        self.cta_link = ttk.Label(
            site_row,
            text=self.config.brand.site_label or self.config.brand.site_url,
            style="SidebarLink.TLabel",
            cursor="hand2",
        )
        self.cta_link.grid(row=1, column=0, sticky="w", pady=(2, 0))
        self.cta_link.bind("<Button-1>", lambda _e: self.open_url(self.config.brand.site_url))

        spacer = ttk.Frame(sidebar, style="Sidebar.TFrame")
        spacer.grid(row=99, column=0, sticky="nsew")

        footer = ttk.Frame(sidebar, style="Sidebar.TFrame")
        footer.grid(row=100, column=0, sticky="ew", padx=22, pady=(20, 22))
        footer.columnconfigure(0, weight=1)
        footer_text = (
            self.config.brand.powered_by
            or f"Powered by {self.config.brand.name}"
        )
        ttk.Label(footer, text=footer_text, style="SidebarMuted.TLabel").grid(row=0, column=0, sticky="w")

    def _register_screens(self) -> None:
        registry: list[tuple[str, type[BaseScreen]]] = [
            ("dashboard", DashboardScreen),
            ("install", InstallScreen),
            ("manage", ManageScreen),
            ("convert", ConvertScreen),
            ("generate", GenerateScreen),
            ("pkcs11", Pkcs11Screen),
            ("backup", BackupScreen),
        ]
        for key, cls in registry:
            screen = cls(self, self.content_container)
            screen.hide()
            self.screens[key] = screen

    def show_screen(self, key: str) -> None:
        if key not in self.screens:
            return
        for current_key, screen in self.screens.items():
            if current_key != key:
                screen.hide()
        self.current_screen_key = key
        screen = self.screens[key]
        title = screen.title or self.config.brand.app_title
        subtitle = screen.subtitle or ""
        if key == "dashboard":
            self.breadcrumb_var.set(self.config.brand.hero_title)
            self.hero_subtitle_var.set(self.config.brand.hero_subtitle)
            self.back_button.grid_forget()
        else:
            self.breadcrumb_var.set(title)
            self.hero_subtitle_var.set(subtitle)
            self.back_button.grid(row=0, column=0, sticky="nw")
        screen.show()
        self.canvas.yview_moveto(0)

    def log(self, message: str, level: str = "info") -> None:
        install_screen = self.screens.get("install")
        if isinstance(install_screen, InstallScreen):
            install_screen.append_log(message, level)

    def open_url(self, url: str) -> None:
        if not url:
            return
        if os.geteuid() == 0 and self._open_url_as_target_user(url):
            return
        try:
            if webbrowser.open(url, new=2):
                return
        except (webbrowser.Error, OSError):
            pass
        messagebox.showinfo(
            "Abrir link",
            f"Nao consegui abrir o navegador automaticamente.\n\nLink:\n{url}",
        )

    def _open_url_as_target_user(self, url: str) -> bool:
        target_user = self.service.target_user
        if not target_user or target_user == "root":
            return False

        target_home = str(self.service.target_home)
        target_uid = self.service.target_uid

        env_vars = {
            "DISPLAY": os.environ.get("DISPLAY", ":0"),
            "HOME": target_home,
            "USER": target_user,
            "LOGNAME": target_user,
            "PATH": "/usr/local/bin:/usr/bin:/bin",
            "LANG": os.environ.get("LANG", "C.UTF-8"),
        }
        xauth = os.environ.get("XAUTHORITY", "").strip()
        if xauth and Path(xauth).exists():
            env_vars["XAUTHORITY"] = xauth

        if target_uid is not None:
            runtime_dir = Path(f"/run/user/{target_uid}")
            if runtime_dir.exists():
                env_vars["XDG_RUNTIME_DIR"] = str(runtime_dir)
                bus_socket = runtime_dir / "bus"
                if bus_socket.exists():
                    env_vars["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={bus_socket}"

        opener_chain = ["xdg-open", "gio", "gnome-open", "kde-open"]
        opener = next((cmd for cmd in opener_chain if shutil.which(cmd)), None)
        if opener is None:
            return False

        if opener == "gio":
            inner_cmd = ["gio", "open", url]
        else:
            inner_cmd = [opener, url]

        env_args = [f"{key}={value}" for key, value in env_vars.items()]

        if shutil.which("runuser"):
            cmd = ["runuser", "-u", target_user, "--", "env", *env_args, *inner_cmd]
        elif shutil.which("sudo"):
            cmd = ["sudo", "-u", target_user, "--", "env", *env_args, *inner_cmd]
        else:
            return False

        try:
            subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
                close_fds=True,
            )
            return True
        except (OSError, FileNotFoundError):
            return False

    def _on_banner_click(self, _event: tk.Event) -> None:
        url = self.config.banner.cta_url or self.config.brand.site_url
        self.open_url(url)

    def _on_cta_click(self) -> None:
        url = self.config.banner.cta_url or self.config.brand.site_url
        self.open_url(url)

    def _theme_button_label(self) -> str:
        return "Modo claro" if self.current_theme == "dark" else "Modo escuro"

    def _toggle_theme(self) -> None:
        next_theme = "light" if self.current_theme == "dark" else "dark"
        self.current_theme = next_theme
        self.palette = palette_for(next_theme, self.config.theme.primary_color)
        self.preferences["theme"] = next_theme
        save_preferences(self.project_root, self.preferences)
        self._apply_theme(self.palette)

    def _apply_theme(self, palette: Palette) -> None:
        self.palette = palette
        self.theme_button_var.set(self._theme_button_label())
        self.root.configure(bg=palette.background)
        apply_styles(self.style, palette)

        for widget, options in self._themable_tk_widgets:
            self._apply_widget_palette(widget, options)

        for screen in self.screens.values():
            method = getattr(screen, "apply_theme", None)
            if callable(method):
                method(palette)

        self._render_banner()

    def _register_tk_widget(self, widget: tk.Widget, **palette_options: str) -> None:
        self._themable_tk_widgets.append((widget, palette_options))
        self._apply_widget_palette(widget, palette_options)

    register_tk_widget = _register_tk_widget

    def _apply_widget_palette(self, widget: tk.Widget, palette_options: dict[str, str]) -> None:
        try:
            resolved = {option: getattr(self.palette, key) for option, key in palette_options.items()}
            widget.configure(**resolved)
        except tk.TclError:
            pass

    def _render_banner(self) -> None:
        if not hasattr(self, "banner_canvas"):
            return
        self.banner_canvas.delete("all")
        self.banner_canvas.configure(background=self.palette.placeholder_bg)

        image_path = self.config.resolve_asset(self.config.banner.image_path)
        loaded_image: tk.PhotoImage | None = None
        if image_path and image_path.exists() and image_path.is_file():
            try:
                loaded_image = tk.PhotoImage(file=str(image_path))
            except tk.TclError:
                loaded_image = None

        if loaded_image is not None:
            self._banner_image = loaded_image
            offset_x = max(0, (BANNER_SIZE - loaded_image.width()) // 2)
            offset_y = max(0, (BANNER_SIZE - loaded_image.height()) // 2)
            self.banner_canvas.create_image(offset_x, offset_y, image=self._banner_image, anchor="nw")
            return

        self._banner_image = None
        self.banner_canvas.create_rectangle(
            0, 0, BANNER_SIZE, BANNER_SIZE,
            fill=self.palette.placeholder_bg,
            outline=self.palette.placeholder_bg,
        )
        self.banner_canvas.create_rectangle(
            12, 12, BANNER_SIZE - 12, BANNER_SIZE - 12,
            outline=self.palette.placeholder_accent_fg,
            width=1,
        )
        self.banner_canvas.create_text(
            BANNER_SIZE // 2, BANNER_SIZE // 2 - 36,
            text=self.config.brand.name.upper(),
            fill=self.palette.placeholder_accent_fg,
            font=("DejaVu Sans", 11, "bold"),
        )
        self.banner_canvas.create_text(
            BANNER_SIZE // 2, BANNER_SIZE // 2 - 4,
            text=self.config.banner.placeholder_title,
            fill=self.palette.placeholder_fg,
            font=("DejaVu Sans", 16, "bold"),
        )
        self.banner_canvas.create_text(
            BANNER_SIZE // 2, BANNER_SIZE // 2 + 28,
            text=self.config.banner.placeholder_subtitle,
            fill=self.palette.placeholder_fg,
            font=("DejaVu Sans", 10),
        )
        self.banner_canvas.create_text(
            BANNER_SIZE // 2, BANNER_SIZE - 24,
            text=self.config.banner.placeholder_footer,
            fill=self.palette.placeholder_accent_fg,
            font=("DejaVu Sans", 9, "bold"),
        )

    def _sync_scroll_region(self, _event: tk.Event) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _resize_scroll_window(self, event: tk.Event) -> None:
        self.canvas.itemconfigure(self.canvas_window, width=event.width)

    _SELF_SCROLLING_WIDGETS: tuple[type, ...] = (
        ttk.Treeview,
        tk.Listbox,
        tk.Text,
        ttk.Combobox,
        tk.Spinbox,
    )
    try:
        _SELF_SCROLLING_WIDGETS = _SELF_SCROLLING_WIDGETS + (ttk.Spinbox,)
    except AttributeError:
        pass

    def _event_is_inside_self_scrolling(self, event: tk.Event) -> bool:
        widget = getattr(event, "widget", None)
        seen: set[int] = set()
        while widget is not None and id(widget) not in seen:
            seen.add(id(widget))
            if isinstance(widget, self._SELF_SCROLLING_WIDGETS):
                return True
            widget = getattr(widget, "master", None)
        return False

    def _event_targets_canvas(self, event: tk.Event) -> bool:
        widget = getattr(event, "widget", None)
        seen: set[int] = set()
        while widget is not None and id(widget) not in seen:
            seen.add(id(widget))
            if widget is self.canvas or widget is self.scroll_frame:
                return True
            widget = getattr(widget, "master", None)
        return False

    def _on_mousewheel(self, event: tk.Event) -> None:
        if self._event_is_inside_self_scrolling(event):
            return
        if not self._event_targets_canvas(event):
            return

        bbox = self.canvas.bbox("all")
        if not bbox:
            return
        content_height = bbox[3] - bbox[1]
        canvas_height = self.canvas.winfo_height()
        if canvas_height <= 0 or content_height <= canvas_height + 1:
            return

        if event.num == 4:
            self.canvas.yview_scroll(-1, "units")
            return
        if event.num == 5:
            self.canvas.yview_scroll(1, "units")
            return
        delta = getattr(event, "delta", 0)
        if delta:
            self.canvas.yview_scroll(int(-delta / 120), "units")


def main() -> None:
    root = tk.Tk()
    AppShell(root)
    root.mainloop()


if __name__ == "__main__":
    main()
