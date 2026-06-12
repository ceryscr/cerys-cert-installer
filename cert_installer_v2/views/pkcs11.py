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

from cert_installer.pkcs11 import (
    Pkcs11Library,
    Pkcs11Module,
    detect_libraries,
    list_registered_modules,
    register_module,
    unregister_module,
)
from cert_installer_v2.views.base import BaseView
from cert_installer_v2.widgets.card import StatusBadge


class Pkcs11View(BaseView):
    title = "Smartcard / PKCS#11"
    subtitle = "Detecta bibliotecas PKCS#11 e registra nos navegadores via NSS."
    nav_key = "pkcs11"

    def _build(self) -> None:
        self.module_name = QLineEdit("Cerys PKCS#11")
        self.lib_path = QLineEdit()
        self.target_combo = QComboBox()
        self._targets: list[tuple[str, Path]] = []
        self._libs: list[Pkcs11Library] = []

        outer = QVBoxLayout(self)
        outer.setContentsMargins(32, 0, 32, 32)
        outer.setSpacing(16)

        status_card = QFrame(); status_card.setProperty("class", "card")
        sc = QHBoxLayout(status_card); sc.setContentsMargins(20, 14, 20, 14)
        sc.addWidget(self._small_muted("Status"))
        self.status_lbl = QLabel("Clique em 'Detectar' para escanear."); self.status_lbl.setProperty("class", "body")
        sc.addWidget(self.status_lbl, 1)
        self.status_badge = StatusBadge("aguardando", "ok")
        sc.addWidget(self.status_badge)
        outer.addWidget(status_card)

        splitter = QSplitter(Qt.Horizontal); splitter.setHandleWidth(8); splitter.setChildrenCollapsible(False)

        # Libs side
        libs_card = QFrame(); libs_card.setProperty("class", "card")
        lv = QVBoxLayout(libs_card); lv.setContentsMargins(22, 20, 22, 22); lv.setSpacing(10)
        t1 = QLabel("Bibliotecas PKCS#11 conhecidas"); t1.setProperty("class", "h2"); lv.addWidget(t1)
        h1 = QLabel("OpenSC, SafeNet, SafeSign, Watchdata, Gemalto, Coolkey e outros caminhos comuns.")
        h1.setProperty("class", "muted"); h1.setStyleSheet("font-size: 12px;"); h1.setWordWrap(True); lv.addWidget(h1)

        self.libs_table = QTableWidget(0, 3)
        self.libs_table.setHorizontalHeaderLabels(["Status", "Fornecedor", "Caminho"])
        self.libs_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.libs_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.libs_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.libs_table.verticalHeader().setVisible(False)
        self.libs_table.setShowGrid(False)
        self.libs_table.setAlternatingRowColors(True)
        hdr = self.libs_table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.Interactive)
        hdr.setSectionResizeMode(2, QHeaderView.Stretch)
        self.libs_table.setColumnWidth(1, 200)
        self.libs_table.itemSelectionChanged.connect(self._on_lib_selected)
        lv.addWidget(self.libs_table, 1)

        lr = QHBoxLayout()
        scan_btn = QPushButton("Detectar bibliotecas"); scan_btn.setProperty("class", "primary"); scan_btn.clicked.connect(self._scan)
        lr.addWidget(scan_btn)
        manual_btn = QPushButton("Escolher .so manualmente"); manual_btn.clicked.connect(self._pick_lib)
        lr.addWidget(manual_btn)
        lv.addLayout(lr)
        splitter.addWidget(libs_card)

        # Register side
        reg_card = QFrame(); reg_card.setProperty("class", "card")
        rv = QVBoxLayout(reg_card); rv.setContentsMargins(22, 20, 22, 22); rv.setSpacing(10)
        t2 = QLabel("Registrar no NSS"); t2.setProperty("class", "h2"); rv.addWidget(t2)
        h2 = QLabel("Selecione o destino NSS (Chromium compartilhado ou perfil Firefox) e o modulo.")
        h2.setProperty("class", "muted"); h2.setStyleSheet("font-size: 12px;"); h2.setWordWrap(True); rv.addWidget(h2)

        rv.addWidget(self._labeled("Destino NSS", self.target_combo))
        rv.addWidget(self._labeled("Nome do modulo", self.module_name))
        rv.addWidget(self._labeled("Caminho da biblioteca PKCS#11", self.lib_path))

        ra = QHBoxLayout()
        reg_btn = QPushButton("Registrar"); reg_btn.setProperty("class", "primary"); reg_btn.clicked.connect(self._register)
        ra.addWidget(reg_btn)
        unreg_btn = QPushButton("Remover modulo"); unreg_btn.setProperty("class", "danger"); unreg_btn.clicked.connect(self._unregister)
        ra.addWidget(unreg_btn)
        rv.addLayout(ra)
        rv.addSpacing(6)

        sep = QFrame(); sep.setProperty("class", "separator"); rv.addWidget(sep)

        t3 = QLabel("Modulos registrados"); t3.setProperty("class", "h3"); rv.addWidget(t3)
        self.modules_table = QTableWidget(0, 2)
        self.modules_table.setHorizontalHeaderLabels(["Nome", "Biblioteca"])
        self.modules_table.verticalHeader().setVisible(False)
        self.modules_table.setShowGrid(False)
        self.modules_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.modules_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.modules_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Interactive)
        self.modules_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.modules_table.setColumnWidth(0, 180)
        rv.addWidget(self.modules_table, 1)

        reload_btn = QPushButton("Recarregar lista"); reload_btn.clicked.connect(self._refresh_modules)
        rv.addWidget(reload_btn, 0, Qt.AlignRight)
        splitter.addWidget(reg_card)

        splitter.setSizes([560, 560])
        outer.addWidget(splitter, 1)

    def _labeled(self, label: str, w) -> QFrame:
        wrap = QFrame(); wrap.setStyleSheet("background: transparent;")
        v = QVBoxLayout(wrap); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(4)
        l = QLabel(label); l.setProperty("class", "muted"); l.setStyleSheet("font-size: 11px; font-weight: 600;")
        v.addWidget(l); v.addWidget(w)
        return wrap

    def _small_muted(self, text: str) -> QLabel:
        l = QLabel(text); l.setProperty("class", "muted"); l.setStyleSheet("font-size: 11px; font-weight: 600;")
        return l

    def on_show(self) -> None:
        self._refresh_targets()
        if not self._libs:
            self._scan()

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
        for label, _ in targets:
            self.target_combo.addItem(label)

    def _selected_target(self) -> Path:
        idx = self.target_combo.currentIndex()
        if idx < 0 or idx >= len(self._targets):
            raise ValueError("Selecione um destino NSS valido.")
        return self._targets[idx][1]

    def _scan(self) -> None:
        self.status_lbl.setText("Procurando bibliotecas...")
        self.status_badge.set_level("warn"); self.status_badge.setText("scaneando")

        def worker():
            return detect_libraries()

        def on_success(libs: list[Pkcs11Library]):
            self._libs = libs
            self.libs_table.setRowCount(0)
            found = 0
            for idx, lib in enumerate(libs):
                self.libs_table.insertRow(idx)
                status = "encontrado" if lib.found else "ausente"
                ti0 = QTableWidgetItem(status)
                if lib.found:
                    ti0.setForeground(QtBrush(self.palette_obj.success))
                else:
                    ti0.setForeground(QtBrush(self.palette_obj.text_muted))
                self.libs_table.setItem(idx, 0, ti0)
                self.libs_table.setItem(idx, 1, QTableWidgetItem(lib.label))
                self.libs_table.setItem(idx, 2, QTableWidgetItem(str(lib.path)))
                if lib.found:
                    found += 1
            self.status_lbl.setText(f"Scan concluido: {found}/{len(libs)} bibliotecas encontradas.")
            self.status_badge.setText("ok" if found else "nenhuma"); self.status_badge.set_level("ok" if found else "warn")
            self._refresh_modules()

        def on_error(exc):
            self.status_lbl.setText(f"Erro: {exc}")
            self.status_badge.setText("falhou"); self.status_badge.set_level("danger")

        self.run_async(worker, on_success=on_success, on_error=on_error)

    def _on_lib_selected(self) -> None:
        rows = self.libs_table.selectionModel().selectedRows()
        if not rows:
            return
        lib = self._libs[rows[0].row()]
        self.lib_path.setText(str(lib.path))
        self.module_name.setText(lib.label)
        if not lib.found:
            QMessageBox.warning(self, "Biblioteca ausente",
                                f"{lib.label} nao foi encontrada em {lib.path}. "
                                "Instale o pacote correspondente ou aponte para outro caminho.")

    def _pick_lib(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Escolha biblioteca PKCS#11",
            "/usr/lib",
            "Bibliotecas (*.so *.so.* *.dll);;Todos (*)",
        )
        if path:
            self.lib_path.setText(path)

    def _register(self) -> None:
        try:
            db = self._selected_target()
        except ValueError as exc:
            QMessageBox.critical(self, "Entrada invalida", str(exc)); return
        name = self.module_name.text().strip()
        lib_raw = self.lib_path.text().strip()
        if not name or not lib_raw:
            QMessageBox.critical(self, "Entrada invalida", "Defina nome e caminho da biblioteca."); return
        lib = Path(lib_raw).expanduser()

        self.status_lbl.setText(f"Registrando '{name}'..."); self.status_badge.set_level("warn"); self.status_badge.setText("registrando")
        def worker(): register_module(db, name, lib)
        def on_success(_):
            self.status_lbl.setText(f"Modulo '{name}' registrado em {db}.")
            self.status_badge.setText("registrado"); self.status_badge.set_level("ok")
            QMessageBox.information(self, "Modulo registrado", f"'{name}' agora esta disponivel em {db}.")
            self._refresh_modules()
        def on_error(exc):
            self.status_lbl.setText(f"Falha: {exc}"); self.status_badge.setText("falhou"); self.status_badge.set_level("danger")
            QMessageBox.critical(self, "Falha no registro", str(exc))
        self.run_async(worker, on_success=on_success, on_error=on_error)

    def _unregister(self) -> None:
        try:
            db = self._selected_target()
        except ValueError as exc:
            QMessageBox.critical(self, "Entrada invalida", str(exc)); return
        name = self.module_name.text().strip()
        if not name:
            QMessageBox.critical(self, "Entrada invalida", "Defina o nome do modulo."); return
        if QMessageBox.question(self, "Remover modulo", f"Remover '{name}' do NSS em {db}?") != QMessageBox.Yes:
            return
        def worker(): unregister_module(db, name)
        def on_success(_):
            self.status_lbl.setText(f"Modulo '{name}' removido."); self.status_badge.setText("removido"); self.status_badge.set_level("ok")
            QMessageBox.information(self, "Modulo removido", f"'{name}' nao esta mais registrado em {db}.")
            self._refresh_modules()
        def on_error(exc):
            self.status_lbl.setText(f"Falha: {exc}"); self.status_badge.setText("falhou"); self.status_badge.set_level("danger")
            QMessageBox.critical(self, "Falha", str(exc))
        self.run_async(worker, on_success=on_success, on_error=on_error)

    def _refresh_modules(self) -> None:
        try:
            db = self._selected_target()
        except ValueError:
            return
        self.modules_table.setRowCount(0)
        def worker(): return list_registered_modules(db)
        def on_success(modules: list[Pkcs11Module]):
            for idx, m in enumerate(modules):
                self.modules_table.insertRow(idx)
                self.modules_table.setItem(idx, 0, QTableWidgetItem(m.name))
                self.modules_table.setItem(idx, 1, QTableWidgetItem(m.library or "(builtin)"))
        def on_error(exc):
            self.status_lbl.setText(f"Nao consegui listar modulos: {exc}")
        self.run_async(worker, on_success=on_success, on_error=on_error)


# Helper helper
def QtBrush(color: str):
    from PySide6.QtGui import QBrush, QColor
    return QBrush(QColor(color))
