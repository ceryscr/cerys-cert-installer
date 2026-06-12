from __future__ import annotations

import math

from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget


class Spinner(QWidget):
    """Indicador de progresso circular indeterminado.

    Uso:
        spinner = Spinner(diameter=20, color="#14B8A6")
        spinner.start()  # comeca a animar
        spinner.stop()   # para e esconde
    """

    def __init__(
        self,
        *,
        diameter: int = 18,
        color: str = "#14B8A6",
        thickness: int = 2,
        speed_ms: int = 80,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._diameter = diameter
        self._color = QColor(color)
        self._thickness = thickness
        self._speed_ms = speed_ms
        self._angle = 0
        self._timer = QTimer(self)
        self._timer.setInterval(speed_ms)
        self._timer.timeout.connect(self._tick)
        self.setFixedSize(diameter + 4, diameter + 4)
        self.hide()

    def set_color(self, color: str) -> None:
        self._color = QColor(color)
        self.update()

    def start(self) -> None:
        if not self._timer.isActive():
            self._timer.start()
        self.show()

    def stop(self) -> None:
        self._timer.stop()
        self.hide()

    def _tick(self) -> None:
        self._angle = (self._angle + 30) % 360
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        rect = QRect(2, 2, self._diameter, self._diameter)

        # Arco principal (movel)
        pen = QPen(self._color, self._thickness, Qt.SolidLine, Qt.RoundCap)
        painter.setPen(pen)
        start_angle = int(self._angle * 16)
        span_angle = int(270 * 16)
        painter.drawArc(rect, -start_angle, -span_angle)

        # Trilho fantasma (atras, mais claro)
        ghost = QColor(self._color)
        ghost.setAlpha(60)
        pen.setColor(ghost)
        painter.setPen(pen)
        painter.drawArc(rect, -start_angle - span_angle, -(360 - 270) * 16)
