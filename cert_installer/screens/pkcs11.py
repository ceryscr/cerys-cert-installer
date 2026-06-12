from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from cert_installer.pkcs11 import (
    Pkcs11Library,
    Pkcs11Module,
    detect_libraries,
    list_registered_modules,
    register_module,
    unregister_module,
)
from cert_installer.screens.base import BaseScreen


class Pkcs11Screen(BaseScreen):
    title = "Smartcard / PKCS#11"
    subtitle = "Detecta bibliotecas PKCS#11 e registra no NSS do Chromium e dos perfis Firefox."

    def _build(self) -> None:
        self.status_var = tk.StringVar(value="Clique em 'Detectar bibliotecas' para escanear o sistema.")
        self.libraries: list[Pkcs11Library] = []
        self.selected_target_var = tk.StringVar()
        self.module_name_var = tk.StringVar(value="Cerys PKCS#11")
        self.library_path_var = tk.StringVar()

        outer = ttk.Frame(self.frame, style="App.TFrame")
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=5)
        outer.columnconfigure(1, weight=5)

        status = ttk.Frame(outer, style="PanelAlt.TFrame", padding=14)
        status.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        status.columnconfigure(0, weight=1)
        ttk.Label(status, text="Status", style="AltMuted.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(status, textvariable=self.status_var, style="AltValue.TLabel", wraplength=950).grid(row=1, column=0, sticky="ew", pady=(4, 0))

        libs_box = ttk.Frame(outer, style="Panel.TFrame", padding=22)
        libs_box.grid(row=1, column=0, sticky="nsew", padx=(0, 8))
        libs_box.columnconfigure(0, weight=1)
        libs_box.rowconfigure(2, weight=1)

        ttk.Label(libs_box, text="Bibliotecas PKCS#11 conhecidas", style="CardTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            libs_box,
            text="O scanner procura por OpenSC, eToken/SafeNet, SafeSign, Watchdata, Gemalto, Coolkey e outros caminhos comuns.",
            style="Body.TLabel",
            wraplength=440,
        ).grid(row=1, column=0, sticky="w", pady=(4, 12))

        self.libs_tree = ttk.Treeview(
            libs_box,
            style="Manage.Treeview",
            columns=("status", "label", "path"),
            show="headings",
            selectmode="browse",
            height=10,
        )
        self.libs_tree.heading("status", text="Status")
        self.libs_tree.heading("label", text="Fornecedor")
        self.libs_tree.heading("path", text="Caminho")
        self.libs_tree.column("status", width=100, stretch=False, anchor="center")
        self.libs_tree.column("label", width=200, stretch=True)
        self.libs_tree.column("path", width=260, stretch=True)
        self.libs_tree.grid(row=2, column=0, sticky="nsew")
        self.libs_tree.bind("<<TreeviewSelect>>", self._on_lib_selected)

        libs_actions = ttk.Frame(libs_box, style="Panel.TFrame")
        libs_actions.grid(row=3, column=0, sticky="ew", pady=(14, 0))
        libs_actions.columnconfigure(0, weight=1)
        libs_actions.columnconfigure(1, weight=1)
        ttk.Button(libs_actions, text="Detectar bibliotecas", style="Primary.TButton", command=self._scan).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(libs_actions, text="Escolher .so manualmente", style="Secondary.TButton", command=self._pick_library).grid(row=0, column=1, sticky="ew", padx=(8, 0))

        register_box = ttk.Frame(outer, style="Panel.TFrame", padding=22)
        register_box.grid(row=1, column=1, sticky="nsew", padx=(8, 0))
        register_box.columnconfigure(0, weight=1)

        ttk.Label(register_box, text="Registrar no NSS", style="CardTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(register_box, text="Selecione o destino (Chromium compartilhado ou perfil Firefox) e o modulo a registrar.", style="Body.TLabel", wraplength=440).grid(row=1, column=0, sticky="w", pady=(4, 12))

        ttk.Label(register_box, text="Destino NSS", style="Body.TLabel").grid(row=2, column=0, sticky="w")
        self.target_combo = ttk.Combobox(register_box, textvariable=self.selected_target_var, state="readonly")
        self.target_combo.grid(row=3, column=0, sticky="ew", pady=(4, 12))

        ttk.Label(register_box, text="Nome do modulo (visivel no Firefox)", style="Body.TLabel").grid(row=4, column=0, sticky="w")
        ttk.Entry(register_box, textvariable=self.module_name_var).grid(row=5, column=0, sticky="ew", pady=(4, 12))

        ttk.Label(register_box, text="Caminho da biblioteca PKCS#11", style="Body.TLabel").grid(row=6, column=0, sticky="w")
        ttk.Entry(register_box, textvariable=self.library_path_var).grid(row=7, column=0, sticky="ew", pady=(4, 12))

        actions = ttk.Frame(register_box, style="Panel.TFrame")
        actions.grid(row=8, column=0, sticky="ew", pady=(8, 0))
        actions.columnconfigure(0, weight=1)
        actions.columnconfigure(1, weight=1)
        ttk.Button(actions, text="Registrar modulo", style="Primary.TButton", command=self._register).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(actions, text="Remover modulo", style="Secondary.TButton", command=self._unregister).grid(row=0, column=1, sticky="ew", padx=(8, 0))

        modules_box = ttk.Frame(outer, style="Panel.TFrame", padding=22)
        modules_box.grid(row=2, column=0, columnspan=2, sticky="nsew", pady=(14, 0))
        modules_box.columnconfigure(0, weight=1)
        modules_box.rowconfigure(2, weight=1)

        ttk.Label(modules_box, text="Modulos PKCS#11 ja registrados", style="CardTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(modules_box, text="Lista o que o NSS do destino selecionado conhece atualmente.", style="Body.TLabel", wraplength=900).grid(row=1, column=0, sticky="w", pady=(4, 12))
        self.modules_tree = ttk.Treeview(
            modules_box,
            style="Manage.Treeview",
            columns=("name", "library", "db"),
            show="headings",
            selectmode="browse",
            height=8,
        )
        self.modules_tree.heading("name", text="Nome")
        self.modules_tree.heading("library", text="Biblioteca")
        self.modules_tree.heading("db", text="Base NSS")
        self.modules_tree.column("name", width=220, stretch=True)
        self.modules_tree.column("library", width=380, stretch=True)
        self.modules_tree.column("db", width=300, stretch=True)
        self.modules_tree.grid(row=2, column=0, sticky="nsew")

        ttk.Button(modules_box, text="Recarregar lista", style="Secondary.TButton", command=self._refresh_modules).grid(row=3, column=0, sticky="e", pady=(10, 0))

    def on_show(self) -> None:
        if not self.libraries:
            self._scan()
        self._refresh_targets()

    def _refresh_targets(self) -> None:
        env = self.app.service.describe_environment()
        targets: list[tuple[str, Path]] = []
        targets.append(("Chromium compartilhado", env.chromium_db_path))
        for profile in env.firefox_profiles:
            targets.append((f"Firefox - {profile.name}", profile.path))
        self._targets = targets
        labels = [label for label, _ in targets]
        self.target_combo.configure(values=labels)
        if labels and not self.selected_target_var.get():
            self.selected_target_var.set(labels[0])

    def _selected_target_path(self) -> Path:
        sel = self.selected_target_var.get()
        for label, path in getattr(self, "_targets", []):
            if label == sel:
                return path
        raise ValueError("Selecione um destino NSS valido.")

    def _scan(self) -> None:
        self.status_var.set("Procurando bibliotecas...")
        self.set_busy(True)

        def worker():
            return detect_libraries()

        def on_success(libs: list[Pkcs11Library]):
            self.libraries = libs
            for iid in self.libs_tree.get_children():
                self.libs_tree.delete(iid)
            found = 0
            for index, lib in enumerate(libs):
                iid = f"lib-{index}"
                status = "encontrado" if lib.found else "ausente"
                self.libs_tree.insert("", "end", iid=iid, values=(status, lib.label, str(lib.path)))
                if lib.found:
                    found += 1
            self.status_var.set(f"Scan concluido: {found}/{len(libs)} biblioteca(s) encontrada(s).")
            self._refresh_modules()

        def on_error(exc: Exception):
            messagebox.showerror("Falha no scan", str(exc))

        self.run_async(worker, on_success=on_success, on_error=on_error, on_complete=lambda: self.set_busy(False))

    def _on_lib_selected(self, _event=None) -> None:
        sel = self.libs_tree.selection()
        if not sel:
            return
        index = int(sel[0].split("-", 1)[1])
        lib = self.libraries[index]
        if lib.found:
            self.library_path_var.set(str(lib.path))
            self.module_name_var.set(f"{lib.label}")
        else:
            self.library_path_var.set(str(lib.path))
            self.module_name_var.set(lib.label)
            messagebox.showwarning("Biblioteca ausente", f"{lib.label} nao foi encontrada em {lib.path}. Instale o pacote correspondente ou aponte para um caminho manualmente.")

    def _pick_library(self) -> None:
        sel = filedialog.askopenfilename(
            title="Escolha a biblioteca PKCS#11 (.so)",
            initialdir="/usr/lib",
            filetypes=[("Bibliotecas compartilhadas", "*.so *.so.*")],
        )
        if sel:
            self.library_path_var.set(sel)

    def _register(self) -> None:
        try:
            db_path = self._selected_target_path()
        except ValueError as exc:
            messagebox.showerror("Entrada invalida", str(exc))
            return
        name = self.module_name_var.get().strip()
        lib_raw = self.library_path_var.get().strip()
        if not name:
            messagebox.showerror("Entrada invalida", "Defina um nome para o modulo.")
            return
        if not lib_raw:
            messagebox.showerror("Entrada invalida", "Informe o caminho da biblioteca PKCS#11.")
            return
        lib = Path(lib_raw).expanduser()

        self.status_var.set(f"Registrando '{name}' em {db_path}...")
        self.set_busy(True)

        def worker():
            register_module(db_path, name, lib)

        def on_success(_):
            self.status_var.set(f"Modulo '{name}' registrado em {db_path}.")
            messagebox.showinfo("Modulo registrado", f"'{name}' agora esta disponivel em {db_path}.")
            self._refresh_modules()

        def on_error(exc: Exception):
            self.status_var.set(f"Falha: {exc}")
            messagebox.showerror("Falha no registro", str(exc))

        self.run_async(worker, on_success=on_success, on_error=on_error, on_complete=lambda: self.set_busy(False))

    def _unregister(self) -> None:
        try:
            db_path = self._selected_target_path()
        except ValueError as exc:
            messagebox.showerror("Entrada invalida", str(exc))
            return
        name = self.module_name_var.get().strip()
        if not name:
            messagebox.showerror("Entrada invalida", "Defina o nome do modulo a remover.")
            return

        if not messagebox.askyesno("Remover modulo", f"Remover '{name}' do NSS em {db_path}?"):
            return

        self.status_var.set(f"Removendo '{name}' de {db_path}...")
        self.set_busy(True)

        def worker():
            unregister_module(db_path, name)

        def on_success(_):
            self.status_var.set(f"Modulo '{name}' removido de {db_path}.")
            messagebox.showinfo("Modulo removido", f"'{name}' nao esta mais registrado em {db_path}.")
            self._refresh_modules()

        def on_error(exc: Exception):
            self.status_var.set(f"Falha: {exc}")
            messagebox.showerror("Falha na remocao", str(exc))

        self.run_async(worker, on_success=on_success, on_error=on_error, on_complete=lambda: self.set_busy(False))

    def _refresh_modules(self) -> None:
        try:
            db_path = self._selected_target_path()
        except ValueError:
            return
        for iid in self.modules_tree.get_children():
            self.modules_tree.delete(iid)

        def worker():
            return list_registered_modules(db_path)

        def on_success(modules: list[Pkcs11Module]):
            for index, mod in enumerate(modules):
                self.modules_tree.insert("", "end", iid=f"mod-{index}", values=(mod.name, mod.library, str(mod.db_path)))

        def on_error(exc: Exception):
            self.status_var.set(f"Nao consegui listar modulos: {exc}")

        self.run_async(worker, on_success=on_success, on_error=on_error)
