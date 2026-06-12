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
    QSpinBox,
    QSplitter,
    QVBoxLayout,
)

from cert_installer.csr import (
    GenerationResult,
    KeyOptions,
    SubjectInfo,
    generate_csr,
    generate_self_signed,
)
from cert_installer_v2.views.base import BaseView
from cert_installer_v2.widgets.card import StatusBadge


class GenerateView(BaseView):
    title = "Gerar CSR / auto-assinado"
    subtitle = "Cria chave privada, CSR ou certificado auto-assinado com SAN/DNS opcional."
    nav_key = "generate"

    def _build(self) -> None:
        self.cn = QLineEdit(); self.cn.setPlaceholderText("ex: app.minhaempresa.com.br")
        self.org = QLineEdit()
        self.ou = QLineEdit()
        self.country = QLineEdit("BR"); self.country.setMaxLength(2)
        self.state = QLineEdit()
        self.locality = QLineEdit()
        self.email = QLineEdit()
        self.san = QLineEdit(); self.san.setPlaceholderText("DNS, IPs ou emails separados por virgula")
        self.algorithm = QComboBox(); self.algorithm.addItems(["RSA", "EC"])
        self.rsa_bits = QComboBox(); self.rsa_bits.addItems(["2048", "3072", "4096"])
        self.ec_curve = QComboBox(); self.ec_curve.addItems(["prime256v1", "secp384r1", "secp521r1"])
        self.key_password = QLineEdit(); self.key_password.setEchoMode(QLineEdit.Password)
        self.valid_days = QSpinBox(); self.valid_days.setMinimum(1); self.valid_days.setMaximum(36500); self.valid_days.setValue(365)
        self.output_dir = QLineEdit(str(Path.home() / "certificados-gerados"))

        outer = QVBoxLayout(self)
        outer.setContentsMargins(32, 0, 32, 32)
        outer.setSpacing(16)

        status_card = QFrame(); status_card.setProperty("class", "card")
        sc_l = QHBoxLayout(status_card); sc_l.setContentsMargins(20, 14, 20, 14)
        sl = QLabel("Status"); sl.setProperty("class", "muted"); sl.setStyleSheet("font-size: 11px; font-weight: 600;")
        sc_l.addWidget(sl)
        self.status_lbl = QLabel("Pronto."); self.status_lbl.setProperty("class", "body")
        sc_l.addWidget(self.status_lbl, 1)
        self.status_badge = StatusBadge("aguardando", "ok")
        sc_l.addWidget(self.status_badge)
        outer.addWidget(status_card)

        splitter = QSplitter(Qt.Horizontal); splitter.setHandleWidth(8); splitter.setChildrenCollapsible(False)

        subj_card = QFrame(); subj_card.setProperty("class", "card")
        sv = QVBoxLayout(subj_card); sv.setContentsMargins(22, 20, 22, 22); sv.setSpacing(10)
        st = QLabel("Identidade"); st.setProperty("class", "h2"); sv.addWidget(st)
        hint = QLabel("Common Name (CN) e obrigatorio. Demais campos sao opcionais.")
        hint.setProperty("class", "muted"); hint.setStyleSheet("font-size: 12px;"); hint.setWordWrap(True)
        sv.addWidget(hint)
        sv.addWidget(self._labeled("Common Name (CN)", self.cn))
        sv.addWidget(self._labeled("Organizacao (O)", self.org))
        sv.addWidget(self._labeled("Unidade (OU)", self.ou))
        row = QHBoxLayout()
        row.addWidget(self._labeled("Pais (C)", self.country), 1)
        row.addWidget(self._labeled("Estado (ST)", self.state), 2)
        sv.addLayout(row)
        sv.addWidget(self._labeled("Cidade (L)", self.locality))
        sv.addWidget(self._labeled("Email", self.email))
        sv.addWidget(self._labeled("SAN", self.san))
        sv.addStretch()
        splitter.addWidget(subj_card)

        opt_card = QFrame(); opt_card.setProperty("class", "card")
        ov = QVBoxLayout(opt_card); ov.setContentsMargins(22, 20, 22, 22); ov.setSpacing(10)
        ot = QLabel("Chave e saida"); ot.setProperty("class", "h2"); ov.addWidget(ot)
        hint2 = QLabel("Algoritmo, tamanho/curva e pasta de destino dos arquivos gerados.")
        hint2.setProperty("class", "muted"); hint2.setStyleSheet("font-size: 12px;"); hint2.setWordWrap(True)
        ov.addWidget(hint2)
        ov.addWidget(self._labeled("Algoritmo", self.algorithm))
        ov.addWidget(self._labeled("Tamanho RSA (bits)", self.rsa_bits))
        ov.addWidget(self._labeled("Curva EC", self.ec_curve))
        ov.addWidget(self._labeled("Senha da chave (opcional)", self.key_password))
        ov.addWidget(self._labeled("Validade do auto-assinado (dias)", self.valid_days))

        out_row = QHBoxLayout(); out_row.setSpacing(6)
        out_row.addWidget(self._labeled("Pasta de saida", self.output_dir), 1)
        out_btn = QPushButton("Escolher"); out_btn.clicked.connect(self._pick_output)
        out_row.addWidget(out_btn, 0, Qt.AlignBottom)
        ov.addLayout(out_row)

        actions = QHBoxLayout()
        csr_btn = QPushButton("Gerar CSR + chave"); csr_btn.setProperty("class", "primary"); csr_btn.clicked.connect(self._gen_csr)
        actions.addWidget(csr_btn)
        ss_btn = QPushButton("Gerar auto-assinado"); ss_btn.clicked.connect(self._gen_self_signed)
        actions.addWidget(ss_btn)
        ov.addLayout(actions)
        ov.addStretch()
        splitter.addWidget(opt_card)

        splitter.setSizes([560, 560])
        outer.addWidget(splitter, 1)

    def _labeled(self, label: str, entry) -> QFrame:
        wrap = QFrame(); wrap.setStyleSheet("background: transparent;")
        v = QVBoxLayout(wrap); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(4)
        l = QLabel(label); l.setProperty("class", "muted"); l.setStyleSheet("font-size: 11px; font-weight: 600;")
        v.addWidget(l); v.addWidget(entry)
        return wrap

    def _pick_output(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Pasta de saida", self.output_dir.text())
        if d: self.output_dir.setText(d)

    def _collect_subject(self) -> SubjectInfo:
        cn = self.cn.text().strip()
        if not cn:
            raise ValueError("Common Name (CN) e obrigatorio.")
        return SubjectInfo(
            common_name=cn,
            organization=self.org.text().strip(),
            organizational_unit=self.ou.text().strip(),
            country=(self.country.text().strip()[:2].upper() or "BR"),
            state=self.state.text().strip(),
            locality=self.locality.text().strip(),
            email=self.email.text().strip(),
        )

    def _collect_options(self) -> KeyOptions:
        try:
            bits = int(self.rsa_bits.currentText())
        except ValueError:
            bits = 2048
        return KeyOptions(
            algorithm=self.algorithm.currentText(),
            rsa_bits=bits,
            ec_curve=self.ec_curve.currentText(),
            key_password=self.key_password.text(),
        )

    def _collect_sans(self) -> list[str]:
        raw = self.san.text().strip()
        return [s.strip() for s in raw.split(",") if s.strip()] if raw else []

    def _output(self) -> Path:
        raw = self.output_dir.text().strip()
        if not raw:
            raise ValueError("Defina a pasta de saida.")
        return Path(raw).expanduser()

    def _set_status(self, msg: str, level: str = "ok") -> None:
        self.status_lbl.setText(msg)
        self.status_badge.setText({"ok": "ok", "warn": "atencao", "danger": "falhou"}.get(level, "ok"))
        self.status_badge.set_level(level)

    def _gen_csr(self) -> None:
        try:
            subject = self._collect_subject(); out_dir = self._output()
        except ValueError as exc:
            QMessageBox.critical(self, "Entrada invalida", str(exc)); return
        opts = self._collect_options(); sans = self._collect_sans()
        self._set_status("Gerando chave e CSR...", "warn")
        def worker():
            return generate_csr(out_dir, subject, options=opts, subject_alt_names=sans)
        def on_success(res: GenerationResult):
            self._set_status(f"CSR gerado em {res.csr_path}", "ok")
            QMessageBox.information(self, "CSR pronto", f"Chave: {res.key_path}\nCSR: {res.csr_path}")
        def on_error(exc):
            self._set_status(f"Falha: {exc}", "danger")
            QMessageBox.critical(self, "Falha ao gerar CSR", str(exc))
        self.run_async(worker, on_success=on_success, on_error=on_error)

    def _gen_self_signed(self) -> None:
        try:
            subject = self._collect_subject(); out_dir = self._output()
        except ValueError as exc:
            QMessageBox.critical(self, "Entrada invalida", str(exc)); return
        opts = self._collect_options(); sans = self._collect_sans()
        days = self.valid_days.value()
        self._set_status("Gerando auto-assinado...", "warn")
        def worker():
            return generate_self_signed(out_dir, subject, options=opts, subject_alt_names=sans, valid_days=days)
        def on_success(res: GenerationResult):
            self._set_status(f"Auto-assinado: {res.cert_path}", "ok")
            QMessageBox.information(self, "Auto-assinado pronto",
                                    f"Chave: {res.key_path}\nCert: {res.cert_path}")
        def on_error(exc):
            self._set_status(f"Falha: {exc}", "danger")
            QMessageBox.critical(self, "Falha ao gerar", str(exc))
        self.run_async(worker, on_success=on_success, on_error=on_error)
