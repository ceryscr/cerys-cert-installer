from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from cert_installer_v2.widgets.spinner import Spinner


class Header(QWidget):
    back_clicked = Signal()
    theme_toggled = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("header")

        outer = QHBoxLayout(self)
        outer.setContentsMargins(32, 26, 32, 18)
        outer.setSpacing(16)

        self.back_btn = QPushButton("<  Painel")
        self.back_btn.setProperty("class", "ghost")
        self.back_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.back_btn.clicked.connect(self.back_clicked.emit)
        self.back_btn.hide()
        outer.addWidget(self.back_btn, 0, Qt.AlignTop)

        title_box = QVBoxLayout()
        title_box.setSpacing(6)
        self.title_lbl = QLabel("")
        self.title_lbl.setObjectName("breadcrumb")
        self.subtitle_lbl = QLabel("")
        self.subtitle_lbl.setObjectName("subtitle")
        self.subtitle_lbl.setWordWrap(True)
        title_box.addWidget(self.title_lbl)
        title_box.addWidget(self.subtitle_lbl)
        outer.addLayout(title_box, 1)

        self.spinner = Spinner(diameter=18, color="#14B8A6")
        outer.addWidget(self.spinner, 0, Qt.AlignTop)

        self.theme_btn = QPushButton("Modo claro")
        self.theme_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.theme_btn.clicked.connect(self.theme_toggled.emit)
        outer.addWidget(self.theme_btn, 0, Qt.AlignTop)

    def set_breadcrumb(self, title: str, subtitle: str, *, show_back: bool) -> None:
        self.title_lbl.setText(title)
        self.subtitle_lbl.setText(subtitle)
        self.back_btn.setVisible(show_back)

    def set_theme_label(self, label: str) -> None:
        self.theme_btn.setText(label)
