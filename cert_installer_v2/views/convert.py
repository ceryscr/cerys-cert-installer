from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from cert_installer.conversions import (
    ConversionResult,
    der_to_pem,
    pem_to_der,
    pem_to_pfx,
    pfx_extract_certificate,
    pfx_extract_chain,
    pfx_extract_private_key,
)
from cert_installer_v2.views.base import BaseView
from cert_installer_v2.widgets.card import StatusBadge
from cert_installer_v2.widgets.drop_zone import DropZoneLineEdit


class ConvertView(BaseView):
    title = "Converter formatos"
    subtitle = "Extrai e empacota PFX, converte PEM/DER. Sem mexer no NSS dos navegadores."
    nav_key = "convert"

    def _build(self) -> None:
        self.pfx_path = DropZoneLineEdit(accept_extensions=("pfx", "p12"))
        self.pfx_password = QLineEdit(); self.pfx_password.setEchoMode(QLineEdit.Password)
        self.key_password = QLineEdit(); self.key_password.setEchoMode(QLineEdit.Password)

        self.pem_cert = DropZoneLineEdit(accept_extensions=("pem", "crt", "cer"))
        self.pem_key = DropZoneLineEdit(accept_extensions=("pem", "key"))
        self.pem_chain = DropZoneLineEdit(accept_extensions=("pem", "crt"))
        self.pfx_friendly = QLineEdit()
        self.pfx_out_password = QLineEdit(); self.pfx_out_password.setEchoMode(QLineEdit.Password)

        self.derpem_input = DropZoneLineEdit(accept_extensions=("der", "cer", "pem", "key"))
        self.derpem_kind = QComboBox(); self.derpem_kind.addItems(["x509", "key", "csr"])

        outer = QVBoxLayout(self)
        outer.setContentsMargins(32, 0, 32, 32)
        outer.setSpacing(16)

        # Status card
        status_card = QFrame(); status_card.setProperty("class", "card")
        s_l = QHBoxLayout(status_card); s_l.setContentsMargins(20, 14, 20, 14)
        sl = QLabel("Status"); sl.setProperty("class", "muted"); sl.setStyleSheet("font-size: 11px; font-weight: 600;")
        s_l.addWidget(sl)
        self.status_lbl = QLabel("Pronto."); self.status_lbl.setProperty("class", "body")
        s_l.addWidget(self.status_lbl, 1)
        self.status_badge = StatusBadge("aguardando", "ok")
        s_l.addWidget(self.status_badge)
        outer.addWidget(status_card)

        # === Extract section ===
        ex = self._section("Extrair conteudo do PFX/P12",
                           "Quebra um arquivo PKCS#12 em certificado, chave privada e cadeia. Saidas PEM.")
        ex.layout().addWidget(self._labeled("Arquivo PFX/P12", self.pfx_path,
                                            picker=lambda: self._pick_file(self.pfx_path, [("PFX/P12", "*.pfx *.p12")])))
        ex.layout().addWidget(self._labeled("Senha do PFX", self.pfx_password))
        ex.layout().addWidget(self._labeled("Senha para chave exportada (opcional)", self.key_password))
        ex_actions = QHBoxLayout()
        for text, slot, prim in (
            ("Extrair certificado (PEM)", self._extract_cert, True),
            ("Extrair chave (PEM)", self._extract_key, False),
            ("Extrair cadeia (PEM)", self._extract_chain, False),
        ):
            btn = QPushButton(text)
            if prim: btn.setProperty("class", "primary")
            btn.clicked.connect(slot)
            ex_actions.addWidget(btn)
        ex.layout().addLayout(ex_actions)
        outer.addWidget(ex)

        # === Pack section ===
        pk = self._section("Empacotar PEM + chave em novo PFX",
                           "Junta certificado, chave privada e cadeia opcional num PKCS#12 protegido por senha.")
        pk.layout().addWidget(self._labeled("Certificado PEM", self.pem_cert,
                                            picker=lambda: self._pick_file(self.pem_cert, [("PEM", "*.pem *.crt *.cer")])))
        pk.layout().addWidget(self._labeled("Chave privada PEM", self.pem_key,
                                            picker=lambda: self._pick_file(self.pem_key, [("PEM", "*.pem *.key")])))
        pk.layout().addWidget(self._labeled("Cadeia PEM (opcional)", self.pem_chain,
                                            picker=lambda: self._pick_file(self.pem_chain, [("PEM", "*.pem *.crt")])))
        pk.layout().addWidget(self._labeled("Friendly name (opcional)", self.pfx_friendly))
        pk.layout().addWidget(self._labeled("Senha do novo PFX", self.pfx_out_password))
        gen_btn = QPushButton("Gerar PFX"); gen_btn.setProperty("class", "primary"); gen_btn.clicked.connect(self._build_pfx)
        pk.layout().addWidget(gen_btn)
        outer.addWidget(pk)

        # === DER/PEM ===
        dp = self._section("Conversao DER <-> PEM",
                           "Converte X.509, chaves RSA ou CSR entre os formatos binario (DER) e base64 (PEM).")
        dp.layout().addWidget(self._labeled("Arquivo de entrada", self.derpem_input,
                                            picker=lambda: self._pick_file(self.derpem_input, [("Todos", "*.*")])))
        kind_row = QHBoxLayout()
        kind_row.addWidget(QLabel("Tipo:"))
        kind_row.addWidget(self.derpem_kind, 1)
        dp.layout().addLayout(kind_row)
        dp_actions = QHBoxLayout()
        for text, slot, prim in (("PEM → DER", self._pem_to_der, False), ("DER → PEM", self._der_to_pem, True)):
            btn = QPushButton(text)
            if prim: btn.setProperty("class", "primary")
            btn.clicked.connect(slot)
            dp_actions.addWidget(btn)
        dp.layout().addLayout(dp_actions)
        outer.addWidget(dp)

        outer.addStretch()

    def _section(self, title: str, subtitle: str) -> QFrame:
        f = QFrame(); f.setProperty("class", "card")
        v = QVBoxLayout(f); v.setContentsMargins(22, 20, 22, 22); v.setSpacing(8)
        t = QLabel(title); t.setProperty("class", "h2"); v.addWidget(t)
        s = QLabel(subtitle); s.setProperty("class", "muted"); s.setWordWrap(True); s.setStyleSheet("font-size: 12px;")
        v.addWidget(s)
        v.addSpacing(6)
        return f

    def _labeled(self, label: str, entry: QLineEdit, *, picker=None) -> QFrame:
        wrap = QFrame(); wrap.setStyleSheet("background: transparent;")
        v = QVBoxLayout(wrap); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(4)
        lbl = QLabel(label); lbl.setProperty("class", "muted")
        lbl.setStyleSheet("font-size: 11px; font-weight: 600;")
        v.addWidget(lbl)
        if picker is None:
            v.addWidget(entry)
        else:
            row = QHBoxLayout(); row.setSpacing(6)
            row.addWidget(entry, 1)
            b = QPushButton("Escolher"); b.clicked.connect(picker)
            row.addWidget(b)
            v.addLayout(row)
        return wrap

    def _pick_file(self, entry: QLineEdit, filetypes: list) -> None:
        filter_str = ";;".join([f"{name} ({pattern})" for name, pattern in filetypes])
        path, _ = QFileDialog.getOpenFileName(self, "Escolha arquivo", str(Path.home()), filter_str)
        if path: entry.setText(path)

    def _ask_save(self, default_name: str, filetypes: list) -> Path | None:
        filter_str = ";;".join([f"{name} ({pattern})" for name, pattern in filetypes])
        path, _ = QFileDialog.getSaveFileName(self, "Salvar como", str(Path.home() / default_name), filter_str)
        return Path(path) if path else None

    def _set_status(self, msg: str, level: str = "ok") -> None:
        self.status_lbl.setText(msg)
        self.status_badge.setText({"ok": "ok", "warn": "atencao", "danger": "falhou"}.get(level, "ok"))
        self.status_badge.set_level(level)

    def _run(self, worker, label: str) -> None:
        self._set_status("Executando...", "warn")
        def on_success(result: ConversionResult):
            out = result.output_paths[0]
            extra = " (legacy)" if result.used_legacy else ""
            self._set_status(f"{label}: {out}{extra}", "ok")
            QMessageBox.information(self, "Conversao concluida", f"{label}\n\n{out}")
        def on_error(exc):
            self._set_status(f"Falha: {exc}", "danger")
            QMessageBox.critical(self, "Falha na conversao", str(exc))
        self.run_async(worker, on_success=on_success, on_error=on_error)

    def _validate_pfx_inputs(self):
        raw = self.pfx_path.text().strip()
        if not raw:
            raise ValueError("Escolha um arquivo PFX.")
        p = Path(raw).expanduser()
        if not p.exists():
            raise ValueError(f"Arquivo nao encontrado: {p}")
        return p, self.pfx_password.text()

    def _extract_cert(self) -> None:
        try:
            pfx, pwd = self._validate_pfx_inputs()
        except ValueError as exc:
            QMessageBox.critical(self, "Entrada invalida", str(exc)); return
        out = self._ask_save(pfx.stem + ".cert.pem", [("PEM", "*.pem"), ("CRT", "*.crt")])
        if not out: return
        self._run(lambda: pfx_extract_certificate(pfx, pwd, out), "Certificado extraido")

    def _extract_key(self) -> None:
        try:
            pfx, pwd = self._validate_pfx_inputs()
        except ValueError as exc:
            QMessageBox.critical(self, "Entrada invalida", str(exc)); return
        out = self._ask_save(pfx.stem + ".key.pem", [("PEM", "*.pem"), ("KEY", "*.key")])
        if not out: return
        key_pwd = self.key_password.text() or None
        self._run(lambda: pfx_extract_private_key(pfx, pwd, out, encrypt_with=key_pwd), "Chave privada extraida")

    def _extract_chain(self) -> None:
        try:
            pfx, pwd = self._validate_pfx_inputs()
        except ValueError as exc:
            QMessageBox.critical(self, "Entrada invalida", str(exc)); return
        out = self._ask_save(pfx.stem + ".chain.pem", [("PEM", "*.pem")])
        if not out: return
        self._run(lambda: pfx_extract_chain(pfx, pwd, out), "Cadeia CA extraida")

    def _build_pfx(self) -> None:
        cert_raw = self.pem_cert.text().strip()
        key_raw = self.pem_key.text().strip()
        chain_raw = self.pem_chain.text().strip()
        pwd = self.pfx_out_password.text()
        if not cert_raw or not key_raw:
            QMessageBox.critical(self, "Entrada invalida", "Certificado e chave sao obrigatorios."); return
        if not pwd:
            QMessageBox.critical(self, "Entrada invalida", "Defina uma senha para o novo PFX."); return
        cert = Path(cert_raw).expanduser()
        key = Path(key_raw).expanduser()
        chain = Path(chain_raw).expanduser() if chain_raw else None
        out = self._ask_save(cert.stem + ".pfx", [("PFX/P12", "*.pfx *.p12")])
        if not out: return
        self._run(
            lambda: pem_to_pfx(cert, key, out, pfx_password=pwd, chain_pem=chain,
                               friendly_name=(self.pfx_friendly.text().strip() or None),
                               key_password=self.key_password.text() or None),
            "PFX gerado",
        )

    def _pem_to_der(self) -> None:
        raw = self.derpem_input.text().strip()
        if not raw:
            QMessageBox.critical(self, "Entrada invalida", "Escolha arquivo PEM."); return
        path = Path(raw).expanduser()
        out = self._ask_save(path.stem + ".der", [("DER", "*.der *.cer")])
        if not out: return
        kind = self.derpem_kind.currentText()
        self._run(lambda: pem_to_der(path, out, kind=kind), "PEM -> DER")

    def _der_to_pem(self) -> None:
        raw = self.derpem_input.text().strip()
        if not raw:
            QMessageBox.critical(self, "Entrada invalida", "Escolha arquivo DER."); return
        path = Path(raw).expanduser()
        out = self._ask_save(path.stem + ".pem", [("PEM", "*.pem")])
        if not out: return
        kind = self.derpem_kind.currentText()
        self._run(lambda: der_to_pem(path, out, kind=kind), "DER -> PEM")
