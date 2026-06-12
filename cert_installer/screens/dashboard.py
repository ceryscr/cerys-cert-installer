from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from tkinter import ttk

from cert_installer.screens.base import BaseScreen


@dataclass(slots=True, frozen=True)
class DashboardCard:
    key: str
    title: str
    subtitle: str
    description: str
    cta_text: str
    primary: bool = False


CARDS: tuple[DashboardCard, ...] = (
    DashboardCard(
        key="install",
        title="Instalar certificado",
        subtitle="PFX/P12 -> Chromium, Firefox, trust store",
        description="Importa um arquivo PFX/P12 nas bases NSS dos navegadores e, opcionalmente, confia a cadeia CA no sistema. Faz tambem o diagnostico ICP-Brasil ao final.",
        cta_text="Abrir instalador",
        primary=True,
    ),
    DashboardCard(
        key="manage",
        title="Gerenciar certificados",
        subtitle="Listar, inspecionar e remover",
        description="Lista certificados encontrados no NSS compartilhado do Chromium, nos perfis Firefox e no trust store local. Permite remover selecao multipla.",
        cta_text="Abrir gerenciador",
    ),
    DashboardCard(
        key="convert",
        title="Converter formatos",
        subtitle="PFX <-> PEM, DER, CRT",
        description="Extrai certificado, chave privada e cadeia do PFX. Converte entre PEM e DER. Empacota PEM+chave em um novo PFX assinado.",
        cta_text="Abrir conversor",
    ),
    DashboardCard(
        key="generate",
        title="Gerar CSR / auto-assinado",
        subtitle="Chave RSA/EC + CSR ou X.509",
        description="Gera chave privada (RSA ou EC), pedido de assinatura (CSR) e certificados auto-assinados para testes locais com SAN/DNS.",
        cta_text="Abrir gerador",
    ),
    DashboardCard(
        key="pkcs11",
        title="Smartcard / PKCS#11",
        subtitle="Tokens A3, OpenSC, SafeNet, Watchdata",
        description="Detecta bibliotecas PKCS#11 instaladas (e-CPF/A3, eToken, SafeSign, ProxKey) e registra no NSS do Chromium e perfis Firefox.",
        cta_text="Abrir tokens",
    ),
    DashboardCard(
        key="backup",
        title="Backup e exportacao",
        subtitle="Salvar NSS, exportar para PFX",
        description="Exporta certificados instalados de volta para PFX. Cria backup .tar.gz da base NSS inteira e restaura quando necessario.",
        cta_text="Abrir backup",
    ),
)


class DashboardScreen(BaseScreen):
    title = ""
    subtitle = ""

    def _build(self) -> None:
        self.env_var = tk.StringVar(value="Carregando ambiente...")

        outer = ttk.Frame(self.frame, style="App.TFrame")
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)
        outer.columnconfigure(1, weight=1)
        outer.columnconfigure(2, weight=1)

        env_strip = ttk.Frame(outer, style="PanelAlt.TFrame", padding=18)
        env_strip.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 22))
        env_strip.columnconfigure(0, weight=1)
        env_strip.columnconfigure(1, weight=0)

        ttk.Label(env_strip, text="Ambiente detectado", style="AltMuted.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(env_strip, textvariable=self.env_var, style="AltValue.TLabel", wraplength=900).grid(
            row=1, column=0, sticky="ew", pady=(6, 0)
        )

        for index, card in enumerate(CARDS):
            row = 1 + (index // 3)
            col = index % 3
            self._build_card(outer, card).grid(row=row, column=col, sticky="nsew", padx=(0 if col == 0 else 12, 0), pady=(0, 14))

        self._refresh_env()

    def on_show(self) -> None:
        self._refresh_env()

    def _refresh_env(self) -> None:
        env = self.app.service.describe_environment()
        runtime = (
            "runtime pronto"
            if not env.missing_runtime_commands
            else "faltando: " + ", ".join(env.missing_runtime_commands)
        )
        manager = env.package_manager or "gerenciador desconhecido"
        trust = str(env.trust_store_dir) if env.trust_store_dir else "trust store nao detectado"
        self.env_var.set(
            f"{env.pretty_name} | usuario alvo: {self.app.service.target_user} | "
            f"pacotes: {manager} | trust store: {trust} | {runtime}"
        )

    def _build_card(self, parent: ttk.Frame, card: DashboardCard) -> ttk.Frame:
        container = ttk.Frame(parent, style="Panel.TFrame", padding=22)
        container.columnconfigure(0, weight=1)
        container.rowconfigure(2, weight=1)

        ttk.Label(container, text=card.title, style="CardTitle.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(container, text=card.subtitle, style="CardSubtitle.TLabel").grid(
            row=1, column=0, sticky="w", pady=(4, 12)
        )
        ttk.Label(container, text=card.description, style="Body.TLabel", wraplength=290, justify="left").grid(
            row=2, column=0, sticky="nw"
        )

        style = "Primary.TButton" if card.primary else "Secondary.TButton"
        ttk.Button(
            container,
            text=card.cta_text,
            style=style,
            command=lambda key=card.key: self.app.show_screen(key),
        ).grid(row=3, column=0, sticky="ew", pady=(18, 0))

        return container
