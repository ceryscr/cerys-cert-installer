from __future__ import annotations

import threading
import tkinter as tk
from tkinter import ttk
from typing import Callable, TYPE_CHECKING

if TYPE_CHECKING:
    from cert_installer.app import AppShell


class BaseScreen:
    title: str = ""
    subtitle: str = ""
    icon: str = ""

    def __init__(self, app: "AppShell", parent: ttk.Frame) -> None:
        self.app = app
        self.frame = ttk.Frame(parent, style="App.TFrame", padding=4)
        self._busy = False
        self._build()

    def show(self) -> None:
        self.frame.pack(fill="both", expand=True)
        self.on_show()

    def hide(self) -> None:
        self.frame.pack_forget()

    def on_show(self) -> None:
        return

    def _build(self) -> None:
        raise NotImplementedError

    def run_async(
        self,
        worker: Callable[[], object],
        *,
        on_success: Callable[[object], None] | None = None,
        on_error: Callable[[Exception], None] | None = None,
        on_complete: Callable[[], None] | None = None,
    ) -> None:
        def target() -> None:
            try:
                result = worker()
                if on_success is not None:
                    self.app.root.after(0, lambda: on_success(result))
            except Exception as exc:  # noqa: BLE001
                if on_error is not None:
                    self.app.root.after(0, lambda exc=exc: on_error(exc))
            finally:
                if on_complete is not None:
                    self.app.root.after(0, on_complete)

        threading.Thread(target=target, daemon=True).start()

    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.frame.configure(cursor="watch" if busy else "")

    def log(self, message: str, level: str = "info") -> None:
        self.app.log(message, level)
