from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from cert_installer.core import InstalledCertificate, InstallerError
from cert_installer_v2.views.base import BaseView
from cert_installer_v2.widgets.card import StatusBadge


class ManageView(BaseView):
    title = "Gerenciar certificados"
    subtitle = "Lista certificados nas bases NSS e no trust store local, com remocao por destino."
    nav_key = "manage"

    def _build(self) -> None:
        self._items: dict[int, InstalledCertificate] = {}
        self._busy = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 0, 32, 32)
        layout.setSpacing(16)

        # Controls
        controls = QFrame()
        controls.setProperty("class", "card")
        c_l = QVBoxLayout(controls)
        c_l.setContentsMargins(20, 18, 20, 18)
        c_l.setSpacing(12)

        title = QLabel("Atualizacao e remocao")
        title.setProperty("class", "h2")
        c_l.addWidget(title)

        hint = QLabel("Lista certificados no NSS compartilhado, perfis Firefox e trust store local.")
        hint.setProperty("class", "muted")
        hint.setStyleSheet("font-size: 12px;")
        hint.setWordWrap(True)
        c_l.addWidget(hint)

        row = QHBoxLayout()
        row.setSpacing(10)
        pw_box = QVBoxLayout()
        pw_label = QLabel("Senha NSS/Firefox (se houver senha primaria)")
        pw_label.setProperty("class", "muted")
        pw_label.setStyleSheet("font-size: 11px;")
        pw_box.addWidget(pw_label)
        self.nss_password = QLineEdit()
        self.nss_password.setEchoMode(QLineEdit.Password)
        self.nss_password.setPlaceholderText("opcional")
        pw_box.addWidget(self.nss_password)
        row.addLayout(pw_box, 1)

        self.show_pw = QCheckBox("Mostrar senha")
        self.show_pw.stateChanged.connect(
            lambda: self.nss_password.setEchoMode(
                QLineEdit.Normal if self.show_pw.isChecked() else QLineEdit.Password
            )
        )
        row.addWidget(self.show_pw)
        row.addStretch()

        self.refresh_btn = QPushButton("Atualizar lista")
        self.refresh_btn.clicked.connect(self._refresh)
        row.addWidget(self.refresh_btn)

        self.remove_btn = QPushButton("Remover selecionado(s)")
        self.remove_btn.setProperty("class", "primary")
        self.remove_btn.clicked.connect(self._remove_selected)
        self.remove_btn.setEnabled(False)
        row.addWidget(self.remove_btn)

        c_l.addLayout(row)
        layout.addWidget(controls)

        # Splitter: table + details
        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(8)
        splitter.setChildrenCollapsible(False)

        list_card = QFrame()
        list_card.setProperty("class", "card")
        list_l = QVBoxLayout(list_card)
        list_l.setContentsMargins(20, 18, 20, 20)
        list_l.setSpacing(10)

        top = QHBoxLayout()
        list_title = QLabel("Certificados encontrados")
        list_title.setProperty("class", "h3")
        top.addWidget(list_title)
        top.addStretch()
        self.count_badge = StatusBadge("0 itens", "ok")
        top.addWidget(self.count_badge)
        list_l.addLayout(top)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Destino", "Nome", "Trust", "Valido ate"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.Interactive)
        hdr.setSectionResizeMode(1, QHeaderView.Stretch)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.setColumnWidth(0, 220)
        self.table.itemSelectionChanged.connect(self._on_selection)
        list_l.addWidget(self.table, 1)
        splitter.addWidget(list_card)

        detail_card = QFrame()
        detail_card.setProperty("class", "card")
        d_l = QVBoxLayout(detail_card)
        d_l.setContentsMargins(20, 18, 20, 20)
        d_l.setSpacing(10)
        d_title = QLabel("Detalhes")
        d_title.setProperty("class", "h3")
        d_l.addWidget(d_title)
        self.detail_lbl = QLabel("Selecione um certificado.")
        self.detail_lbl.setProperty("class", "body")
        self.detail_lbl.setWordWrap(True)
        self.detail_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.detail_lbl.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        d_l.addWidget(self.detail_lbl, 1)
        splitter.addWidget(detail_card)

        splitter.setSizes([720, 360])
        layout.addWidget(splitter, 1)

    def on_show(self) -> None:
        if not self._items:
            self._refresh()

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        for w in (self.refresh_btn, self.remove_btn, self.nss_password):
            w.setEnabled(not busy)
        if not busy:
            self.remove_btn.setEnabled(len(self.table.selectionModel().selectedRows()) > 0)

    def _refresh(self) -> None:
        if self._busy:
            return
        self._set_busy(True)

        def worker():
            return self.backend.service.list_installed_certificates()

        def on_success(items: list[InstalledCertificate]):
            self._populate(items)
            expired = sum(1 for i in items if i.is_expired)
            if expired:
                self.count_badge.setText(f"{len(items)} itens / {expired} expirado(s)")
                self.count_badge.set_level("warn")
            else:
                self.count_badge.setText(f"{len(items)} itens")
                self.count_badge.set_level("ok")

        def on_error(exc):
            QMessageBox.critical(self, "Falha ao listar", str(exc))

        self.run_async(worker, on_success=on_success, on_error=on_error,
                       on_finished=lambda: self._set_busy(False))

    def _populate(self, items: list[InstalledCertificate]) -> None:
        self.table.setRowCount(0)
        self._items.clear()
        for idx, item in enumerate(items):
            self.table.insertRow(idx)
            valid = (f"EXPIRADO | {item.not_after}" if item.is_expired and item.not_after
                     else "EXPIRADO" if item.is_expired else (item.not_after or "-"))
            for col, val in enumerate((item.source_label, item.display_name, item.trust_flags or "-", valid)):
                ti = QTableWidgetItem(val)
                if item.is_expired:
                    ti.setForeground(QBrush(QColor(self.palette_obj.danger)))
                self.table.setItem(idx, col, ti)
            self._items[idx] = item
        if items:
            self.table.selectRow(0)
        else:
            self.detail_lbl.setText("Nenhum certificado encontrado.")

    def _on_selection(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        self.remove_btn.setEnabled(bool(rows) and not self._busy)
        if not rows:
            self.detail_lbl.setText("Selecione um certificado.")
            return
        if len(rows) > 1:
            names = [self._items[r.row()].display_name for r in rows[:6]]
            extra = f"\n... e mais {len(rows) - 6}" if len(rows) > 6 else ""
            self.detail_lbl.setText("Selecionados:\n- " + "\n- ".join(names) + extra)
            return
        cert = self._items[rows[0].row()]
        extra = ""
        if cert.db_path is not None:
            extra = f"<br><b>Base NSS:</b> {cert.db_path}"
        elif cert.file_path is not None:
            extra = f"<br><b>Arquivo:</b> {cert.file_path}"
        self.detail_lbl.setText(
            f"<b>Destino:</b> {cert.source_label}<br>"
            f"<b>Nome:</b> {cert.display_name}<br>"
            f"<b>Status:</b> {'Expirado' if cert.is_expired else 'Valido'}<br>"
            f"<b>Assunto:</b> {cert.subject or 'desconhecido'}<br>"
            f"<b>Emissor:</b> {cert.issuer or 'desconhecido'}<br>"
            f"<b>Valido de:</b> {cert.not_before or '-'}<br>"
            f"<b>Valido ate:</b> {cert.not_after or '-'}<br>"
            f"<b>Trust flags:</b> {cert.trust_flags or '-'}<br>"
            f"<b>SHA-256:</b> {cert.sha256 or '-'}{extra}"
        )

    def _remove_selected(self) -> None:
        if self._busy:
            return
        rows = self.table.selectionModel().selectedRows()
        certs = [self._items[r.row()] for r in rows if r.row() in self._items]
        if not certs:
            return

        labels = [f"{c.display_name} ({c.source_label})" for c in certs]
        msg = "Confirma a remocao destes certificados?\n\n- " + "\n- ".join(labels[:8])
        if len(labels) > 8:
            msg += f"\n... e mais {len(labels) - 8}"
        msg += "\n\nEssa acao nao pode ser desfeita."
        if QMessageBox.question(self, "Remover certificados", msg) != QMessageBox.Yes:
            return

        nss_pwd = self.nss_password.text()
        self._set_busy(True)

        def worker():
            ok, err = [], []
            for cert in certs:
                try:
                    self.backend.service.remove_installed_certificate(cert, nss_pwd)
                    ok.append(f"{cert.display_name} ({cert.source_label})")
                except InstallerError as exc:
                    err.append(f"{cert.display_name}: {exc}")
            return ok, err

        def on_success(payload):
            ok, err = payload
            sections = []
            if ok: sections.append("Removidos:\n- " + "\n- ".join(ok))
            if err: sections.append("Erros:\n- " + "\n- ".join(err))
            m = "\n\n".join(sections) if sections else "Nada foi removido."
            (QMessageBox.warning if err else QMessageBox.information)(self, "Remocao concluida", m)
            self._refresh()

        self.run_async(worker, on_success=on_success,
                       on_error=lambda exc: QMessageBox.critical(self, "Falha", str(exc)),
                       on_finished=lambda: self._set_busy(False))
