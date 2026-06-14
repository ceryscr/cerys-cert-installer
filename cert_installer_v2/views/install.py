from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from cert_installer.core import (
    CertificateProbe,
    FirefoxProfile,
    InstalledCertificate,
    InstallerError,
    NoCertificateChainError,
)
from cert_installer_v2.views.base import BaseView
from cert_installer_v2.widgets.card import StatusBadge
from cert_installer_v2.widgets.drop_zone import DropZoneLineEdit


@dataclass(slots=True)
class InstallSelection:
    pfx_path: Path
    pfx_password: str
    nss_password: str
    install_dependencies: bool
    import_chromium: bool
    firefox_profiles: list[FirefoxProfile]
    install_system_chain: bool


class InstallView(BaseView):
    title = "Instalar certificado"
    subtitle = "Importa PFX/P12 nas bases NSS dos navegadores e, opcionalmente, no trust store do sistema."
    nav_key = "install"

    def _build(self) -> None:
        self._profile_checkboxes: list[tuple[FirefoxProfile, QCheckBox]] = []
        self._password_entries: list[QLineEdit] = []
        self._busy = False
        self._installed_once = False

        main = QHBoxLayout(self)
        main.setContentsMargins(32, 0, 32, 32)
        main.setSpacing(16)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(8)
        splitter.setChildrenCollapsible(False)
        main.addWidget(splitter)

        # === Left: form ===
        left = QFrame()
        left.setProperty("class", "card")
        left_l = QVBoxLayout(left)
        left_l.setContentsMargins(24, 22, 24, 24)
        left_l.setSpacing(14)

        title_lbl = QLabel("Entrada")
        title_lbl.setProperty("class", "h2")
        left_l.addWidget(title_lbl)

        intro = QLabel("Selecione o PFX/P12, informe as senhas e marque para onde o certificado deve ir.")
        intro.setProperty("class", "body")
        intro.setWordWrap(True)
        left_l.addWidget(intro)

        # PFX file picker (drag-and-drop ready)
        left_l.addSpacing(6)
        left_l.addWidget(self._field_label("Arquivo PFX/P12 (arraste ou escolha)"))
        file_row = QHBoxLayout()
        file_row.setSpacing(8)
        self.file_input = DropZoneLineEdit(accept_extensions=("pfx", "p12"))
        self.file_input.setPlaceholderText("Arraste o PFX/P12 aqui ou clique em 'Escolher arquivo'")
        file_row.addWidget(self.file_input, 1)
        browse = QPushButton("Escolher arquivo")
        browse.clicked.connect(self._choose_file)
        file_row.addWidget(browse)
        left_l.addLayout(file_row)

        # PFX password
        left_l.addSpacing(8)
        left_l.addWidget(self._field_label("Senha do PFX/P12"))
        self.pfx_password = QLineEdit()
        self.pfx_password.setEchoMode(QLineEdit.Password)
        self.pfx_password.setPlaceholderText("senha do arquivo")
        self._password_entries.append(self.pfx_password)
        left_l.addWidget(self.pfx_password)

        # NSS password
        left_l.addSpacing(8)
        hint = QLabel("Senha do banco NSS/Firefox (opcional; so se voce configurou senha primaria no navegador).")
        hint.setProperty("class", "muted")
        hint.setStyleSheet("font-size: 11px;")
        hint.setWordWrap(True)
        left_l.addWidget(hint)
        self.nss_password = QLineEdit()
        self.nss_password.setEchoMode(QLineEdit.Password)
        self.nss_password.setPlaceholderText("opcional")
        self._password_entries.append(self.nss_password)
        left_l.addWidget(self.nss_password)

        show_row = QHBoxLayout()
        self.show_pw = QCheckBox("Mostrar senhas")
        self.show_pw.stateChanged.connect(self._toggle_password_visibility)
        show_row.addWidget(self.show_pw)
        show_row.addStretch()
        left_l.addLayout(show_row)

        # Action group
        actions = QGroupBox("O que instalar")
        actions_l = QVBoxLayout(actions)
        actions_l.setSpacing(8)
        self.opt_deps = QCheckBox("Instalar ou reparar dependencias do sistema (gerenciador automatico)")
        self.opt_deps.setChecked(True)
        actions_l.addWidget(self.opt_deps)
        self.opt_chromium = QCheckBox("Importar na base NSS do Chromium / Chrome / Brave / Vivaldi")
        self.opt_chromium.setChecked(True)
        actions_l.addWidget(self.opt_chromium)
        self.opt_system = QCheckBox("Confiar a cadeia CA no sistema (trust store)")
        actions_l.addWidget(self.opt_system)
        warn = QLabel("Use o trust store apenas se o PFX trouxer CA/intermediaria.")
        warn.setProperty("class", "muted")
        warn.setStyleSheet("font-size: 11px;")
        actions_l.addWidget(warn)
        left_l.addWidget(actions)

        # Firefox profiles
        self.firefox_box = QGroupBox("Perfis Firefox detectados")
        ff_l = QVBoxLayout(self.firefox_box)
        ff_l.setSpacing(6)
        self.firefox_hint = QLabel("Detectando perfis do Firefox...")
        self.firefox_hint.setProperty("class", "muted")
        self.firefox_hint.setStyleSheet("font-size: 12px;")
        self.firefox_hint.setWordWrap(True)
        ff_l.addWidget(self.firefox_hint)
        self.firefox_profiles_container = QWidget()
        self.firefox_profiles_layout = QVBoxLayout(self.firefox_profiles_container)
        self.firefox_profiles_layout.setContentsMargins(0, 0, 0, 0)
        self.firefox_profiles_layout.setSpacing(4)
        ff_l.addWidget(self.firefox_profiles_container)
        left_l.addWidget(self.firefox_box)

        # Action buttons
        action_row = QHBoxLayout()
        action_row.setSpacing(8)
        self.refresh_btn = QPushButton("Recarregar")
        self.refresh_btn.clicked.connect(self._refresh_environment)
        action_row.addWidget(self.refresh_btn)
        self.validate_btn = QPushButton("Validar PFX")
        self.validate_btn.clicked.connect(self._validate_certificate)
        action_row.addWidget(self.validate_btn)
        self.install_btn = QPushButton("Instalar agora")
        self.install_btn.setProperty("class", "primary")
        self.install_btn.clicked.connect(self._start_install)
        action_row.addWidget(self.install_btn, 1)
        left_l.addLayout(action_row)

        self.diagnostic_btn = QPushButton("Diagnostico ICP-Brasil / portal")
        self.diagnostic_btn.clicked.connect(self._run_diagnostic)
        left_l.addWidget(self.diagnostic_btn)

        left_l.addStretch()
        splitter.addWidget(left)

        # === Right: status + log ===
        right = QFrame()
        right.setProperty("class", "card")
        right_l = QVBoxLayout(right)
        right_l.setContentsMargins(24, 22, 24, 24)
        right_l.setSpacing(14)

        status_top = QHBoxLayout()
        status_top.setSpacing(8)
        status_title = QLabel("Resumo")
        status_title.setProperty("class", "h2")
        status_top.addWidget(status_title)
        status_top.addStretch()
        self.copy_summary_btn = self._make_copy_button(
            "Copiar resumo", lambda: self._copy_text(self._summary_plain, "Resumo copiado.")
        )
        status_top.addWidget(self.copy_summary_btn)
        self.status_badge = StatusBadge("pronto", "ok")
        status_top.addWidget(self.status_badge)
        right_l.addLayout(status_top)

        self._summary_plain = "Escolha o PFX/P12, informe a senha e rode o fluxo."
        self.summary_lbl = QLabel(self._summary_plain)
        self.summary_lbl.setProperty("class", "body")
        self.summary_lbl.setWordWrap(True)
        self.summary_lbl.setTextInteractionFlags(
            Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard
        )
        right_l.addWidget(self.summary_lbl)

        sep = QFrame()
        sep.setProperty("class", "separator")
        right_l.addWidget(sep)

        diag_title = QLabel("Diagnostico ICP-Brasil")
        diag_title.setProperty("class", "h3")
        right_l.addWidget(diag_title)
        self.diag_lbl = QLabel("Rode o diagnostico apos a instalacao para validar o portal.")
        self.diag_lbl.setProperty("class", "body")
        self.diag_lbl.setWordWrap(True)
        self.diag_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        right_l.addWidget(self.diag_lbl)

        sep2 = QFrame()
        sep2.setProperty("class", "separator")
        right_l.addWidget(sep2)

        log_top = QHBoxLayout()
        log_top.setSpacing(8)
        log_title = QLabel("Log da execucao")
        log_title.setProperty("class", "h3")
        log_top.addWidget(log_title)
        log_top.addStretch()
        self.copy_log_btn = self._make_copy_button(
            "Copiar log", lambda: self._copy_text(self.log_view.toPlainText(), "Log copiado.")
        )
        log_top.addWidget(self.copy_log_btn)
        right_l.addLayout(log_top)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setTextInteractionFlags(
            Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard
        )
        self.log_view.setPlaceholderText("As mensagens da instalacao aparecem aqui.")
        right_l.addWidget(self.log_view, 1)

        splitter.addWidget(right)
        splitter.setSizes([540, 540])

    def _field_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setProperty("class", "body")
        lbl.setStyleSheet("font-size: 12px; font-weight: 600;")
        return lbl

    def _make_copy_button(self, text: str, on_click) -> QPushButton:
        btn = QPushButton(text)
        btn.setProperty("class", "ghost")
        btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(on_click)
        return btn

    def _copy_text(self, text: str, done_msg: str) -> None:
        text = (text or "").strip()
        if not text:
            self.status_badge.setText("nada para copiar")
            self.status_badge.set_level("warning")
            return
        QApplication.clipboard().setText(text)
        self.status_badge.setText(done_msg)
        self.status_badge.set_level("ok")

    def _toggle_password_visibility(self) -> None:
        mode = QLineEdit.Normal if self.show_pw.isChecked() else QLineEdit.Password
        for entry in self._password_entries:
            entry.setEchoMode(mode)

    def on_show(self) -> None:
        if not self._profile_checkboxes and not self._installed_once:
            self._refresh_environment()

    def _refresh_environment(self) -> None:
        if self._busy:
            return
        def worker():
            return self.backend.describe(), self.backend.service.list_firefox_profiles() if hasattr(self.backend, "service") else []

        def on_success(payload):
            desc, profiles = payload
            self._render_firefox_profiles(profiles)
            self._append_log(f"Ambiente: {desc.name} ({desc.package_manager or 'sem gerenciador'})", "info")

        self.run_async(worker, on_success=on_success)

    def _render_firefox_profiles(self, profiles: list[FirefoxProfile]) -> None:
        for i in reversed(range(self.firefox_profiles_layout.count())):
            item = self.firefox_profiles_layout.itemAt(i)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
        self._profile_checkboxes.clear()

        if not profiles:
            self.firefox_hint.setText("Nenhum perfil Firefox encontrado.")
            return
        defaults = [p for p in profiles if p.is_default]
        self.firefox_hint.setText("Marque os perfis que devem receber o certificado.")
        for idx, profile in enumerate(profiles):
            cb = QCheckBox(f"{profile.name}{' (padrao)' if profile.is_default else ''}  —  {profile.path.name}")
            cb.setChecked(profile.is_default or (not defaults and idx == 0))
            self.firefox_profiles_layout.addWidget(cb)
            self._profile_checkboxes.append((profile, cb))

    def _choose_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Escolha o certificado PFX/P12",
            str(Path.home()),
            "Certificados PFX/P12 (*.pfx *.p12);;Todos os arquivos (*)",
        )
        if path:
            self.file_input.setText(path)

    def _validated_pfx(self) -> Path:
        raw = self.file_input.text().strip()
        if not raw:
            raise InstallerError("escolha um arquivo PFX/P12 antes de continuar.")
        path = Path(raw).expanduser()
        if not path.exists():
            raise InstallerError(f"arquivo nao encontrado: {path}")
        if path.suffix.lower() not in {".pfx", ".p12"}:
            raise InstallerError("use um arquivo com extensao .pfx ou .p12.")
        return path

    def _set_busy(self, busy: bool, *, status: str = "", level: str = "ok") -> None:
        self._busy = busy
        for w in (self.refresh_btn, self.validate_btn, self.install_btn, self.diagnostic_btn,
                  self.file_input, self.pfx_password, self.nss_password):
            w.setEnabled(not busy)
        if status:
            self.status_badge.setText(status)
            self.status_badge.set_level(level)

    def _validate_certificate(self) -> None:
        if self._busy:
            return
        try:
            pfx = self._validated_pfx()
        except InstallerError as exc:
            QMessageBox.critical(self, "Arquivo invalido", str(exc))
            return
        pwd = self.pfx_password.text()
        self._set_busy(True, status="validando", level="warn")
        self._append_log("Validando o PFX/P12...", "info")

        def worker():
            return self.backend.service.probe_certificate(pfx, pwd)

        def on_success(probe: CertificateProbe):
            self._update_summary(probe)
            if probe.is_expired:
                self._append_log(f"Certificado expirado em {probe.not_after}", "warning")
                self.status_badge.setText("expirado")
                self.status_badge.set_level("warn")
                QMessageBox.warning(self, "Certificado expirado", f"Validade final: {probe.not_after}")
            else:
                self._append_log("Validacao concluida com sucesso.", "success")
                self.status_badge.setText("valido")
                self.status_badge.set_level("ok")
                QMessageBox.information(self, "PFX valido", "O certificado foi lido com sucesso.")

        def on_error(exc):
            self._append_log(str(exc), "error")
            self.status_badge.setText("falhou")
            self.status_badge.set_level("danger")
            QMessageBox.critical(self, "Falha na validacao", str(exc))

        self.run_async(worker, on_success=on_success, on_error=on_error,
                       on_finished=lambda: self._set_busy(False))

    def _start_install(self) -> None:
        if self._busy:
            return
        try:
            pfx = self._validated_pfx()
            selected_profiles = [p for p, cb in self._profile_checkboxes if cb.isChecked()]
            if not (self.opt_deps.isChecked() or self.opt_chromium.isChecked()
                    or self.opt_system.isChecked() or selected_profiles):
                raise InstallerError("marque pelo menos uma acao para executar.")
        except InstallerError as exc:
            QMessageBox.critical(self, "Nao consegui iniciar", str(exc))
            return

        selection = InstallSelection(
            pfx_path=pfx,
            pfx_password=self.pfx_password.text(),
            nss_password=self.nss_password.text(),
            install_dependencies=self.opt_deps.isChecked(),
            import_chromium=self.opt_chromium.isChecked(),
            firefox_profiles=selected_profiles,
            install_system_chain=self.opt_system.isChecked(),
        )

        self._set_busy(True, status="instalando", level="warn")
        self.run_async(lambda: self._install_worker(selection),
                       on_success=self._on_install_done,
                       on_error=self._on_install_fatal,
                       on_finished=lambda: self._set_busy(False))

    def _install_worker(self, sel: InstallSelection) -> dict:
        service = self.backend.service
        successes: list[str] = []
        warnings: list[str] = []
        errors: list[str] = []
        extracted_dir: Path | None = None

        def log(message: str, level: str = "info") -> None:
            # marshalled via Qt signals (Qt is thread-safe with signal/slot across threads)
            # we use direct method call but log_view is set from main thread via signal.
            # Simpler: queue via setText in main thread using QMetaObject.invokeMethod -
            # but appendPlainText is thread-safe enough through Qt's queued connections.
            # For safety, use QTimer.singleShot from worker is overkill; just append.
            self.window_ref.thread_safe_log(self.log_view, message, level)

        log("Validando o PFX/P12 antes de instalar.", "info")
        probe = service.probe_certificate(sel.pfx_path, sel.pfx_password)
        # Update summary in main thread
        self.window_ref.thread_safe_call(lambda: self._update_summary(probe))
        log("Certificado validado. " + ("OpenSSL precisou de modo legado." if probe.uses_legacy_openssl else "OpenSSL leu no modo padrao."), "success")
        if probe.is_expired:
            msg = f"Certificado expirado em {probe.not_after}"
            warnings.append(msg)
            log(msg, "warning")

        if sel.install_dependencies:
            packages = self.backend.required_runtime_packages()
            try:
                self.backend.install_system_packages(packages, lambda m: log(m, "info"))
                successes.append("Dependencias do sistema")
                log("Dependencias instaladas ou confirmadas.", "success")
            except InstallerError as exc:
                if service.missing_runtime_commands():
                    raise
                warnings.append(f"Dependencias: {exc}")
                log(f"Instalacao de dependencias falhou, mas binarios estao presentes: {exc}", "warning")

        service.require_runtime_commands()

        if sel.import_chromium:
            try:
                service.import_into_chromium(sel.pfx_path, sel.pfx_password, sel.nss_password, lambda m: log(m, "info"))
                successes.append("Chromium/Chrome/Brave/Vivaldi")
            except InstallerError as exc:
                errors.append(f"Chromium: {exc}")
                log(f"Falha Chromium: {exc}", "error")

        for profile in sel.firefox_profiles:
            try:
                service.import_into_firefox_profile(profile, sel.pfx_path, sel.pfx_password, sel.nss_password, lambda m: log(m, "info"))
                successes.append(f"Firefox ({profile.name})")
            except InstallerError as exc:
                errors.append(f"Firefox {profile.name}: {exc}")
                log(f"Falha Firefox {profile.name}: {exc}", "error")

        if sel.install_system_chain:
            try:
                extracted_dir, cert_paths = service.extract_ca_certificates(
                    sel.pfx_path, sel.pfx_password, legacy_mode=probe.uses_legacy_openssl,
                )
                prefix = service.build_system_cert_prefix(sel.pfx_path, probe)
                self.backend.install_trust_anchor(cert_paths, name_prefix=prefix, log=lambda m: log(m, "info"))
                successes.append(f"Trust store ({len(cert_paths)} certificado(s))")
                log("Cadeia instalada no trust store.", "success")
            except NoCertificateChainError as exc:
                warnings.append(str(exc))
                log(str(exc), "warning")
            except InstallerError as exc:
                errors.append(f"Trust store: {exc}")
                log(f"Falha trust store: {exc}", "error")

        diagnostic_payload = None
        if successes:
            try:
                installed = service.list_installed_certificates()
                chain_count = service.count_ca_certificates_in_pfx(sel.pfx_path, sel.pfx_password,
                                                                    legacy_mode=probe.uses_legacy_openssl)
                report, severity = self._build_icp_report(probe, installed, chain_count)
                diagnostic_payload = (report, severity)
                if severity == "warning":
                    warnings.append("Diagnostico ICP-Brasil tem pendencias.")
                    log("Diagnostico ICP-Brasil tem pendencias.", "warning")
                else:
                    log("Diagnostico ICP-Brasil sem pendencias locais.", "success")
            except InstallerError as exc:
                warnings.append(f"Diagnostico: {exc}")
                log(f"Diagnostico falhou: {exc}", "warning")

        if extracted_dir is not None:
            shutil.rmtree(extracted_dir, ignore_errors=True)

        return {"successes": successes, "warnings": warnings, "errors": errors,
                "diagnostic": diagnostic_payload, "probe": probe}

    def _on_install_done(self, payload: dict) -> None:
        successes = payload["successes"]; warnings = payload["warnings"]; errors = payload["errors"]
        diagnostic = payload["diagnostic"]
        self._installed_once = bool(successes)

        if diagnostic is not None:
            report, severity = diagnostic
            self.diag_lbl.setText(report)
            self._append_log(report, severity)

        if errors and not successes:
            self.status_badge.setText("falhou"); self.status_badge.set_level("danger")
        elif errors or warnings:
            self.status_badge.setText("com avisos"); self.status_badge.set_level("warn")
        else:
            self.status_badge.setText("concluido"); self.status_badge.set_level("ok")

        if successes:
            self._append_log("Concluido em: " + ", ".join(successes), "success")
        for w in warnings: self._append_log(w, "warning")
        for e in errors: self._append_log(e, "error")

        sections = []
        if successes: sections.append("Sucessos:\n- " + "\n- ".join(successes))
        if warnings: sections.append("Avisos:\n- " + "\n- ".join(warnings))
        if errors: sections.append("Erros:\n- " + "\n- ".join(errors))
        msg = "\n\n".join(sections) if sections else "Nenhuma etapa foi executada."

        if errors or warnings:
            QMessageBox.warning(self, "Instalacao finalizada com pendencias", msg)
        else:
            QMessageBox.information(self, "Instalacao finalizada", msg)

    def _on_install_fatal(self, exc) -> None:
        self.status_badge.setText("falhou"); self.status_badge.set_level("danger")
        self._append_log(str(exc), "error")
        QMessageBox.critical(self, "Instalacao interrompida", str(exc))

    def _run_diagnostic(self) -> None:
        if self._busy:
            return
        try:
            pfx = self._validated_pfx()
        except InstallerError as exc:
            QMessageBox.critical(self, "Nao consegui diagnosticar", str(exc))
            return
        pwd = self.pfx_password.text()
        self._set_busy(True, status="diagnosticando", level="warn")

        def worker():
            service = self.backend.service
            probe = service.probe_certificate(pfx, pwd)
            installed = service.list_installed_certificates()
            chain_count = service.count_ca_certificates_in_pfx(pfx, pwd, legacy_mode=probe.uses_legacy_openssl)
            return self._build_icp_report(probe, installed, chain_count), probe

        def on_success(result):
            (report, severity), probe = result
            self._update_summary(probe)
            self.diag_lbl.setText(report)
            self._append_log(report, severity)
            self.status_badge.setText("ok" if severity != "warning" else "atencao")
            self.status_badge.set_level("ok" if severity != "warning" else "warn")
            (QMessageBox.warning if severity == "warning" else QMessageBox.information)(
                self, "Diagnostico ICP-Brasil", report
            )

        def on_error(exc):
            self._append_log(str(exc), "error")
            self.status_badge.setText("falhou"); self.status_badge.set_level("danger")
            QMessageBox.critical(self, "Falha no diagnostico", str(exc))

        self.run_async(worker, on_success=on_success, on_error=on_error,
                       on_finished=lambda: self._set_busy(False))

    def _build_icp_report(self, probe, installed: list[InstalledCertificate], chain_count: int):
        severity = "info"
        lines = ["Resultado do diagnostico ICP-Brasil"]
        if probe.is_expired:
            severity = "warning"
            lines.append(f"Certificado expirado em: {probe.not_after}")
        else:
            lines.append(f"Certificado valido ate: {probe.not_after}")
        matches = [i for i in installed if probe.sha256 and i.sha256 and i.sha256 == probe.sha256]
        if matches:
            lines.append("Instalacao detectada em:")
            for m in matches[:6]:
                lines.append(f"- {m.source_label}")
        else:
            severity = "warning"
            lines.append("Nao encontrei este certificado nos destinos gerenciados.")
        if chain_count > 0:
            lines.append(f"Cadeia no PFX: {chain_count} certificado(s) de CA/intermediaria.")
        else:
            severity = "warning"
            lines.append("Cadeia no PFX: nenhuma CA/intermediaria encontrada.")
        lines.append("Checklist rapido:")
        lines.append("- limpe cache/cookies ou use guia anonima")
        lines.append("- confirme o perfil correto no portal (empresa ou pessoa fisica)")
        lines.append("- valide o cadastro do certificado no portal/autoridade certificadora")
        return "\n".join(lines), severity

    def _update_summary(self, probe: CertificateProbe) -> None:
        legacy = "Sim" if probe.uses_legacy_openssl else "Nao"
        status = "Expirado" if probe.is_expired else "Valido"
        self.summary_lbl.setText(
            f"<b>Assunto:</b> {probe.subject}<br>"
            f"<b>Emissor:</b> {probe.issuer}<br>"
            f"<b>Status:</b> {status}<br>"
            f"<b>Valido de:</b> {probe.not_before}<br>"
            f"<b>Valido ate:</b> {probe.not_after}<br>"
            f"<b>OpenSSL legacy:</b> {legacy}"
        )
        self._summary_plain = (
            f"Assunto: {probe.subject}\n"
            f"Emissor: {probe.issuer}\n"
            f"Status: {status}\n"
            f"Valido de: {probe.not_before}\n"
            f"Valido ate: {probe.not_after}\n"
            f"OpenSSL legacy: {legacy}"
        )

    def _append_log(self, message: str, level: str = "info") -> None:
        colors = {
            "info": self.palette_obj.text_secondary,
            "success": self.palette_obj.success,
            "warning": self.palette_obj.warning,
            "error": self.palette_obj.danger,
        }
        color = colors.get(level, self.palette_obj.text)
        escaped = message.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br>")
        html = f'<span style="color:{color}">{escaped}</span>'
        self.log_view.appendHtml(html)
        cursor = self.log_view.textCursor()
        cursor.movePosition(QTextCursor.End)
        self.log_view.setTextCursor(cursor)
