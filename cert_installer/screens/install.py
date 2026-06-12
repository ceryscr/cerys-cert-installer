from __future__ import annotations

import shutil
import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from cert_installer.core import (
    CertificateProbe,
    FirefoxProfile,
    InstalledCertificate,
    InstallerError,
    NoCertificateChainError,
)
from cert_installer.screens.base import BaseScreen


RUNTIME_PACKAGES_LABELS = ["NSS tools", "OpenSSL", "ca-certificates"]


@dataclass(slots=True)
class InstallSelection:
    pfx_path: Path
    pfx_password: str
    nss_password: str
    install_dependencies: bool
    import_chromium: bool
    firefox_profiles: list[FirefoxProfile]
    install_system_chain: bool


class InstallScreen(BaseScreen):
    title = "Instalar certificado"
    subtitle = "Importa PFX/P12 nas bases NSS e, opcionalmente, no trust store do sistema."

    def _build(self) -> None:
        self.file_var = tk.StringVar()
        self.password_var = tk.StringVar()
        self.nss_password_var = tk.StringVar()
        self.install_deps_var = tk.BooleanVar(value=True)
        self.install_chromium_var = tk.BooleanVar(value=True)
        self.install_system_var = tk.BooleanVar(value=False)
        self.show_passwords_var = tk.BooleanVar(value=False)
        self.summary_var = tk.StringVar(
            value="Escolha o PFX/P12, informe a senha e rode o fluxo. O app cuida do gerenciador de pacotes, do NSS e do trust store."
        )
        self.status_var = tk.StringVar(value="Pronto para validar o certificado.")
        self.firefox_hint_var = tk.StringVar(value="Detectando perfis do Firefox...")
        self.portal_diagnostic_var = tk.StringVar(
            value="Use o diagnostico ICP-Brasil quando o portal disser que o certificado nao esta cadastrado."
        )
        self.password_entries: list[ttk.Entry] = []
        self.profile_vars: list[tuple[FirefoxProfile, tk.BooleanVar]] = []
        self._installed_once = False

        parent = ttk.Frame(self.frame, style="App.TFrame")
        parent.pack(fill="both", expand=True)
        parent.columnconfigure(0, weight=6)
        parent.columnconfigure(1, weight=5)
        parent.rowconfigure(0, weight=1)

        left = ttk.Frame(parent, style="Panel.TFrame", padding=22)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        left.columnconfigure(0, weight=1)
        left.columnconfigure(1, weight=0)

        ttk.Label(left, text="Entrada", style="CardTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            left,
            text="Selecione o PFX/P12, informe as senhas e marque para onde o certificado deve ir.",
            style="Body.TLabel",
            wraplength=520,
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 16))

        ttk.Label(left, text="Arquivo PFX/P12", style="Body.TLabel").grid(row=2, column=0, sticky="w")
        self.file_entry = ttk.Entry(left, textvariable=self.file_var)
        self.file_entry.grid(row=3, column=0, sticky="ew", padx=(0, 10), pady=(4, 0))
        self.browse_button = ttk.Button(left, text="Escolher arquivo", style="Secondary.TButton", command=self._choose_file)
        self.browse_button.grid(row=3, column=1, sticky="ew", pady=(4, 0))

        ttk.Label(left, text="Senha do PFX/P12", style="Body.TLabel").grid(row=4, column=0, sticky="w", pady=(18, 0))
        self.password_entry = ttk.Entry(left, textvariable=self.password_var, show="*")
        self.password_entry.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        self.password_entries.append(self.password_entry)

        ttk.Label(
            left,
            text="Senha do banco NSS/Firefox (opcional; use apenas se voce configurou senha primaria no navegador).",
            style="Muted.TLabel",
            wraplength=520,
        ).grid(row=6, column=0, columnspan=2, sticky="w", pady=(12, 4))
        self.nss_password_entry = ttk.Entry(left, textvariable=self.nss_password_var, show="*")
        self.nss_password_entry.grid(row=7, column=0, columnspan=2, sticky="ew")
        self.password_entries.append(self.nss_password_entry)

        ttk.Checkbutton(
            left,
            text="Mostrar senhas",
            variable=self.show_passwords_var,
            command=self._toggle_password_fields,
        ).grid(row=8, column=0, columnspan=2, sticky="w", pady=(12, 18))

        actions_box = ttk.LabelFrame(left, text="O que instalar", padding=14)
        actions_box.grid(row=9, column=0, columnspan=2, sticky="ew")
        actions_box.columnconfigure(0, weight=1)
        ttk.Checkbutton(
            actions_box,
            text="Instalar ou reparar dependencias do sistema (gerenciador automatico)",
            variable=self.install_deps_var,
        ).grid(row=0, column=0, sticky="w")
        ttk.Checkbutton(
            actions_box,
            text="Importar na base compartilhada do Chromium/Chrome/Brave/Vivaldi",
            variable=self.install_chromium_var,
        ).grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Checkbutton(
            actions_box,
            text="Confiar a cadeia/CA no sistema inteiro",
            variable=self.install_system_var,
        ).grid(row=2, column=0, sticky="w", pady=(8, 0))
        ttk.Label(
            actions_box,
            text="Use o trust store do sistema apenas se esse PFX trouxer CA/intermediaria.",
            style="Muted.TLabel",
            wraplength=520,
        ).grid(row=3, column=0, sticky="w", pady=(8, 0))

        firefox_box = ttk.LabelFrame(left, text="Perfis Firefox detectados", padding=14)
        firefox_box.grid(row=10, column=0, columnspan=2, sticky="ew", pady=(18, 0))
        firefox_box.columnconfigure(0, weight=1)
        ttk.Label(firefox_box, textvariable=self.firefox_hint_var, style="Muted.TLabel", wraplength=520).grid(row=0, column=0, sticky="w")
        self.firefox_profiles_frame = ttk.Frame(firefox_box, style="Panel.TFrame")
        self.firefox_profiles_frame.grid(row=1, column=0, sticky="ew", pady=(10, 0))

        button_row = ttk.Frame(left, style="Panel.TFrame")
        button_row.grid(row=11, column=0, columnspan=2, sticky="ew", pady=(20, 0))
        button_row.columnconfigure(0, weight=1)
        button_row.columnconfigure(1, weight=1)
        button_row.columnconfigure(2, weight=1)

        self.refresh_button = ttk.Button(button_row, text="Recarregar ambiente", style="Secondary.TButton", command=self._load_environment)
        self.refresh_button.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.validate_button = ttk.Button(button_row, text="Validar PFX", style="Secondary.TButton", command=self._validate_certificate)
        self.validate_button.grid(row=0, column=1, sticky="ew", padx=4)
        self.install_button = ttk.Button(button_row, text="Instalar agora", style="Primary.TButton", command=self._start_install)
        self.install_button.grid(row=0, column=2, sticky="ew", padx=(8, 0))

        self.diagnostic_button = ttk.Button(left, text="Diagnostico ICP-Brasil / portal", style="Secondary.TButton", command=self._run_icp_diagnostic)
        self.diagnostic_button.grid(row=12, column=0, columnspan=2, sticky="ew", pady=(12, 0))

        right = ttk.Frame(parent, style="PanelAlt.TFrame", padding=22)
        right.grid(row=0, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(7, weight=1)

        ttk.Label(right, text="Resumo do certificado", style="AltTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(right, textvariable=self.summary_var, style="AltBody.TLabel", wraplength=420, justify="left").grid(row=1, column=0, sticky="ew", pady=(6, 18))
        ttk.Label(right, text="Status", style="AltTitle.TLabel").grid(row=2, column=0, sticky="w")
        ttk.Label(right, textvariable=self.status_var, style="AltValue.TLabel", wraplength=420, justify="left").grid(row=3, column=0, sticky="ew", pady=(8, 18))
        ttk.Label(right, text="Diagnostico ICP-Brasil", style="AltTitle.TLabel").grid(row=4, column=0, sticky="w")
        ttk.Label(right, textvariable=self.portal_diagnostic_var, style="AltBody.TLabel", wraplength=420, justify="left").grid(row=5, column=0, sticky="ew", pady=(8, 18))
        ttk.Label(right, text="Log da execucao", style="AltTitle.TLabel").grid(row=6, column=0, sticky="w")

        self.log_text = tk.Text(
            right,
            relief="flat",
            borderwidth=0,
            padx=14,
            pady=14,
            wrap="word",
            font=("DejaVu Sans Mono", 10),
        )
        self.log_text.grid(row=7, column=0, sticky="nsew", pady=(10, 0))
        self.log_text.configure(state="disabled")
        self.app.register_tk_widget(
            self.log_text,
            background="log_bg",
            foreground="log_fg",
            insertbackground="log_fg",
        )

    def apply_theme(self, palette) -> None:
        if hasattr(self, "log_text"):
            self.log_text.configure(
                background=palette.log_bg,
                foreground=palette.log_fg,
                insertbackground=palette.log_fg,
            )
            self.log_text.tag_configure("info", foreground=palette.log_fg)
            self.log_text.tag_configure("success", foreground=palette.success)
            self.log_text.tag_configure("warning", foreground=palette.warning)
            self.log_text.tag_configure("error", foreground=palette.error)

    def on_show(self) -> None:
        if not self.profile_vars and not self._installed_once:
            self._load_environment()

    def _toggle_password_fields(self) -> None:
        show = "" if self.show_passwords_var.get() else "*"
        for entry in self.password_entries:
            entry.configure(show=show)

    def _load_environment(self) -> None:
        env = self.app.service.describe_environment()
        for child in self.firefox_profiles_frame.winfo_children():
            child.destroy()
        self.profile_vars.clear()

        if not env.firefox_profiles:
            self.firefox_hint_var.set("Nenhum perfil Firefox foi encontrado nesta maquina.")
        else:
            defaults = [p for p in env.firefox_profiles if p.is_default]
            self.firefox_hint_var.set(
                "Marque os perfis que devem receber o certificado. O perfil padrao vem selecionado."
            )
            for index, profile in enumerate(env.firefox_profiles):
                checked = tk.BooleanVar(value=profile.is_default or (not defaults and index == 0))
                label = profile.name + (" (padrao)" if profile.is_default else "")
                ttk.Checkbutton(
                    self.firefox_profiles_frame,
                    text=f"{label} - {profile.path.name}",
                    variable=checked,
                ).grid(row=index, column=0, sticky="w", pady=(0, 6))
                self.profile_vars.append((profile, checked))
        self.append_log(f"Ambiente detectado: {env.pretty_name} ({env.package_manager or 'gerenciador desconhecido'})", "info")

    def _choose_file(self) -> None:
        selected = filedialog.askopenfilename(
            title="Escolha o certificado PFX/P12",
            initialdir=str(self.app.service.target_home),
            filetypes=[("Certificados PFX/P12", "*.pfx *.p12"), ("Todos os arquivos", "*.*")],
        )
        if selected:
            self.file_var.set(selected)

    def _validated_file_path(self) -> Path:
        raw = self.file_var.get().strip()
        if not raw:
            raise InstallerError("escolha um arquivo PFX/P12 antes de continuar.")
        path = Path(raw).expanduser()
        if not path.exists():
            raise InstallerError(f"arquivo nao encontrado: {path}")
        if path.suffix.lower() not in {".pfx", ".p12"}:
            raise InstallerError("use um arquivo com extensao .pfx ou .p12.")
        return path

    def _set_busy(self, busy: bool) -> None:
        self.set_busy(busy)
        state = "disabled" if busy else "normal"
        for widget in (
            self.file_entry, self.password_entry, self.nss_password_entry,
            self.browse_button, self.refresh_button, self.validate_button,
            self.install_button, self.diagnostic_button,
        ):
            widget.configure(state=state)

    def _validate_certificate(self) -> None:
        if self._busy:
            return
        try:
            pfx_path = self._validated_file_path()
        except InstallerError as exc:
            messagebox.showerror("Arquivo invalido", str(exc))
            return

        self._set_busy(True)
        self.status_var.set("Validando o PFX/P12...")
        password = self.password_var.get()

        def worker() -> CertificateProbe:
            return self.app.service.probe_certificate(pfx_path, password)

        def on_success(probe: CertificateProbe) -> None:
            self._update_summary(probe)
            if probe.is_expired:
                self.status_var.set("PFX validado, mas o certificado esta expirado.")
                self.append_log(f"Certificado expirado. Validade final: {probe.not_after}", "warning")
                messagebox.showwarning("Certificado expirado", f"O certificado esta expirado.\nValidade final: {probe.not_after}")
            else:
                self.status_var.set("PFX validado com sucesso.")
                self.append_log("Validacao concluida com sucesso.", "success")
                messagebox.showinfo("PFX valido", "O certificado foi lido com sucesso.")

        def on_error(exc: Exception) -> None:
            self.status_var.set("Falha na validacao do PFX/P12.")
            self.append_log(str(exc), "error")
            messagebox.showerror("Falha na validacao", str(exc))

        self.run_async(worker, on_success=on_success, on_error=on_error, on_complete=lambda: self._set_busy(False))

    def _start_install(self) -> None:
        if self._busy:
            return

        try:
            pfx_path = self._validated_file_path()
            selected_profiles = [p for p, c in self.profile_vars if c.get()]
            if not (
                self.install_deps_var.get()
                or self.install_chromium_var.get()
                or self.install_system_var.get()
                or selected_profiles
            ):
                raise InstallerError("marque pelo menos uma acao para executar.")
        except InstallerError as exc:
            messagebox.showerror("Nao consegui iniciar", str(exc))
            return

        selection = InstallSelection(
            pfx_path=pfx_path,
            pfx_password=self.password_var.get(),
            nss_password=self.nss_password_var.get(),
            install_dependencies=self.install_deps_var.get(),
            import_chromium=self.install_chromium_var.get(),
            firefox_profiles=selected_profiles,
            install_system_chain=self.install_system_var.get(),
        )

        self._set_busy(True)
        self.status_var.set("Executando instalacao do certificado...")
        self.run_async(
            lambda: self._install_worker(selection),
            on_success=self._on_install_done,
            on_error=self._on_install_fatal,
            on_complete=lambda: self._set_busy(False),
        )

    def _install_worker(self, selection: InstallSelection) -> dict:
        service = self.app.service
        successes: list[str] = []
        warnings: list[str] = []
        errors: list[str] = []
        extracted_dir: Path | None = None

        def log_marshalled(msg: str, level: str = "info") -> None:
            self.app.root.after(0, lambda: self.append_log(msg, level))

        log_marshalled("Validando o PFX/P12 antes de instalar.")
        probe = service.probe_certificate(selection.pfx_path, selection.pfx_password)
        self.app.root.after(0, lambda: self._update_summary(probe))
        log_marshalled(
            "Certificado validado. " + ("OpenSSL precisou de modo legado." if probe.uses_legacy_openssl else "OpenSSL leu o arquivo no modo padrao."),
            "success",
        )
        if probe.is_expired:
            msg = f"O certificado informado esta expirado. Validade final: {probe.not_after}"
            warnings.append(msg)
            log_marshalled(msg, "warning")

        if selection.install_dependencies:
            packages = service.required_runtime_packages()
            try:
                service.install_runtime_dependencies(packages, log_marshalled)
                successes.append("Dependencias do sistema")
                log_marshalled("Dependencias do sistema instaladas ou confirmadas.", "success")
            except InstallerError as exc:
                if service.missing_runtime_commands():
                    raise
                warnings.append(f"Dependencias: {exc}")
                log_marshalled(f"Instalacao de dependencias falhou, mas os binarios ja estao presentes: {exc}", "warning")

        service.require_runtime_commands()

        if selection.import_chromium:
            try:
                service.import_into_chromium(selection.pfx_path, selection.pfx_password, selection.nss_password, log_marshalled)
                successes.append("Chromium/Chrome/Brave/Vivaldi")
            except InstallerError as exc:
                errors.append(f"Chromium: {exc}")
                log_marshalled(f"Falha ao importar para Chromium: {exc}", "error")

        for profile in selection.firefox_profiles:
            try:
                service.import_into_firefox_profile(profile, selection.pfx_path, selection.pfx_password, selection.nss_password, log_marshalled)
                successes.append(f"Firefox ({profile.name})")
            except InstallerError as exc:
                errors.append(f"Firefox {profile.name}: {exc}")
                log_marshalled(f"Falha no Firefox {profile.name}: {exc}", "error")

        if selection.install_system_chain:
            try:
                extracted_dir, cert_paths = service.extract_ca_certificates(
                    selection.pfx_path, selection.pfx_password,
                    legacy_mode=probe.uses_legacy_openssl,
                )
                prefix = service.build_system_cert_prefix(selection.pfx_path, probe)
                service.install_system_certificates(cert_paths, name_prefix=prefix, log=log_marshalled)
                successes.append(f"Trust store do sistema ({len(cert_paths)} certificado(s))")
                log_marshalled("Cadeia instalada no trust store do sistema.", "success")
            except NoCertificateChainError as exc:
                warnings.append(str(exc))
                log_marshalled(str(exc), "warning")
            except InstallerError as exc:
                errors.append(f"Trust store do sistema: {exc}")
                log_marshalled(f"Falha ao instalar no sistema: {exc}", "error")

        diagnostic_payload: tuple[CertificateProbe, str, str] | None = None
        if successes:
            try:
                installed = service.list_installed_certificates()
                chain_count = service.count_ca_certificates_in_pfx(
                    selection.pfx_path, selection.pfx_password,
                    legacy_mode=probe.uses_legacy_openssl,
                )
                report, severity = self._build_icp_report(probe, installed, chain_count)
                diagnostic_payload = (probe, report, severity)
                if severity == "warning":
                    warnings.append("Diagnostico ICP-Brasil automatico encontrou pendencias.")
                    log_marshalled("Diagnostico ICP-Brasil automatico encontrou pendencias.", "warning")
                else:
                    log_marshalled("Diagnostico ICP-Brasil automatico nao encontrou pendencias locais.", "success")
            except InstallerError as exc:
                warnings.append(f"Diagnostico ICP-Brasil automatico: {exc}")
                log_marshalled(f"Diagnostico ICP-Brasil automatico: {exc}", "warning")

        if extracted_dir is not None:
            shutil.rmtree(extracted_dir, ignore_errors=True)

        return {"successes": successes, "warnings": warnings, "errors": errors, "diagnostic": diagnostic_payload}

    def _on_install_done(self, payload: dict) -> None:
        successes = payload["successes"]
        warnings = payload["warnings"]
        errors = payload["errors"]
        diagnostic = payload["diagnostic"]
        self._installed_once = bool(successes)

        if diagnostic is not None:
            probe, report, severity = diagnostic
            self.portal_diagnostic_var.set(report)
            self.append_log(report, severity)

        if errors and not successes:
            self.status_var.set("Nenhum destino foi instalado com sucesso.")
        elif errors:
            self.status_var.set("Instalacao concluida com pendencias.")
        elif warnings:
            self.status_var.set("Instalacao concluida com avisos.")
        else:
            self.status_var.set("Instalacao concluida com sucesso.")

        if successes:
            self.append_log("Concluido em: " + ", ".join(successes), "success")
        for warning in warnings:
            self.append_log(warning, "warning")
        for error in errors:
            self.append_log(error, "error")

        sections = []
        if successes:
            sections.append("Sucessos:\n- " + "\n- ".join(successes))
        if warnings:
            sections.append("Avisos:\n- " + "\n- ".join(warnings))
        if errors:
            sections.append("Erros:\n- " + "\n- ".join(errors))
        message = "\n\n".join(sections) if sections else "Nenhuma etapa foi executada."

        if errors or warnings:
            messagebox.showwarning("Instalacao finalizada com pendencias", message)
        else:
            messagebox.showinfo("Instalacao finalizada", message)

    def _on_install_fatal(self, exc: Exception) -> None:
        self.status_var.set("Instalacao interrompida por erro fatal.")
        self.append_log(str(exc), "error")
        messagebox.showerror("Instalacao interrompida", str(exc))

    def _run_icp_diagnostic(self) -> None:
        if self._busy:
            return
        try:
            pfx_path = self._validated_file_path()
        except InstallerError as exc:
            messagebox.showerror("Nao consegui diagnosticar", str(exc))
            return

        self._set_busy(True)
        self.status_var.set("Rodando diagnostico ICP-Brasil...")
        password = self.password_var.get()

        def worker():
            service = self.app.service
            probe = service.probe_certificate(pfx_path, password)
            installed = service.list_installed_certificates()
            chain_count = service.count_ca_certificates_in_pfx(pfx_path, password, legacy_mode=probe.uses_legacy_openssl)
            return self._build_icp_report(probe, installed, chain_count), probe

        def on_success(result):
            (report, severity), probe = result
            self._update_summary(probe)
            self.portal_diagnostic_var.set(report)
            self.append_log(report, severity)
            self.status_var.set("Diagnostico ICP-Brasil concluido.")
            if severity == "warning":
                messagebox.showwarning("Diagnostico ICP-Brasil", report)
            else:
                messagebox.showinfo("Diagnostico ICP-Brasil", report)

        def on_error(exc: Exception):
            self.status_var.set("Falha no diagnostico ICP-Brasil.")
            self.append_log(str(exc), "error")
            messagebox.showerror("Falha no diagnostico", str(exc))

        self.run_async(worker, on_success=on_success, on_error=on_error, on_complete=lambda: self._set_busy(False))

    def _build_icp_report(
        self,
        probe: CertificateProbe,
        installed: list[InstalledCertificate],
        chain_count: int,
    ) -> tuple[str, str]:
        severity = "info"
        lines = ["Resultado do diagnostico ICP-Brasil"]
        if probe.is_expired:
            severity = "warning"
            lines.append(f"Certificado expirado em: {probe.not_after}")
        else:
            lines.append(f"Certificado valido ate: {probe.not_after}")

        matches = [item for item in installed if probe.sha256 and item.sha256 and item.sha256 == probe.sha256]
        if matches:
            lines.append("Instalacao detectada em:")
            for item in matches[:6]:
                lines.append(f"- {item.source_label}")
        else:
            severity = "warning"
            lines.append("Nao encontrei este certificado nos destinos gerenciados pelo app.")

        if chain_count > 0:
            lines.append(f"Cadeia no PFX: {chain_count} certificado(s) de CA/intermediaria encontrado(s).")
        else:
            severity = "warning"
            lines.append("Cadeia no PFX: nenhuma CA/intermediaria foi encontrada no arquivo.")

        lines.append("Checklist rapido:")
        lines.append("- limpe cache/cookies ou use guia anonima")
        lines.append("- confirme o perfil correto no portal (empresa ou pessoa fisica)")
        lines.append("- valide o cadastro do certificado no portal/autoridade certificadora")
        return "\n".join(lines), severity

    def _update_summary(self, probe: CertificateProbe) -> None:
        legacy = "Sim" if probe.uses_legacy_openssl else "Nao"
        status = "Expirado" if probe.is_expired else "Valido"
        self.summary_var.set(
            f"Assunto: {probe.subject}\n"
            f"Emissor: {probe.issuer}\n"
            f"Status: {status}\n"
            f"Valido de: {probe.not_before}\n"
            f"Valido ate: {probe.not_after}\n"
            f"OpenSSL legacy: {legacy}"
        )

    def append_log(self, message: str, level: str = "info") -> None:
        self.log_text.configure(state="normal")
        self.log_text.insert("end", message.strip() + "\n", level)
        self.log_text.see("end")
        self.log_text.configure(state="disabled")
