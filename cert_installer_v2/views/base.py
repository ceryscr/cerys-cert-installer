from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QWidget

from cert_installer_v2.widgets.async_worker import run_async

if TYPE_CHECKING:
    from cert_installer_v2.app import MainWindow


class BaseView(QWidget):
    title: str = ""
    subtitle: str = ""
    nav_key: str = ""

    def __init__(self, window: "MainWindow") -> None:
        super().__init__(window)
        self.window_ref = window
        self._workers: list[QObject] = []
        self._build()

    @property
    def backend(self):
        return self.window_ref.backend

    @property
    def palette_obj(self):
        return self.window_ref.palette_obj

    def _build(self) -> None:
        raise NotImplementedError

    def on_show(self) -> None:
        return

    def run_async(self, *args, **kwargs):
        thread = run_async(*args, parent=self, **kwargs)
        self._workers.append(thread)
        thread.signals.finished.connect(lambda t=thread: self._cleanup_worker(t))
        # Spinner global do header durante operacoes async
        self.window_ref.header.spinner.start()
        return thread

    def _cleanup_worker(self, thread) -> None:
        try:
            self._workers.remove(thread)
        except ValueError:
            pass
        thread.quit()
        thread.deleteLater()
        if not self._workers:
            self.window_ref.header.spinner.stop()
