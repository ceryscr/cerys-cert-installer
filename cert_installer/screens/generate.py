from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from cert_installer.csr import (
    GenerationResult,
    KeyOptions,
    SubjectInfo,
    generate_csr,
    generate_self_signed,
)
from cert_installer.screens.base import BaseScreen


COUNTRIES_HINT = "BR"


class GenerateScreen(BaseScreen):
    title = "Gerar CSR / auto-assinado"
    subtitle = "Cria chave privada, CSR ou certificado auto-assinado com SAN/DNS opcional."

    def _build(self) -> None:
        self.cn_var = tk.StringVar()
        self.o_var = tk.StringVar()
        self.ou_var = tk.StringVar()
        self.c_var = tk.StringVar(value=COUNTRIES_HINT)
        self.st_var = tk.StringVar()
        self.l_var = tk.StringVar()
        self.email_var = tk.StringVar()
        self.san_var = tk.StringVar(value="")
        self.algorithm_var = tk.StringVar(value="RSA")
        self.rsa_bits_var = tk.StringVar(value="2048")
        self.ec_curve_var = tk.StringVar(value="prime256v1")
        self.key_password_var = tk.StringVar()
        self.output_dir_var = tk.StringVar(value=str(self.app.service.target_home / "certificados-gerados"))
        self.valid_days_var = tk.StringVar(value="365")
        self.status_var = tk.StringVar(value="Pronto.")

        outer = ttk.Frame(self.frame, style="App.TFrame")
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)
        outer.columnconfigure(1, weight=1)

        status = ttk.Frame(outer, style="PanelAlt.TFrame", padding=14)
        status.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        status.columnconfigure(0, weight=1)
        ttk.Label(status, text="Status", style="AltMuted.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(status, textvariable=self.status_var, style="AltValue.TLabel", wraplength=950).grid(row=1, column=0, sticky="ew", pady=(4, 0))

        subject_box = ttk.Frame(outer, style="Panel.TFrame", padding=22)
        subject_box.grid(row=1, column=0, sticky="nsew", padx=(0, 8))
        subject_box.columnconfigure(1, weight=1)
        ttk.Label(subject_box, text="Identidade do certificado", style="CardTitle.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(subject_box, text="Common Name (CN) e obrigatorio. Os demais sao opcionais.", style="Muted.TLabel").grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 14))

        self._field(subject_box, "Common Name (CN)", self.cn_var, 2)
        self._field(subject_box, "Organizacao (O)", self.o_var, 3)
        self._field(subject_box, "Unidade (OU)", self.ou_var, 4)
        self._field(subject_box, "Pais (C)", self.c_var, 5)
        self._field(subject_box, "Estado (ST)", self.st_var, 6)
        self._field(subject_box, "Cidade (L)", self.l_var, 7)
        self._field(subject_box, "Email", self.email_var, 8)
        self._field(subject_box, "SAN (separados por virgula)", self.san_var, 9, hint="DNS, emails ou IPs. Se vazio, usa o CN como DNS.1.")

        options_box = ttk.Frame(outer, style="Panel.TFrame", padding=22)
        options_box.grid(row=1, column=1, sticky="nsew", padx=(8, 0))
        options_box.columnconfigure(1, weight=1)
        ttk.Label(options_box, text="Chave e saida", style="CardTitle.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(options_box, text="Escolha o algoritmo, tamanho/curva e onde salvar os arquivos gerados.", style="Muted.TLabel").grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 14))

        ttk.Label(options_box, text="Algoritmo", style="Body.TLabel").grid(row=2, column=0, sticky="w")
        ttk.Combobox(options_box, textvariable=self.algorithm_var, values=("RSA", "EC"), state="readonly").grid(row=2, column=1, sticky="ew", padx=(10, 0), pady=(0, 8))

        ttk.Label(options_box, text="Tamanho RSA (bits)", style="Body.TLabel").grid(row=3, column=0, sticky="w")
        ttk.Combobox(options_box, textvariable=self.rsa_bits_var, values=("2048", "3072", "4096"), state="readonly").grid(row=3, column=1, sticky="ew", padx=(10, 0), pady=(0, 8))

        ttk.Label(options_box, text="Curva EC", style="Body.TLabel").grid(row=4, column=0, sticky="w")
        ttk.Combobox(options_box, textvariable=self.ec_curve_var, values=("prime256v1", "secp384r1", "secp521r1"), state="readonly").grid(row=4, column=1, sticky="ew", padx=(10, 0), pady=(0, 8))

        ttk.Label(options_box, text="Senha da chave (opcional)", style="Body.TLabel").grid(row=5, column=0, sticky="w")
        ttk.Entry(options_box, textvariable=self.key_password_var, show="*").grid(row=5, column=1, sticky="ew", padx=(10, 0), pady=(0, 8))

        ttk.Label(options_box, text="Validade do auto-assinado (dias)", style="Body.TLabel").grid(row=6, column=0, sticky="w")
        ttk.Entry(options_box, textvariable=self.valid_days_var).grid(row=6, column=1, sticky="ew", padx=(10, 0), pady=(0, 8))

        ttk.Label(options_box, text="Pasta de saida", style="Body.TLabel").grid(row=7, column=0, sticky="w", pady=(8, 0))
        out_row = ttk.Frame(options_box, style="Panel.TFrame")
        out_row.grid(row=7, column=1, sticky="ew", padx=(10, 0), pady=(8, 0))
        out_row.columnconfigure(0, weight=1)
        ttk.Entry(out_row, textvariable=self.output_dir_var).grid(row=0, column=0, sticky="ew")
        ttk.Button(out_row, text="Escolher", style="Secondary.TButton", command=self._pick_output_dir).grid(row=0, column=1, padx=(8, 0))

        actions = ttk.Frame(outer, style="Panel.TFrame", padding=18)
        actions.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(14, 0))
        actions.columnconfigure(0, weight=1)
        actions.columnconfigure(1, weight=1)
        ttk.Button(actions, text="Gerar CSR + chave", style="Primary.TButton", command=self._generate_csr).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(actions, text="Gerar auto-assinado", style="Secondary.TButton", command=self._generate_self_signed).grid(row=0, column=1, sticky="ew", padx=(8, 0))

    def _field(self, parent: ttk.Frame, label: str, var: tk.StringVar, row: int, *, hint: str | None = None) -> None:
        ttk.Label(parent, text=label, style="Body.TLabel").grid(row=row, column=0, sticky="w", pady=(0, 4))
        ttk.Entry(parent, textvariable=var).grid(row=row, column=1, sticky="ew", padx=(10, 0), pady=(0, 4))
        if hint:
            ttk.Label(parent, text=hint, style="Muted.TLabel", wraplength=430).grid(row=row + 1, column=0, columnspan=2, sticky="w", pady=(0, 6))

    def _pick_output_dir(self) -> None:
        sel = filedialog.askdirectory(initialdir=self.output_dir_var.get())
        if sel:
            self.output_dir_var.set(sel)

    def _collect_subject(self) -> SubjectInfo:
        cn = self.cn_var.get().strip()
        if not cn:
            raise ValueError("Common Name (CN) e obrigatorio.")
        return SubjectInfo(
            common_name=cn,
            organization=self.o_var.get().strip(),
            organizational_unit=self.ou_var.get().strip(),
            country=self.c_var.get().strip()[:2].upper() or "BR",
            state=self.st_var.get().strip(),
            locality=self.l_var.get().strip(),
            email=self.email_var.get().strip(),
        )

    def _collect_key_options(self) -> KeyOptions:
        try:
            rsa_bits = int(self.rsa_bits_var.get())
        except ValueError:
            rsa_bits = 2048
        return KeyOptions(
            algorithm=self.algorithm_var.get(),
            rsa_bits=rsa_bits,
            ec_curve=self.ec_curve_var.get(),
            key_password=self.key_password_var.get(),
        )

    def _collect_sans(self) -> list[str]:
        raw = self.san_var.get().strip()
        if not raw:
            return []
        return [part.strip() for part in raw.split(",") if part.strip()]

    def _output_dir(self) -> Path:
        raw = self.output_dir_var.get().strip()
        if not raw:
            raise ValueError("Defina a pasta de saida.")
        return Path(raw).expanduser()

    def _set_status(self, message: str) -> None:
        self.status_var.set(message)

    def _generate_csr(self) -> None:
        try:
            subject = self._collect_subject()
            output = self._output_dir()
        except ValueError as exc:
            messagebox.showerror("Entrada invalida", str(exc))
            return
        options = self._collect_key_options()
        sans = self._collect_sans()

        self._set_status("Gerando chave e CSR...")
        self.set_busy(True)

        def worker() -> GenerationResult:
            return generate_csr(output, subject, options=options, subject_alt_names=sans)

        def on_success(result: GenerationResult):
            msg = (
                f"CSR gerado com sucesso.\n"
                f"Chave: {result.key_path}\n"
                f"CSR:   {result.csr_path}"
            )
            self._set_status(msg.splitlines()[0])
            messagebox.showinfo("CSR pronto", msg)

        def on_error(exc: Exception):
            self._set_status(f"Falha: {exc}")
            messagebox.showerror("Falha ao gerar CSR", str(exc))

        self.run_async(worker, on_success=on_success, on_error=on_error, on_complete=lambda: self.set_busy(False))

    def _generate_self_signed(self) -> None:
        try:
            subject = self._collect_subject()
            output = self._output_dir()
            days = int(self.valid_days_var.get().strip() or "365")
            if days <= 0:
                raise ValueError("Validade precisa ser positiva.")
        except ValueError as exc:
            messagebox.showerror("Entrada invalida", str(exc))
            return
        options = self._collect_key_options()
        sans = self._collect_sans()

        self._set_status("Gerando chave e certificado auto-assinado...")
        self.set_busy(True)

        def worker() -> GenerationResult:
            return generate_self_signed(output, subject, options=options, subject_alt_names=sans, valid_days=days)

        def on_success(result: GenerationResult):
            msg = (
                f"Certificado auto-assinado gerado.\n"
                f"Chave: {result.key_path}\n"
                f"Cert:  {result.cert_path}"
            )
            self._set_status(msg.splitlines()[0])
            messagebox.showinfo("Auto-assinado pronto", msg)

        def on_error(exc: Exception):
            self._set_status(f"Falha: {exc}")
            messagebox.showerror("Falha ao gerar auto-assinado", str(exc))

        self.run_async(worker, on_success=on_success, on_error=on_error, on_complete=lambda: self.set_busy(False))
