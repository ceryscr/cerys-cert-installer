from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal, QSize, QPointF, QRectF
from PySide6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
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
        painter.setRenderHint(QPainter.TextAntialiasing)

        radius = 18
        bg_path = QPainterPath()
        bg_path.addRoundedRect(0, 0, BANNER_SIZE, BANNER_SIZE, radius, radius)

        # Imagem real (se houver): recorta nos cantos arredondados.
        if self._pixmap is not None:
            painter.setClipPath(bg_path)
            x = (BANNER_SIZE - self._pixmap.width()) // 2
            y = (BANNER_SIZE - self._pixmap.height()) // 2
            painter.drawPixmap(x, y, self._pixmap)
            return

        accent = QColor(self._accent)
        on = QColor(self._on_color)
        top = accent.lighter(120)
        bottom = accent.darker(140)

        # Fundo: gradiente vertical com cantos arredondados.
        grad = QLinearGradient(0, 0, 0, BANNER_SIZE)
        grad.setColorAt(0.0, top)
        grad.setColorAt(1.0, bottom)
        painter.setPen(Qt.NoPen)
        painter.fillPath(bg_path, QBrush(grad))
        painter.setClipPath(bg_path)  # tudo a seguir respeita o arredondado

        # Brilho radial suave no topo.
        glow = QRadialGradient(BANNER_SIZE * 0.5, BANNER_SIZE * 0.12, BANNER_SIZE * 0.75)
        c0 = QColor(on); c0.setAlpha(46); glow.setColorAt(0.0, c0)
        c1 = QColor(on); c1.setAlpha(0); glow.setColorAt(1.0, c1)
        painter.fillRect(0, 0, BANNER_SIZE, BANNER_SIZE, QBrush(glow))

        # Aro decorativo discreto saindo do canto inferior direito.
        ring = QColor(on); ring.setAlpha(22)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(ring, 1.5))
        painter.drawEllipse(QPointF(BANNER_SIZE - 6, BANNER_SIZE + 2), 70, 70)
        painter.drawEllipse(QPointF(BANNER_SIZE - 6, BANNER_SIZE + 2), 104, 104)

        # Badge circular com cadeado.
        cx, cy, br = BANNER_SIZE / 2, 58.0, 30.0
        fill = QColor(on); fill.setAlpha(40)
        painter.setPen(Qt.NoPen)
        painter.setBrush(fill)
        painter.drawEllipse(QPointF(cx, cy), br, br)
        painter.setBrush(Qt.NoBrush)
        outline = QColor(on); outline.setAlpha(110)
        painter.setPen(QPen(outline, 1.5))
        painter.drawEllipse(QPointF(cx, cy), br, br)

        # Cadeado: arco (shackle) + corpo + furo.
        shackle = QPen(on, 2.4)
        shackle.setCapStyle(Qt.RoundCap)
        painter.setPen(shackle)
        painter.drawArc(QRectF(cx - 8, cy - 16, 16, 17), 0, 180 * 16)
        painter.setPen(Qt.NoPen)
        painter.setBrush(on)
        painter.drawRoundedRect(QRectF(cx - 11, cy - 4, 22, 17), 4, 4)
        painter.setBrush(bottom)
        painter.drawEllipse(QPointF(cx, cy + 4), 2.2, 2.2)

        # Marca (uppercase, espacada).
        brand_c = QColor(on); brand_c.setAlpha(230)
        painter.setPen(brand_c)
        f_brand = QFont("Inter")
        f_brand.setBold(True)
        f_brand.setPointSize(9)
        f_brand.setLetterSpacing(QFont.PercentageSpacing, 145)
        painter.setFont(f_brand)
        painter.drawText(
            QRectF(0, 96, BANNER_SIZE, 16),
            int(Qt.AlignHCenter | Qt.AlignVCenter),
            self._brand_name.upper(),
        )

        # Titulo.
        painter.setPen(on)
        f_title = QFont("Inter")
        f_title.setBold(True)
        f_title.setPointSize(15)
        painter.setFont(f_title)
        painter.drawText(
            QRectF(12, 116, BANNER_SIZE - 24, 30),
            int(Qt.AlignHCenter | Qt.AlignVCenter),
            self._placeholder_title,
        )

        # Subtitulo (quebra linha).
        sub_c = QColor(on); sub_c.setAlpha(210)
        painter.setPen(sub_c)
        f_sub = QFont("Inter")
        f_sub.setPointSize(9)
        painter.setFont(f_sub)
        painter.drawText(
            QRectF(22, 150, BANNER_SIZE - 44, 40),
            int(Qt.AlignHCenter | Qt.TextWordWrap),
            self._placeholder_subtitle,
        )

        # Rodape em "pill".
        pill_w, pill_h = float(BANNER_SIZE - 84), 26.0
        pill = QRectF((BANNER_SIZE - pill_w) / 2, BANNER_SIZE - 42, pill_w, pill_h)
        pill_bg = QColor(on); pill_bg.setAlpha(30)
        painter.setPen(Qt.NoPen)
        painter.setBrush(pill_bg)
        painter.drawRoundedRect(pill, pill_h / 2, pill_h / 2)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(on)
        f_foot = QFont("Inter")
        f_foot.setBold(True)
        f_foot.setPointSize(8)
        painter.setFont(f_foot)
        painter.drawText(pill, int(Qt.AlignCenter), self._placeholder_footer)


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
        # A largura e governada pelo QScrollArea que envolve a sidebar (em app.py),
        # para que o conteudo possa rolar em janelas baixas em vez de sobrepor.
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
