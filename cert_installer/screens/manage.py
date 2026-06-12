from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from cert_installer.core import InstalledCertificate, InstallerError
from cert_installer.screens.base import BaseScreen


class ManageScreen(BaseScreen):
    title = "Gerenciar certificados"
    subtitle = "Lista certificados nas bases NSS e no trust store local, com remocao por destino."

    def _build(self) -> None:
        self.nss_password_var = tk.StringVar()
        self.show_passwords_var = tk.BooleanVar(value=False)
        self.manage_hint_var = tk.StringVar(value="Clique em 'Atualizar lista' para escanear os destinos.")
        self.manage_detail_var = tk.StringVar(
            value="Selecione um certificado para ver os detalhes. A remocao apaga o item do destino escolhido."
        )
        self.manage_items: dict[str, InstalledCertificate] = {}
        self.password_entries: list[ttk.Entry] = []

        parent = ttk.Frame(self.frame, style="App.TFrame")
        parent.pack(fill="both", expand=True)
        parent.columnconfigure(0, weight=7)
        parent.columnconfigure(1, weight=5)
        parent.rowconfigure(2, weight=1)

        intro = ttk.Frame(parent, style="PanelAlt.TFrame", padding=18)
        intro.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        intro.columnconfigure(0, weight=1)
        ttk.Label(intro, text="Certificados instalados", style="AltTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            intro,
            text="Lista certificados encontrados no NSS compartilhado, nos perfis Firefox detectados e no trust store local (Debian, Fedora, SUSE, Arch).",
            style="AltBody.TLabel",
            wraplength=1030,
        ).grid(row=1, column=0, sticky="w", pady=(6, 0))

        controls = ttk.Frame(parent, style="Panel.TFrame", padding=18)
        controls.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        controls.columnconfigure(0, weight=1)
        controls.columnconfigure(1, weight=1)
        controls.columnconfigure(2, weight=0)
        controls.columnconfigure(3, weight=0)

        ttk.Label(controls, text="Atualizacao e remocao", style="CardTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(controls, textvariable=self.manage_hint_var, style="Body.TLabel", wraplength=620).grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(6, 12)
        )

        ttk.Label(
            controls,
            text="Senha NSS/Firefox (apenas se voce configurou senha primaria)",
            style="Body.TLabel",
        ).grid(row=2, column=0, sticky="w")
        self.nss_password_entry = ttk.Entry(controls, textvariable=self.nss_password_var, show="*")
        self.nss_password_entry.grid(row=3, column=0, sticky="ew", padx=(0, 12), pady=(4, 0))
        self.password_entries.append(self.nss_password_entry)

        ttk.Checkbutton(
            controls,
            text="Mostrar senhas",
            variable=self.show_passwords_var,
            command=self._toggle_password_fields,
        ).grid(row=3, column=1, sticky="w", pady=(4, 0))

        self.refresh_button = ttk.Button(controls, text="Atualizar lista", style="Secondary.TButton", command=self._refresh)
        self.refresh_button.grid(row=2, column=2, rowspan=2, sticky="ew", padx=(12, 8))

        self.remove_button = ttk.Button(controls, text="Remover selecionado(s)", style="Primary.TButton", command=self._remove_selected)
        self.remove_button.grid(row=2, column=3, rowspan=2, sticky="ew")

        list_panel = ttk.Frame(parent, style="Panel.TFrame", padding=18)
        list_panel.grid(row=2, column=0, sticky="nsew", padx=(0, 10))
        list_panel.columnconfigure(0, weight=1)
        list_panel.rowconfigure(1, weight=1)

        ttk.Label(list_panel, text="Certificados encontrados", style="CardTitle.TLabel").grid(row=0, column=0, sticky="w")

        tree_container = ttk.Frame(list_panel, style="Panel.TFrame")
        tree_container.grid(row=1, column=0, sticky="nsew", pady=(10, 0))
        tree_container.columnconfigure(0, weight=1)
        tree_container.rowconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            tree_container,
            style="Manage.Treeview",
            columns=("source", "name", "trust", "valid_until"),
            show="headings",
            selectmode="extended",
        )
        for col, label, width, stretch in (
            ("source", "Destino", 230, True),
            ("name", "Nome", 280, True),
            ("trust", "Trust", 90, False),
            ("valid_until", "Valido ate", 160, False),
        ):
            self.tree.heading(col, text=label)
            self.tree.column(col, width=width, stretch=stretch, anchor="center" if col == "trust" else "w")
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.tree.bind("<<TreeviewSelect>>", self._on_selection)

        scroll = ttk.Scrollbar(tree_container, orient="vertical", command=self.tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scroll.set)

        detail = ttk.Frame(parent, style="PanelAlt.TFrame", padding=18)
        detail.grid(row=2, column=1, sticky="nsew")
        detail.columnconfigure(0, weight=1)
        detail.rowconfigure(1, weight=1)

        ttk.Label(detail, text="Detalhes do certificado", style="AltTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(detail, textvariable=self.manage_detail_var, style="AltBody.TLabel", wraplength=420, justify="left").grid(
            row=1, column=0, sticky="nw", pady=(10, 0)
        )

    def apply_theme(self, palette) -> None:
        if hasattr(self, "tree"):
            self.tree.tag_configure("expired", background=palette.expired_bg, foreground=palette.expired_fg)

    def on_show(self) -> None:
        if not self.manage_items:
            self._refresh(silent=True)

    def _toggle_password_fields(self) -> None:
        show = "" if self.show_passwords_var.get() else "*"
        for entry in self.password_entries:
            entry.configure(show=show)

    def _set_busy(self, busy: bool) -> None:
        self.set_busy(busy)
        state = "disabled" if busy else "normal"
        for widget in (self.refresh_button, self.remove_button, self.nss_password_entry):
            widget.configure(state=state)

    def _refresh(self, silent: bool = False) -> None:
        if self._busy:
            return
        self._set_busy(True)

        def worker():
            return self.app.service.list_installed_certificates()

        def on_success(items: list[InstalledCertificate]):
            self._populate(items)
            expired = sum(1 for it in items if it.is_expired)
            if items:
                msg = f"{len(items)} certificado(s) encontrado(s)"
                if expired:
                    msg += f", {expired} expirado(s)"
                self.manage_hint_var.set(msg)
            else:
                self.manage_hint_var.set("Nenhum certificado encontrado nas bases NSS detectadas nem no trust store local.")
            if not silent:
                if expired:
                    messagebox.showwarning("Lista atualizada com expirados", f"Foram encontrados {len(items)} certificado(s), sendo {expired} expirado(s).")
                else:
                    messagebox.showinfo("Lista atualizada", f"Foram encontrados {len(items)} certificado(s).")

        def on_error(exc: Exception):
            self.manage_hint_var.set("Nao consegui atualizar a tela de gerenciamento.")
            if not silent:
                messagebox.showerror("Falha ao listar certificados", str(exc))

        self.run_async(worker, on_success=on_success, on_error=on_error, on_complete=lambda: self._set_busy(False))

    def _populate(self, items: list[InstalledCertificate]) -> None:
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        self.manage_items.clear()
        for index, item in enumerate(items):
            iid = f"cert-{index}"
            self.manage_items[iid] = item
            valid_until = (
                f"EXPIRADO | {item.not_after}" if item.is_expired and item.not_after
                else ("EXPIRADO" if item.is_expired else (item.not_after or "-"))
            )
            self.tree.insert(
                "",
                "end",
                iid=iid,
                values=(item.source_label, item.display_name, item.trust_flags or "-", valid_until),
                tags=("expired",) if item.is_expired else (),
            )
        if items:
            first = next(iter(self.manage_items))
            self.tree.selection_set(first)
            self.tree.focus(first)
            self._on_selection()
        else:
            self.manage_detail_var.set("Nenhum certificado foi encontrado. Se voce acabou de instalar um, clique em 'Atualizar lista'.")

    def _on_selection(self, _event=None) -> None:
        sel = self.tree.selection()
        if not sel:
            self.manage_detail_var.set("Selecione um certificado para ver os detalhes.")
            return
        if len(sel) > 1:
            names = [self.manage_items[i].display_name for i in sel[:6] if i in self.manage_items]
            summary = "Selecionados:\n- " + "\n- ".join(names)
            if len(sel) > 6:
                summary += f"\n- ... e mais {len(sel) - 6}"
            self.manage_detail_var.set(summary)
            return
        cert = self.manage_items.get(sel[0])
        if cert is None:
            return
        extra = ""
        if cert.db_path is not None:
            extra = f"Base NSS: {cert.db_path}"
        elif cert.file_path is not None:
            extra = f"Arquivo: {cert.file_path}"
        self.manage_detail_var.set(
            f"Destino: {cert.source_label}\n"
            f"Nome: {cert.display_name}\n"
            f"Status: {'Expirado' if cert.is_expired else 'Valido'}\n"
            f"Assunto: {cert.subject or 'desconhecido'}\n"
            f"Emissor: {cert.issuer or 'desconhecido'}\n"
            f"Valido de: {cert.not_before or '-'}\n"
            f"Valido ate: {cert.not_after or '-'}\n"
            f"Trust flags: {cert.trust_flags or '-'}\n"
            f"SHA-256: {cert.sha256 or '-'}\n"
            f"{extra}"
        )

    def _remove_selected(self) -> None:
        if self._busy:
            return
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Nada selecionado", "Selecione ao menos um certificado para remover.")
            return
        certs = [self.manage_items[i] for i in sel if i in self.manage_items]
        if not certs:
            return
        labels = [f"{c.display_name} ({c.source_label})" for c in certs]
        message = "Confirma a remocao destes certificados?\n\n- " + "\n- ".join(labels[:8])
        if len(labels) > 8:
            message += f"\n- ... e mais {len(labels) - 8}"
        message += "\n\nEssa acao nao pode ser desfeita."
        if not messagebox.askyesno("Remover certificados", message):
            return

        nss_password = self.nss_password_var.get()
        self._set_busy(True)

        def worker():
            successes: list[str] = []
            errors: list[str] = []
            for cert in certs:
                try:
                    self.app.service.remove_installed_certificate(cert, nss_password)
                    successes.append(f"{cert.display_name} ({cert.source_label})")
                except InstallerError as exc:
                    errors.append(f"{cert.display_name}: {exc}")
            return successes, errors

        def on_success(payload):
            successes, errors = payload
            sections = []
            if successes:
                sections.append("Removidos:\n- " + "\n- ".join(successes))
            if errors:
                sections.append("Erros:\n- " + "\n- ".join(errors))
            msg = "\n\n".join(sections) if sections else "Nenhum certificado foi removido."
            if errors:
                messagebox.showwarning("Remocao com pendencias", msg)
            else:
                messagebox.showinfo("Remocao concluida", msg)
            self._refresh(silent=True)

        def on_error(exc: Exception):
            messagebox.showerror("Falha na remocao", str(exc))

        self.run_async(worker, on_success=on_success, on_error=on_error, on_complete=lambda: self._set_busy(False))
