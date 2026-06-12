from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from cert_installer.backup import (
    BackupResult,
    ExportResult,
    backup_nss_db,
    export_certificate_to_pfx,
    restore_nss_db,
)
from cert_installer.core import InstalledCertificate
from cert_installer.screens.base import BaseScreen


class BackupScreen(BaseScreen):
    title = "Backup e exportacao"
    subtitle = "Backup .tar.gz das bases NSS, restauracao e exportacao de certificados para PFX."

    def _build(self) -> None:
        self.status_var = tk.StringVar(value="Pronto.")
        self.target_var = tk.StringVar()
        self.restore_path_var = tk.StringVar()
        self.backup_dir_var = tk.StringVar(value=str(self.app.service.target_home / "backups-cerys"))
        self.export_pfx_password_var = tk.StringVar()
        self.export_nss_password_var = tk.StringVar()
        self.cert_items: dict[str, InstalledCertificate] = {}

        outer = ttk.Frame(self.frame, style="App.TFrame")
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)
        outer.columnconfigure(1, weight=1)

        status = ttk.Frame(outer, style="PanelAlt.TFrame", padding=14)
        status.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        status.columnconfigure(0, weight=1)
        ttk.Label(status, text="Status", style="AltMuted.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(status, textvariable=self.status_var, style="AltValue.TLabel", wraplength=950).grid(row=1, column=0, sticky="ew", pady=(4, 0))

        backup_box = ttk.Frame(outer, style="Panel.TFrame", padding=22)
        backup_box.grid(row=1, column=0, sticky="nsew", padx=(0, 8))
        backup_box.columnconfigure(0, weight=1)

        ttk.Label(backup_box, text="Backup das bases NSS", style="CardTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(backup_box, text="Selecione um destino e gere um .tar.gz com os arquivos da base NSS escolhida.", style="Body.TLabel", wraplength=460).grid(row=1, column=0, sticky="w", pady=(4, 12))

        ttk.Label(backup_box, text="Destino NSS", style="Body.TLabel").grid(row=2, column=0, sticky="w")
        self.target_combo = ttk.Combobox(backup_box, textvariable=self.target_var, state="readonly")
        self.target_combo.grid(row=3, column=0, sticky="ew", pady=(4, 12))

        ttk.Label(backup_box, text="Pasta de saida", style="Body.TLabel").grid(row=4, column=0, sticky="w")
        out_row = ttk.Frame(backup_box, style="Panel.TFrame")
        out_row.grid(row=5, column=0, sticky="ew", pady=(4, 12))
        out_row.columnconfigure(0, weight=1)
        ttk.Entry(out_row, textvariable=self.backup_dir_var).grid(row=0, column=0, sticky="ew")
        ttk.Button(out_row, text="Escolher", style="Secondary.TButton", command=self._pick_backup_dir).grid(row=0, column=1, padx=(8, 0))

        ttk.Button(backup_box, text="Gerar backup .tar.gz", style="Primary.TButton", command=self._do_backup).grid(row=6, column=0, sticky="ew", pady=(8, 0))

        ttk.Label(backup_box, text="Restaurar a partir de .tar.gz", style="CardTitle.TLabel").grid(row=7, column=0, sticky="w", pady=(20, 6))
        ttk.Label(backup_box, text="Aponta o backup e o destino. Sobrescreve apenas os arquivos contidos no .tar.gz.", style="Body.TLabel", wraplength=460).grid(row=8, column=0, sticky="w", pady=(0, 10))
        restore_row = ttk.Frame(backup_box, style="Panel.TFrame")
        restore_row.grid(row=9, column=0, sticky="ew")
        restore_row.columnconfigure(0, weight=1)
        ttk.Entry(restore_row, textvariable=self.restore_path_var).grid(row=0, column=0, sticky="ew")
        ttk.Button(restore_row, text="Escolher .tar.gz", style="Secondary.TButton", command=self._pick_restore).grid(row=0, column=1, padx=(8, 0))
        ttk.Button(backup_box, text="Restaurar no destino selecionado", style="Secondary.TButton", command=self._do_restore).grid(row=10, column=0, sticky="ew", pady=(12, 0))

        export_box = ttk.Frame(outer, style="Panel.TFrame", padding=22)
        export_box.grid(row=1, column=1, sticky="nsew", padx=(8, 0))
        export_box.columnconfigure(0, weight=1)
        export_box.rowconfigure(3, weight=1)

        ttk.Label(export_box, text="Exportar certificado para PFX", style="CardTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(export_box, text="Selecione um certificado instalado e exporte em PKCS#12 protegido por senha (precisa estar com chave privada).", style="Body.TLabel", wraplength=460).grid(row=1, column=0, sticky="w", pady=(4, 12))

        controls = ttk.Frame(export_box, style="Panel.TFrame")
        controls.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        controls.columnconfigure(0, weight=1)
        ttk.Button(controls, text="Atualizar lista de certificados", style="Secondary.TButton", command=self._refresh_certs).grid(row=0, column=0, sticky="ew")

        tree_container = ttk.Frame(export_box, style="Panel.TFrame")
        tree_container.grid(row=3, column=0, sticky="nsew")
        tree_container.columnconfigure(0, weight=1)
        tree_container.rowconfigure(0, weight=1)
        self.cert_tree = ttk.Treeview(
            tree_container,
            style="Manage.Treeview",
            columns=("source", "name", "valid_until"),
            show="headings",
            selectmode="browse",
            height=10,
        )
        for col, label, width in (
            ("source", "Destino", 200),
            ("name", "Nome", 280),
            ("valid_until", "Valido ate", 150),
        ):
            self.cert_tree.heading(col, text=label)
            self.cert_tree.column(col, width=width, stretch=True)
        self.cert_tree.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(tree_container, orient="vertical", command=self.cert_tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.cert_tree.configure(yscrollcommand=scroll.set)

        passwords = ttk.Frame(export_box, style="Panel.TFrame")
        passwords.grid(row=4, column=0, sticky="ew", pady=(12, 0))
        passwords.columnconfigure(0, weight=1)
        passwords.columnconfigure(1, weight=1)
        ttk.Label(passwords, text="Senha do PFX exportado", style="Body.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Entry(passwords, textvariable=self.export_pfx_password_var, show="*").grid(row=1, column=0, sticky="ew", padx=(0, 8), pady=(4, 0))
        ttk.Label(passwords, text="Senha NSS (se aplicavel)", style="Body.TLabel").grid(row=0, column=1, sticky="w")
        ttk.Entry(passwords, textvariable=self.export_nss_password_var, show="*").grid(row=1, column=1, sticky="ew", padx=(8, 0), pady=(4, 0))

        ttk.Button(export_box, text="Exportar selecionado", style="Primary.TButton", command=self._do_export).grid(row=5, column=0, sticky="ew", pady=(12, 0))

    def on_show(self) -> None:
        self._refresh_targets()
        if not self.cert_items:
            self._refresh_certs()

    def _refresh_targets(self) -> None:
        env = self.app.service.describe_environment()
        targets: list[tuple[str, Path]] = []
        targets.append(("Chromium compartilhado", env.chromium_db_path))
        for profile in env.firefox_profiles:
            targets.append((f"Firefox - {profile.name}", profile.path))
        self._targets = targets
        labels = [label for label, _ in targets]
        self.target_combo.configure(values=labels)
        if labels and not self.target_var.get():
            self.target_var.set(labels[0])

    def _selected_target(self) -> tuple[str, Path]:
        sel = self.target_var.get()
        for label, path in getattr(self, "_targets", []):
            if label == sel:
                return label, path
        raise ValueError("Selecione um destino NSS valido.")

    def _pick_backup_dir(self) -> None:
        sel = filedialog.askdirectory(initialdir=self.backup_dir_var.get())
        if sel:
            self.backup_dir_var.set(sel)

    def _pick_restore(self) -> None:
        sel = filedialog.askopenfilename(filetypes=[("Backup tar.gz", "*.tar.gz *.tgz")])
        if sel:
            self.restore_path_var.set(sel)

    def _do_backup(self) -> None:
        try:
            label, db_path = self._selected_target()
        except ValueError as exc:
            messagebox.showerror("Entrada invalida", str(exc))
            return
        out_dir = Path(self.backup_dir_var.get()).expanduser()
        if not str(out_dir):
            messagebox.showerror("Entrada invalida", "Defina a pasta de saida.")
            return

        self.status_var.set(f"Gerando backup de {label}...")
        self.set_busy(True)

        def worker():
            return backup_nss_db(db_path, out_dir, label=label.replace(" ", "_"))

        def on_success(result: BackupResult):
            self.status_var.set(f"Backup gerado: {result.archive_path}")
            messagebox.showinfo("Backup concluido", f"Arquivo: {result.archive_path}\nArquivos incluidos: {len(result.included_files)}")

        def on_error(exc: Exception):
            self.status_var.set(f"Falha: {exc}")
            messagebox.showerror("Falha no backup", str(exc))

        self.run_async(worker, on_success=on_success, on_error=on_error, on_complete=lambda: self.set_busy(False))

    def _do_restore(self) -> None:
        try:
            label, db_path = self._selected_target()
        except ValueError as exc:
            messagebox.showerror("Entrada invalida", str(exc))
            return
        raw = self.restore_path_var.get().strip()
        if not raw:
            messagebox.showerror("Entrada invalida", "Escolha um arquivo .tar.gz para restaurar.")
            return
        archive = Path(raw).expanduser()
        if not messagebox.askyesno("Confirmar restauracao", f"Restaurar {archive.name} em {db_path}?\n\nArquivos existentes com o mesmo nome serao sobrescritos."):
            return

        self.status_var.set(f"Restaurando em {db_path}...")
        self.set_busy(True)

        def worker():
            restore_nss_db(archive, db_path)

        def on_success(_):
            self.status_var.set(f"Restauracao concluida em {db_path}.")
            messagebox.showinfo("Restauracao concluida", f"Os arquivos do backup foram extraidos em {db_path}.")

        def on_error(exc: Exception):
            self.status_var.set(f"Falha: {exc}")
            messagebox.showerror("Falha na restauracao", str(exc))

        self.run_async(worker, on_success=on_success, on_error=on_error, on_complete=lambda: self.set_busy(False))

    def _refresh_certs(self) -> None:
        for iid in self.cert_tree.get_children():
            self.cert_tree.delete(iid)
        self.cert_items.clear()

        def worker():
            return self.app.service.list_installed_certificates()

        def on_success(items: list[InstalledCertificate]):
            count = 0
            for index, item in enumerate(items):
                if item.source_kind != "nss":
                    continue
                iid = f"exp-{index}"
                self.cert_items[iid] = item
                self.cert_tree.insert("", "end", iid=iid, values=(item.source_label, item.display_name, item.not_after or "-"))
                count += 1
            self.status_var.set(f"{count} certificado(s) exportavel(is) listado(s).")

        def on_error(exc: Exception):
            self.status_var.set(f"Nao consegui listar certificados: {exc}")

        self.run_async(worker, on_success=on_success, on_error=on_error)

    def _do_export(self) -> None:
        sel = self.cert_tree.selection()
        if not sel:
            messagebox.showinfo("Nada selecionado", "Selecione um certificado para exportar.")
            return
        cert = self.cert_items.get(sel[0])
        if cert is None or cert.db_path is None:
            messagebox.showerror("Selecao invalida", "Este item nao tem base NSS associada.")
            return
        pfx_password = self.export_pfx_password_var.get()
        if not pfx_password:
            messagebox.showerror("Entrada invalida", "Defina uma senha para o PFX exportado.")
            return

        out = filedialog.asksaveasfilename(
            initialdir=str(self.app.service.target_home),
            initialfile=f"{cert.display_name}.pfx",
            filetypes=[("PFX", "*.pfx")],
            defaultextension=".pfx",
        )
        if not out:
            return

        nss_password = self.export_nss_password_var.get()
        out_path = Path(out)

        self.status_var.set(f"Exportando {cert.display_name}...")
        self.set_busy(True)

        def worker():
            return export_certificate_to_pfx(
                cert.db_path,
                cert.display_name,
                out_path,
                pfx_password=pfx_password,
                nss_password=nss_password,
            )

        def on_success(result: ExportResult):
            self.status_var.set(f"PFX exportado: {result.output_path}")
            messagebox.showinfo("Exportacao concluida", f"Arquivo: {result.output_path}")

        def on_error(exc: Exception):
            self.status_var.set(f"Falha: {exc}")
            messagebox.showerror("Falha na exportacao", str(exc))

        self.run_async(worker, on_success=on_success, on_error=on_error, on_complete=lambda: self.set_busy(False))
