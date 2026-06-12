from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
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

from cert_installer.backup import (
    BackupResult,
    ExportResult,
    backup_nss_db,
    export_certificate_to_pfx,
    restore_nss_db,
)
from cert_installer.core import InstalledCertificate
from cert_installer_v2.views.base import BaseView
from cert_installer_v2.widgets.card import StatusBadge


class BackupView(BaseView):
    title = "Backup e exportacao"
    subtitle = "Backup .tar.gz das bases NSS, restauracao e exportacao de certificados para PFX."
    nav_key = "backup"

    def _build(self) -> None:
        self.target_combo = QComboBox()
        self._targets: list[tuple[str, Path]] = []
        self.backup_dir = QLineEdit(str(Path.home() / "backups-cerys"))
        self.restore_path = QLineEdit()
        self.pfx_password = QLineEdit(); self.pfx_password.setEchoMode(QLineEdit.Password)
        self.nss_password = QLineEdit(); self.nss_password.setEchoMode(QLineEdit.Password)
        self._items: dict[int, InstalledCertificate] = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(32, 0, 32, 32)
        outer.setSpacing(16)

        status_card = QFrame(); status_card.setProperty("class", "card")
        sc = QHBoxLayout(status_card); sc.setContentsMargins(20, 14, 20, 14)
        sl = QLabel("Status"); sl.setProperty("class", "muted"); sl.setStyleSheet("font-size: 11px; font-weight: 600;")
        sc.addWidget(sl)
        self.status_lbl = QLabel("Pronto."); self.status_lbl.setProperty("class", "body")
        sc.addWidget(self.status_lbl, 1)
        self.status_badge = StatusBadge("aguardando", "ok")
        sc.addWidget(self.status_badge)
        outer.addWidget(status_card)

        splitter = QSplitter(Qt.Horizontal); splitter.setHandleWidth(8); splitter.setChildrenCollapsible(False)

        # === Backup card ===
        bk_card = QFrame(); bk_card.setProperty("class", "card")
        bv = QVBoxLayout(bk_card); bv.setContentsMargins(22, 20, 22, 22); bv.setSpacing(10)
        bt = QLabel("Backup das bases NSS"); bt.setProperty("class", "h2"); bv.addWidget(bt)
        bh = QLabel("Selecione um destino e gere um .tar.gz da base NSS.")
        bh.setProperty("class", "muted"); bh.setStyleSheet("font-size: 12px;"); bh.setWordWrap(True); bv.addWidget(bh)

        bv.addWidget(self._labeled("Destino NSS", self.target_combo))
        out_row = QHBoxLayout(); out_row.setSpacing(6)
        out_row.addWidget(self._labeled("Pasta de saida", self.backup_dir), 1)
        out_btn = QPushButton("Escolher"); out_btn.clicked.connect(self._pick_backup_dir)
        out_row.addWidget(out_btn, 0, Qt.AlignBottom)
        bv.addLayout(out_row)
        gen_btn = QPushButton("Gerar backup .tar.gz"); gen_btn.setProperty("class", "primary"); gen_btn.clicked.connect(self._do_backup)
        bv.addWidget(gen_btn)

        bv.addSpacing(8)
        sep = QFrame(); sep.setProperty("class", "separator"); bv.addWidget(sep)

        rt = QLabel("Restaurar de .tar.gz"); rt.setProperty("class", "h3"); bv.addWidget(rt)
        rh = QLabel("Sobrescreve apenas arquivos contidos no .tar.gz no destino selecionado.")
        rh.setProperty("class", "muted"); rh.setStyleSheet("font-size: 12px;"); rh.setWordWrap(True); bv.addWidget(rh)

        r_row = QHBoxLayout(); r_row.setSpacing(6)
        r_row.addWidget(self._labeled("Arquivo .tar.gz", self.restore_path), 1)
        r_btn = QPushButton("Escolher"); r_btn.clicked.connect(self._pick_restore)
        r_row.addWidget(r_btn, 0, Qt.AlignBottom)
        bv.addLayout(r_row)
        rst_btn = QPushButton("Restaurar no destino"); rst_btn.clicked.connect(self._do_restore)
        bv.addWidget(rst_btn)
        bv.addStretch()
        splitter.addWidget(bk_card)

        # === Export card ===
        ex_card = QFrame(); ex_card.setProperty("class", "card")
        ev = QVBoxLayout(ex_card); ev.setContentsMargins(22, 20, 22, 22); ev.setSpacing(10)
        et = QLabel("Exportar certificado para PFX"); et.setProperty("class", "h2"); ev.addWidget(et)
        eh = QLabel("Selecione um certificado e exporte em PKCS#12 protegido por senha (precisa ter chave privada).")
        eh.setProperty("class", "muted"); eh.setStyleSheet("font-size: 12px;"); eh.setWordWrap(True); ev.addWidget(eh)

        rl_btn = QPushButton("Atualizar lista"); rl_btn.clicked.connect(self._refresh_certs)
        ev.addWidget(rl_btn)

        self.cert_table = QTableWidget(0, 3)
        self.cert_table.setHorizontalHeaderLabels(["Destino", "Nome", "Valido ate"])
        self.cert_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.cert_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.cert_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.cert_table.verticalHeader().setVisible(False)
        self.cert_table.setShowGrid(False)
        self.cert_table.setAlternatingRowColors(True)
        hh = self.cert_table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Interactive); hh.setSectionResizeMode(1, QHeaderView.Stretch); hh.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.cert_table.setColumnWidth(0, 180)
        ev.addWidget(self.cert_table, 1)

        pw_row = QHBoxLayout()
        pw_row.addWidget(self._labeled("Senha do PFX", self.pfx_password), 1)
        pw_row.addWidget(self._labeled("Senha NSS (se houver)", self.nss_password), 1)
        ev.addLayout(pw_row)
        ex_btn = QPushButton("Exportar selecionado"); ex_btn.setProperty("class", "primary"); ex_btn.clicked.connect(self._do_export)
        ev.addWidget(ex_btn)
        splitter.addWidget(ex_card)

        splitter.setSizes([560, 560])
        outer.addWidget(splitter, 1)

    def _labeled(self, label: str, w) -> QFrame:
        wrap = QFrame(); wrap.setStyleSheet("background: transparent;")
        v = QVBoxLayout(wrap); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(4)
        l = QLabel(label); l.setProperty("class", "muted"); l.setStyleSheet("font-size: 11px; font-weight: 600;")
        v.addWidget(l); v.addWidget(w)
        return wrap

    def on_show(self) -> None:
        self._refresh_targets()
        if not self._items:
            self._refresh_certs()

    def _refresh_targets(self) -> None:
        env = self.backend.service.describe_environment() if hasattr(self.backend, "service") else None
        targets: list[tuple[str, Path]] = []
        if env is not None and env.chromium_db_path is not None:
            targets.append(("Chromium compartilhado", env.chromium_db_path))
        if env is not None:
            for p in env.firefox_profiles:
                targets.append((f"Firefox - {p.name}", p.path))
        self._targets = targets
        self.target_combo.clear()
        for lbl, _ in targets:
            self.target_combo.addItem(lbl)

    def _selected_target(self) -> tuple[str, Path]:
        idx = self.target_combo.currentIndex()
        if idx < 0 or idx >= len(self._targets):
            raise ValueError("Selecione um destino NSS valido.")
        return self._targets[idx]

    def _pick_backup_dir(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Pasta de saida", self.backup_dir.text())
        if d: self.backup_dir.setText(d)

    def _pick_restore(self) -> None:
        f, _ = QFileDialog.getOpenFileName(self, "Backup tar.gz", str(Path.home()),
                                            "Backups (*.tar.gz *.tgz);;Todos (*)")
        if f: self.restore_path.setText(f)

    def _set_status(self, msg: str, level: str = "ok") -> None:
        self.status_lbl.setText(msg)
        self.status_badge.setText({"ok": "ok", "warn": "atencao", "danger": "falhou"}.get(level, "ok"))
        self.status_badge.set_level(level)

    def _do_backup(self) -> None:
        try:
            label, db = self._selected_target()
        except ValueError as exc:
            QMessageBox.critical(self, "Entrada invalida", str(exc)); return
        out_dir = Path(self.backup_dir.text()).expanduser()
        self._set_status(f"Gerando backup de {label}...", "warn")
        def worker(): return backup_nss_db(db, out_dir, label=label.replace(" ", "_"))
        def on_success(r: BackupResult):
            self._set_status(f"Backup gerado: {r.archive_path}", "ok")
            QMessageBox.information(self, "Backup concluido",
                                    f"Arquivo: {r.archive_path}\nIncluidos: {len(r.included_files)}")
        def on_error(exc):
            self._set_status(f"Falha: {exc}", "danger")
            QMessageBox.critical(self, "Falha no backup", str(exc))
        self.run_async(worker, on_success=on_success, on_error=on_error)

    def _do_restore(self) -> None:
        try:
            label, db = self._selected_target()
        except ValueError as exc:
            QMessageBox.critical(self, "Entrada invalida", str(exc)); return
        raw = self.restore_path.text().strip()
        if not raw:
            QMessageBox.critical(self, "Entrada invalida", "Escolha um .tar.gz."); return
        archive = Path(raw).expanduser()
        if QMessageBox.question(self, "Confirmar",
                                f"Restaurar {archive.name} em {db}?\nArquivos com o mesmo nome serao sobrescritos.") != QMessageBox.Yes:
            return
        self._set_status(f"Restaurando em {db}...", "warn")
        def worker(): restore_nss_db(archive, db)
        def on_success(_):
            self._set_status(f"Restauracao concluida em {db}.", "ok")
            QMessageBox.information(self, "Restauracao concluida", f"Os arquivos foram extraidos em {db}.")
        def on_error(exc):
            self._set_status(f"Falha: {exc}", "danger")
            QMessageBox.critical(self, "Falha na restauracao", str(exc))
        self.run_async(worker, on_success=on_success, on_error=on_error)

    def _refresh_certs(self) -> None:
        self.cert_table.setRowCount(0); self._items.clear()
        def worker(): return self.backend.service.list_installed_certificates()
        def on_success(items: list[InstalledCertificate]):
            row = 0
            for src_idx, item in enumerate(items):
                if item.source_kind != "nss":
                    continue
                self.cert_table.insertRow(row)
                self.cert_table.setItem(row, 0, QTableWidgetItem(item.source_label))
                self.cert_table.setItem(row, 1, QTableWidgetItem(item.display_name))
                self.cert_table.setItem(row, 2, QTableWidgetItem(item.not_after or "-"))
                self._items[row] = item
                row += 1
            self._set_status(f"{row} certificado(s) exportavel(is).", "ok")
        def on_error(exc):
            self._set_status(f"Erro: {exc}", "danger")
        self.run_async(worker, on_success=on_success, on_error=on_error)

    def _do_export(self) -> None:
        rows = self.cert_table.selectionModel().selectedRows()
        if not rows:
            QMessageBox.information(self, "Nada selecionado", "Selecione um certificado."); return
        cert = self._items.get(rows[0].row())
        if cert is None or cert.db_path is None:
            QMessageBox.critical(self, "Selecao invalida", "Sem base NSS associada."); return
        pfx_pwd = self.pfx_password.text()
        if not pfx_pwd:
            QMessageBox.critical(self, "Entrada invalida", "Defina senha para o PFX."); return
        out, _ = QFileDialog.getSaveFileName(self, "Salvar PFX",
                                              str(Path.home() / f"{cert.display_name}.pfx"),
                                              "PFX (*.pfx)")
        if not out: return
        out_path = Path(out)
        nss_pwd = self.nss_password.text()
        self._set_status(f"Exportando {cert.display_name}...", "warn")
        def worker():
            return export_certificate_to_pfx(cert.db_path, cert.display_name, out_path,
                                              pfx_password=pfx_pwd, nss_password=nss_pwd)
        def on_success(r: ExportResult):
            self._set_status(f"PFX exportado: {r.output_path}", "ok")
            QMessageBox.information(self, "Exportacao concluida", f"Arquivo: {r.output_path}")
        def on_error(exc):
            self._set_status(f"Falha: {exc}", "danger")
            QMessageBox.critical(self, "Falha na exportacao", str(exc))
        self.run_async(worker, on_success=on_success, on_error=on_error)
