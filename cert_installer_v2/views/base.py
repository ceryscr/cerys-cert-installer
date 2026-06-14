from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, Qt
from PySide6.QtWidgets import QLabel, QWidget

from cert_installer_v2.widgets.async_worker import run_async

if TYPE_CHECKING:
    from cert_installer_v2.app import MainWindow


class BaseView(QWidget):
    title: str = ""
    subtitle: str = ""
    nav_key: str = ""
    # Views com rotulos clicaveis (ex.: cards do dashboard) desligam isto para
    # nao consumir o clique ao tornar o texto selecionavel.
    make_text_selectable: bool = True

    def __init__(self, window: "MainWindow") -> None:
        super().__init__(window)
        self.window_ref = window
        self._workers: list[QObject] = []
        self._build()
        if self.make_text_selectable:
            self._enable_text_selection()

    def _enable_text_selection(self) -> None:
        """Permite selecionar e copiar (mouse + teclado) o texto de todos os
        rotulos da view. Pula rotulos clicaveis (cursor de mao) para nao
        atrapalhar a navegacao."""
        for lbl in self.findChildren(QLabel):
            if lbl.cursor().shape() == Qt.PointingHandCursor:
                continue
            lbl.setTextInteractionFlags(
                lbl.textInteractionFlags()
                | Qt.TextSelectableByMouse
                | Qt.TextSelectableByKeyboard
            )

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
