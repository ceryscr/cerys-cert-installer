from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from cert_installer.conversions import (
    ConversionResult,
    der_to_pem,
    pem_to_der,
    pem_to_pfx,
    pfx_extract_certificate,
    pfx_extract_chain,
    pfx_extract_private_key,
)
from cert_installer.screens.base import BaseScreen


class ConvertScreen(BaseScreen):
    title = "Converter formatos"
    subtitle = "Extrai e empacota PFX, converte PEM/DER. Sem mexer no NSS dos navegadores."

    def _build(self) -> None:
        self.status_var = tk.StringVar(value="Pronto.")
        self.pfx_path_var = tk.StringVar()
        self.pfx_password_var = tk.StringVar()
        self.key_password_var = tk.StringVar()

        self.pem_cert_var = tk.StringVar()
        self.pem_key_var = tk.StringVar()
        self.pem_chain_var = tk.StringVar()
        self.pfx_output_password_var = tk.StringVar()
        self.pfx_friendly_var = tk.StringVar()

        self.derpem_input_var = tk.StringVar()
        self.derpem_kind_var = tk.StringVar(value="x509")

        outer = ttk.Frame(self.frame, style="App.TFrame")
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)

        status_panel = ttk.Frame(outer, style="PanelAlt.TFrame", padding=14)
        status_panel.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        status_panel.columnconfigure(0, weight=1)
        ttk.Label(status_panel, text="Status", style="AltMuted.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(status_panel, textvariable=self.status_var, style="AltValue.TLabel", wraplength=950).grid(row=1, column=0, sticky="ew", pady=(4, 0))

        self._build_extract_section(outer, row=1)
        self._build_pack_section(outer, row=2)
        self._build_derpem_section(outer, row=3)

    def _build_extract_section(self, parent: ttk.Frame, *, row: int) -> None:
        box = ttk.Frame(parent, style="Panel.TFrame", padding=22)
        box.grid(row=row, column=0, sticky="ew", pady=(0, 14))
        box.columnconfigure(1, weight=1)

        ttk.Label(box, text="Extrair conteudo de um PFX/P12", style="CardTitle.TLabel").grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(
            box,
            text="Quebra o arquivo em certificado do cliente, chave privada e cadeia (CA/intermediaria). Gera arquivos PEM.",
            style="Body.TLabel",
            wraplength=900,
        ).grid(row=1, column=0, columnspan=3, sticky="w", pady=(4, 14))

        ttk.Label(box, text="Arquivo PFX/P12", style="Body.TLabel").grid(row=2, column=0, sticky="w")
        ttk.Entry(box, textvariable=self.pfx_path_var).grid(row=2, column=1, sticky="ew", padx=10)
        ttk.Button(box, text="Escolher", style="Secondary.TButton", command=lambda: self._pick_file(self.pfx_path_var, [("PFX/P12", "*.pfx *.p12")])).grid(row=2, column=2, sticky="ew")

        ttk.Label(box, text="Senha do PFX", style="Body.TLabel").grid(row=3, column=0, sticky="w", pady=(12, 0))
        ttk.Entry(box, textvariable=self.pfx_password_var, show="*").grid(row=3, column=1, columnspan=2, sticky="ew", padx=(10, 0), pady=(12, 0))

        ttk.Label(box, text="Senha para a chave exportada (opcional)", style="Muted.TLabel").grid(row=4, column=0, columnspan=3, sticky="w", pady=(10, 0))
        ttk.Entry(box, textvariable=self.key_password_var, show="*").grid(row=5, column=0, columnspan=3, sticky="ew", pady=(4, 0))

        actions = ttk.Frame(box, style="Panel.TFrame")
        actions.grid(row=6, column=0, columnspan=3, sticky="ew", pady=(16, 0))
        actions.columnconfigure(0, weight=1)
        actions.columnconfigure(1, weight=1)
        actions.columnconfigure(2, weight=1)
        ttk.Button(actions, text="Extrair certificado (PEM)", style="Primary.TButton", command=self._extract_cert).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(actions, text="Extrair chave (PEM)", style="Secondary.TButton", command=self._extract_key).grid(row=0, column=1, sticky="ew", padx=4)
        ttk.Button(actions, text="Extrair cadeia (PEM)", style="Secondary.TButton", command=self._extract_chain).grid(row=0, column=2, sticky="ew", padx=(8, 0))

    def _build_pack_section(self, parent: ttk.Frame, *, row: int) -> None:
        box = ttk.Frame(parent, style="Panel.TFrame", padding=22)
        box.grid(row=row, column=0, sticky="ew", pady=(0, 14))
        box.columnconfigure(1, weight=1)

        ttk.Label(box, text="Empacotar PEM + chave em um novo PFX", style="CardTitle.TLabel").grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(
            box,
            text="Junta certificado, chave privada e (opcional) cadeia num arquivo PKCS#12 protegido por senha.",
            style="Body.TLabel",
            wraplength=900,
        ).grid(row=1, column=0, columnspan=3, sticky="w", pady=(4, 14))

        rows = [
            ("Certificado PEM", self.pem_cert_var, [("PEM", "*.pem *.crt *.cer")]),
            ("Chave privada PEM", self.pem_key_var, [("PEM", "*.pem *.key")]),
            ("Cadeia PEM (opcional)", self.pem_chain_var, [("PEM", "*.pem *.crt")]),
        ]
        for index, (label, var, filetypes) in enumerate(rows):
            ttk.Label(box, text=label, style="Body.TLabel").grid(row=2 + index, column=0, sticky="w", pady=(12 if index else 0, 0))
            ttk.Entry(box, textvariable=var).grid(row=2 + index, column=1, sticky="ew", padx=10, pady=(12 if index else 0, 0))
            ttk.Button(box, text="Escolher", style="Secondary.TButton", command=lambda v=var, f=filetypes: self._pick_file(v, f)).grid(row=2 + index, column=2, sticky="ew", pady=(12 if index else 0, 0))

        ttk.Label(box, text="Friendly name (opcional)", style="Body.TLabel").grid(row=5, column=0, sticky="w", pady=(12, 0))
        ttk.Entry(box, textvariable=self.pfx_friendly_var).grid(row=5, column=1, columnspan=2, sticky="ew", padx=(10, 0), pady=(12, 0))

        ttk.Label(box, text="Senha do novo PFX", style="Body.TLabel").grid(row=6, column=0, sticky="w", pady=(12, 0))
        ttk.Entry(box, textvariable=self.pfx_output_password_var, show="*").grid(row=6, column=1, columnspan=2, sticky="ew", padx=(10, 0), pady=(12, 0))

        ttk.Button(box, text="Gerar PFX", style="Primary.TButton", command=self._build_pfx).grid(row=7, column=0, columnspan=3, sticky="ew", pady=(16, 0))

    def _build_derpem_section(self, parent: ttk.Frame, *, row: int) -> None:
        box = ttk.Frame(parent, style="Panel.TFrame", padding=22)
        box.grid(row=row, column=0, sticky="ew")
        box.columnconfigure(1, weight=1)

        ttk.Label(box, text="Conversao DER <-> PEM", style="CardTitle.TLabel").grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(box, text="Converte arquivos X.509, chaves RSA ou CSR entre os formatos DER (binario) e PEM (base64).", style="Body.TLabel", wraplength=900).grid(row=1, column=0, columnspan=3, sticky="w", pady=(4, 14))

        ttk.Label(box, text="Arquivo de entrada", style="Body.TLabel").grid(row=2, column=0, sticky="w")
        ttk.Entry(box, textvariable=self.derpem_input_var).grid(row=2, column=1, sticky="ew", padx=10)
        ttk.Button(box, text="Escolher", style="Secondary.TButton", command=lambda: self._pick_file(self.derpem_input_var, [("Todos", "*")])).grid(row=2, column=2, sticky="ew")

        ttk.Label(box, text="Tipo de conteudo", style="Body.TLabel").grid(row=3, column=0, sticky="w", pady=(12, 0))
        combo = ttk.Combobox(box, textvariable=self.derpem_kind_var, values=("x509", "key", "csr"), state="readonly")
        combo.grid(row=3, column=1, columnspan=2, sticky="ew", padx=(10, 0), pady=(12, 0))

        actions = ttk.Frame(box, style="Panel.TFrame")
        actions.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(16, 0))
        actions.columnconfigure(0, weight=1)
        actions.columnconfigure(1, weight=1)
        ttk.Button(actions, text="PEM -> DER", style="Secondary.TButton", command=self._convert_pem_der).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(actions, text="DER -> PEM", style="Primary.TButton", command=self._convert_der_pem).grid(row=0, column=1, sticky="ew", padx=(8, 0))

    def _pick_file(self, var: tk.StringVar, filetypes) -> None:
        sel = filedialog.askopenfilename(initialdir=str(self.app.service.target_home), filetypes=filetypes)
        if sel:
            var.set(sel)

    def _ask_save_path(self, default_name: str, filetypes) -> Path | None:
        sel = filedialog.asksaveasfilename(
            initialdir=str(self.app.service.target_home),
            initialfile=default_name,
            filetypes=filetypes,
            defaultextension=Path(default_name).suffix,
        )
        return Path(sel) if sel else None

    def _validate_pfx_inputs(self) -> tuple[Path, str]:
        raw = self.pfx_path_var.get().strip()
        if not raw:
            raise ValueError("Escolha um arquivo PFX/P12.")
        path = Path(raw).expanduser()
        if not path.exists():
            raise ValueError(f"Arquivo nao encontrado: {path}")
        return path, self.pfx_password_var.get()

    def _set_status(self, message: str) -> None:
        self.status_var.set(message)

    def _on_done(self, label: str, result: ConversionResult) -> None:
        out = result.output_paths[0]
        legacy_note = " (modo legacy)" if result.used_legacy else ""
        self.append_success(f"{label}: {out}{legacy_note}")

    def append_success(self, message: str) -> None:
        self._set_status(message)
        messagebox.showinfo("Conversao concluida", message)

    def _extract_cert(self) -> None:
        try:
            pfx, pwd = self._validate_pfx_inputs()
        except ValueError as exc:
            messagebox.showerror("Entrada invalida", str(exc))
            return
        out = self._ask_save_path(pfx.stem + ".cert.pem", [("PEM", "*.pem"), ("CRT", "*.crt")])
        if not out:
            return
        self._run_conversion(
            lambda: pfx_extract_certificate(pfx, pwd, out),
            label="Certificado extraido",
        )

    def _extract_key(self) -> None:
        try:
            pfx, pwd = self._validate_pfx_inputs()
        except ValueError as exc:
            messagebox.showerror("Entrada invalida", str(exc))
            return
        out = self._ask_save_path(pfx.stem + ".key.pem", [("PEM", "*.pem"), ("KEY", "*.key")])
        if not out:
            return
        key_pwd = self.key_password_var.get() or None
        self._run_conversion(
            lambda: pfx_extract_private_key(pfx, pwd, out, encrypt_with=key_pwd),
            label="Chave privada extraida",
        )

    def _extract_chain(self) -> None:
        try:
            pfx, pwd = self._validate_pfx_inputs()
        except ValueError as exc:
            messagebox.showerror("Entrada invalida", str(exc))
            return
        out = self._ask_save_path(pfx.stem + ".chain.pem", [("PEM", "*.pem")])
        if not out:
            return
        self._run_conversion(
            lambda: pfx_extract_chain(pfx, pwd, out),
            label="Cadeia CA extraida",
        )

    def _build_pfx(self) -> None:
        cert_raw = self.pem_cert_var.get().strip()
        key_raw = self.pem_key_var.get().strip()
        chain_raw = self.pem_chain_var.get().strip()
        pwd = self.pfx_output_password_var.get()
        if not cert_raw or not key_raw:
            messagebox.showerror("Entrada invalida", "Informe ao menos o certificado e a chave privada.")
            return
        if not pwd:
            messagebox.showerror("Entrada invalida", "Defina uma senha para o novo PFX.")
            return
        cert = Path(cert_raw).expanduser()
        key = Path(key_raw).expanduser()
        chain = Path(chain_raw).expanduser() if chain_raw else None
        out = self._ask_save_path(cert.stem + ".pfx", [("PFX/P12", "*.pfx *.p12")])
        if not out:
            return

        self._run_conversion(
            lambda: pem_to_pfx(
                cert, key, out,
                pfx_password=pwd,
                chain_pem=chain,
                friendly_name=(self.pfx_friendly_var.get().strip() or None),
                key_password=self.key_password_var.get() or None,
            ),
            label="PFX gerado",
        )

    def _convert_pem_der(self) -> None:
        raw = self.derpem_input_var.get().strip()
        if not raw:
            messagebox.showerror("Entrada invalida", "Escolha um arquivo PEM de entrada.")
            return
        path = Path(raw).expanduser()
        out = self._ask_save_path(path.stem + ".der", [("DER", "*.der *.cer")])
        if not out:
            return
        kind = self.derpem_kind_var.get()
        self._run_conversion(
            lambda: pem_to_der(path, out, kind=kind),
            label="Conversao PEM -> DER",
        )

    def _convert_der_pem(self) -> None:
        raw = self.derpem_input_var.get().strip()
        if not raw:
            messagebox.showerror("Entrada invalida", "Escolha um arquivo DER de entrada.")
            return
        path = Path(raw).expanduser()
        out = self._ask_save_path(path.stem + ".pem", [("PEM", "*.pem")])
        if not out:
            return
        kind = self.derpem_kind_var.get()
        self._run_conversion(
            lambda: der_to_pem(path, out, kind=kind),
            label="Conversao DER -> PEM",
        )

    def _run_conversion(self, worker, *, label: str) -> None:
        self._set_status("Executando...")
        self.set_busy(True)

        def on_success(result: ConversionResult):
            self._on_done(label, result)

        def on_error(exc: Exception):
            self._set_status(f"Falha: {exc}")
            messagebox.showerror("Falha na conversao", str(exc))

        self.run_async(worker, on_success=on_success, on_error=on_error, on_complete=lambda: self.set_busy(False))
