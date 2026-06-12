from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtGui import QColor


def _add_shadow(widget: QWidget, *, color: str = "rgba(0,0,0,0.30)", blur: int = 24, y_offset: int = 6) -> None:
    eff = QGraphicsDropShadowEffect(widget)
    eff.setBlurRadius(blur)
    eff.setOffset(0, y_offset)
    qc = QColor(0, 0, 0, 80)
    if color.startswith("rgba"):
        try:
            inner = color[color.index("(") + 1 : color.rindex(")")]
            parts = [p.strip() for p in inner.split(",")]
            if len(parts) == 4:
                qc = QColor(int(parts[0]), int(parts[1]), int(parts[2]), int(float(parts[3]) * 255))
        except (ValueError, IndexError):
            pass
    eff.setColor(qc)
    widget.setGraphicsEffect(eff)


class DashboardCard(QFrame):
    """Card clicavel do dashboard. Emite o sinal 'activated' quando clicado."""

    activated = Signal(str)

    def __init__(
        self,
        *,
        key: str,
        title: str,
        subtitle: str,
        description: str,
        cta_text: str,
        primary: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.key = key
        self.setObjectName(f"card-{key}")
        self.setProperty("class", "cardAccent" if primary else "card")
        self.setCursor(QCursor(Qt.PointingHandCursor))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(8)

        title_lbl = QLabel(title)
        title_lbl.setProperty("class", "cardTitle")
        layout.addWidget(title_lbl)

        subtitle_lbl = QLabel(subtitle)
        subtitle_lbl.setProperty("class", "cardSubtitle")
        subtitle_lbl.setWordWrap(True)
        layout.addWidget(subtitle_lbl)

        desc_lbl = QLabel(description)
        desc_lbl.setProperty("class", "cardBody")
        desc_lbl.setWordWrap(True)
        desc_lbl.setMinimumHeight(60)
        layout.addWidget(desc_lbl)

        layout.addSpacing(10)

        cta = QPushButton(cta_text)
        cta.setProperty("class", "primary" if primary else "")
        cta.setCursor(QCursor(Qt.PointingHandCursor))
        cta.clicked.connect(self._emit_activated)
        layout.addWidget(cta)

        _add_shadow(self)

    def _emit_activated(self) -> None:
        self.activated.emit(self.key)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            self.activated.emit(self.key)
        super().mousePressEvent(event)


class InfoCard(QFrame):
    """Card de info simples para resumos/status."""

    def __init__(self, title: str, body: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("class", "card")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(8)

        self.title_lbl = QLabel(title)
        self.title_lbl.setProperty("class", "cardTitle")
        layout.addWidget(self.title_lbl)

        self.body_lbl = QLabel(body)
        self.body_lbl.setProperty("class", "cardBody")
        self.body_lbl.setWordWrap(True)
        self.body_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.body_lbl)

    def set_body(self, text: str) -> None:
        self.body_lbl.setText(text)


class StatusBadge(QLabel):
    """Pequena pill de status (ok / warn / danger)."""

    def __init__(self, text: str = "", level: str = "ok", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.set_level(level)
        self.setAlignment(Qt.AlignCenter)

    def set_level(self, level: str) -> None:
        cls = {
            "ok": "statusOk",
            "success": "statusOk",
            "warn": "statusWarn",
            "warning": "statusWarn",
            "danger": "statusDanger",
            "error": "statusDanger",
        }.get(level, "statusOk")
        self.setProperty("class", cls)
        style = self.style()
        if style is not None:
            style.unpolish(self)
            style.polish(self)
