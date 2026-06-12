from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import QLineEdit


class DropZoneLineEdit(QLineEdit):
    """QLineEdit que aceita arrastar-e-soltar arquivos.

    Emite `file_dropped(str)` quando o usuario solta um arquivo.
    Tambem atualiza o texto com o caminho automaticamente.
    """

    file_dropped = Signal(str)

    def __init__(self, *, accept_extensions: tuple[str, ...] = (), parent=None) -> None:
        super().__init__(parent)
        self._accept_extensions = tuple(ext.lower().lstrip(".") for ext in accept_extensions)
        self.setAcceptDrops(True)

    def _is_accepted(self, path: str) -> bool:
        if not self._accept_extensions:
            return True
        p = Path(path)
        return p.suffix.lower().lstrip(".") in self._accept_extensions

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        mime = event.mimeData()
        if mime.hasUrls():
            for url in mime.urls():
                if url.isLocalFile() and self._is_accepted(url.toLocalFile()):
                    event.acceptProposedAction()
                    self.setProperty("dragHover", True)
                    self._refresh_style()
                    return
        event.ignore()

    def dragLeaveEvent(self, event) -> None:  # noqa: N802
        self.setProperty("dragHover", False)
        self._refresh_style()
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        for url in event.mimeData().urls():
            if not url.isLocalFile():
                continue
            path = url.toLocalFile()
            if self._is_accepted(path):
                self.setText(path)
                self.file_dropped.emit(path)
                event.acceptProposedAction()
                break
        self.setProperty("dragHover", False)
        self._refresh_style()

    def _refresh_style(self) -> None:
        style = self.style()
        if style is not None:
            style.unpolish(self)
            style.polish(self)
