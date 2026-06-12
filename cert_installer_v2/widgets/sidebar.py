from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QCursor, QPainter, QPixmap, QFont, QColor
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

BANNER_SIZE = 250
SIDEBAR_WIDTH = 320


class BannerPanel(QWidget):
    """Banner 250x250. Carrega imagem do disco ou desenha placeholder com a marca."""

    clicked = Signal()

    def __init__(
        self,
        *,
        image_path: Path | None,
        brand_name: str,
        placeholder_title: str,
        placeholder_subtitle: str,
        placeholder_footer: str,
        accent_color: str,
        on_color: str,
        text_secondary: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setFixedSize(BANNER_SIZE, BANNER_SIZE)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self._image_path = image_path
        self._brand_name = brand_name
        self._placeholder_title = placeholder_title
        self._placeholder_subtitle = placeholder_subtitle
        self._placeholder_footer = placeholder_footer
        self._accent = accent_color
        self._on_color = on_color
        self._text_secondary = text_secondary
        self._pixmap: QPixmap | None = None
        self._load_image()

    def _load_image(self) -> None:
        if self._image_path and self._image_path.exists() and self._image_path.is_file():
            pix = QPixmap(str(self._image_path))
            if not pix.isNull():
                self._pixmap = pix.scaled(
                    BANNER_SIZE, BANNER_SIZE,
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation,
                )
                return
        self._pixmap = None

    def update_palette(
        self,
        *,
        image_path: Path | None,
        accent_color: str,
        on_color: str,
        text_secondary: str,
    ) -> None:
        self._image_path = image_path
        self._accent = accent_color
        self._on_color = on_color
        self._text_secondary = text_secondary
        self._load_image()
        self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        if self._pixmap is not None:
            x = (BANNER_SIZE - self._pixmap.width()) // 2
            y = (BANNER_SIZE - self._pixmap.height()) // 2
            painter.drawPixmap(x, y, self._pixmap)
            return

        # Placeholder: gradient + texto da marca
        accent = QColor(self._accent)
        accent_dim = QColor(self._accent)
        accent_dim.setAlpha(200)

        painter.setBrush(accent)
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(0, 0, BANNER_SIZE, BANNER_SIZE, 14, 14)

        # Borda interna
        pen = painter.pen()
        pen_color = QColor(self._on_color)
        pen_color.setAlpha(80)
        from PySide6.QtGui import QPen
        painter.setPen(QPen(pen_color, 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(10, 10, BANNER_SIZE - 20, BANNER_SIZE - 20, 10, 10)

        on = QColor(self._on_color)
        painter.setPen(on)

        font = painter.font()
        font.setFamily("Inter")
        font.setBold(True)
        font.setPointSize(10)
        painter.setFont(font)
        painter.drawText(0, 70, BANNER_SIZE, 20, Qt.AlignCenter, self._brand_name.upper())

        font.setPointSize(16)
        painter.setFont(font)
        painter.drawText(0, 100, BANNER_SIZE, 30, Qt.AlignCenter, self._placeholder_title)

        font.setPointSize(10)
        font.setBold(False)
        painter.setFont(font)
        sub_color = QColor(self._on_color); sub_color.setAlpha(200)
        painter.setPen(sub_color)
        painter.drawText(20, 135, BANNER_SIZE - 40, 40, Qt.AlignCenter | Qt.TextWordWrap, self._placeholder_subtitle)

        font.setPointSize(9)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(on)
        painter.drawText(0, BANNER_SIZE - 30, BANNER_SIZE, 18, Qt.AlignCenter, self._placeholder_footer)


class Sidebar(QWidget):
    nav_changed = Signal(str)
    banner_clicked = Signal()
    cta_clicked = Signal()
    brand_clicked = Signal()

    NAV_ITEMS = (
        ("dashboard", "Painel"),
        ("install", "Instalar certificado"),
        ("manage", "Gerenciar"),
        ("convert", "Converter formatos"),
        ("generate", "Gerar CSR / auto-assinado"),
        ("pkcs11", "Smartcard / PKCS#11"),
        ("backup", "Backup / Exportar"),
    )

    def __init__(
        self,
        *,
        brand_name: str,
        brand_tagline: str,
        site_label: str,
        cta_text: str,
        powered_by: str,
        banner: BannerPanel,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(SIDEBAR_WIDTH)
        self._nav_buttons: dict[str, QPushButton] = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(22, 26, 22, 22)
        outer.setSpacing(16)

        # === Brand ===
        brand_box = QVBoxLayout()
        brand_box.setSpacing(8)
        chip_holder = QHBoxLayout()
        chip_holder.setContentsMargins(0, 0, 0, 0)
        chip = QWidget()
        chip.setObjectName("brandChip")
        chip_layout = QHBoxLayout(chip)
        chip_layout.setContentsMargins(0, 0, 0, 0)
        chip_text = QLabel(brand_name.upper())
        chip_text.setObjectName("brandChipText")
        chip_layout.addWidget(chip_text)
        chip_holder.addWidget(chip, 0, Qt.AlignLeft)
        chip_holder.addStretch()
        brand_box.addLayout(chip_holder)

        name = QLabel(brand_name)
        name.setObjectName("brandName")
        name.setCursor(QCursor(Qt.PointingHandCursor))
        name.mousePressEvent = lambda _e: self.brand_clicked.emit()  # type: ignore[method-assign]
        brand_box.addWidget(name)

        tagline = QLabel(brand_tagline)
        tagline.setObjectName("brandTagline")
        brand_box.addWidget(tagline)

        if site_label:
            link = QLabel(site_label)
            link.setProperty("class", "sidebarLink")
            link.setCursor(QCursor(Qt.PointingHandCursor))
            link.mousePressEvent = lambda _e: self.brand_clicked.emit()  # type: ignore[method-assign]
            brand_box.addWidget(link)

        outer.addLayout(brand_box)

        # === Separator ===
        sep1 = QFrame()
        sep1.setProperty("class", "separator")
        outer.addWidget(sep1)

        # === Nav ===
        nav_label = QLabel("NAVEGAR")
        nav_label.setObjectName("sidebarSection")
        outer.addWidget(nav_label)

        for key, label in self.NAV_ITEMS:
            btn = QPushButton(label)
            btn.setProperty("class", "navItem")
            btn.setCheckable(True)
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.clicked.connect(lambda _checked=False, k=key: self._on_nav(k))
            outer.addWidget(btn)
            self._nav_buttons[key] = btn

        # === Separator ===
        sep2 = QFrame()
        sep2.setProperty("class", "separator")
        outer.addWidget(sep2)

        # === Vitrine ===
        vit_label = QLabel("VITRINE")
        vit_label.setObjectName("sidebarSection")
        outer.addWidget(vit_label)

        banner.clicked.connect(self.banner_clicked.emit)
        banner_row = QHBoxLayout()
        banner_row.setContentsMargins(0, 0, 0, 0)
        banner_row.addWidget(banner, 0, Qt.AlignHCenter)
        outer.addLayout(banner_row)

        cta = QPushButton(cta_text)
        cta.setProperty("class", "primary")
        cta.setCursor(QCursor(Qt.PointingHandCursor))
        cta.clicked.connect(self.cta_clicked.emit)
        outer.addWidget(cta)

        if site_label:
            link2 = QLabel(site_label)
            link2.setProperty("class", "sidebarLink")
            link2.setCursor(QCursor(Qt.PointingHandCursor))
            link2.mousePressEvent = lambda _e: self.brand_clicked.emit()  # type: ignore[method-assign]
            outer.addWidget(link2)

        outer.addStretch(1)

        # === Footer ===
        footer = QLabel(powered_by)
        footer.setProperty("class", "muted")
        footer.setStyleSheet("font-size: 11px;")
        outer.addWidget(footer)

    def _on_nav(self, key: str) -> None:
        for k, btn in self._nav_buttons.items():
            btn.setChecked(k == key)
        self.nav_changed.emit(key)

    def select(self, key: str) -> None:
        for k, btn in self._nav_buttons.items():
            btn.setChecked(k == key)
