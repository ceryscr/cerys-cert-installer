from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
)

from cert_installer_v2.views.base import BaseView
from cert_installer_v2.widgets.card import DashboardCard, StatusBadge


CARDS = (
    ("install",   "Instalar certificado",   "PFX/P12 -> Chromium, Firefox, trust store",   "Importa um arquivo PFX/P12 nas bases NSS dos navegadores e, opcionalmente, confia a cadeia CA no sistema. Faz tambem o diagnostico ICP-Brasil ao final.",   "Abrir instalador",  True),
    ("manage",    "Gerenciar certificados", "Listar, inspecionar e remover",               "Lista certificados encontrados no NSS compartilhado, perfis Firefox e trust store local. Permite remover varios de uma vez.",                                "Abrir gerenciador",  False),
    ("convert",   "Converter formatos",     "PFX <-> PEM, DER, CRT",                       "Extrai certificado, chave privada e cadeia do PFX. Converte entre PEM e DER. Empacota PEM+chave em um novo PFX assinado.",                                "Abrir conversor",   False),
    ("generate",  "Gerar CSR / auto-assinado", "Chave RSA/EC + CSR ou X.509",              "Gera chave privada (RSA ou EC), pedido de assinatura (CSR) e certificados auto-assinados para testes locais com SAN/DNS.",                              "Abrir gerador",     False),
    ("pkcs11",    "Smartcard / PKCS#11",    "Tokens A3, OpenSC, SafeNet, Watchdata",       "Detecta bibliotecas PKCS#11 instaladas (e-CPF/A3, eToken, SafeSign, ProxKey) e registra no NSS do Chromium e perfis Firefox.",                       "Abrir tokens",      False),
    ("backup",    "Backup e exportacao",    "Salvar NSS, exportar para PFX",               "Exporta certificados instalados de volta para PFX. Cria backup .tar.gz da base NSS inteira e restaura quando necessario.",                              "Abrir backup",      False),
)


class DashboardView(BaseView):
    title = "Painel"
    subtitle = ""
    nav_key = "dashboard"
    # Cards sao clicaveis; nao tornar o texto selecionavel para nao roubar o clique.
    make_text_selectable = False

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 0, 32, 32)
        layout.setSpacing(20)

        # --- Env strip ---
        self.env_card = QFrame()
        self.env_card.setProperty("class", "card")
        env_layout = QVBoxLayout(self.env_card)
        env_layout.setContentsMargins(20, 16, 20, 16)
        env_layout.setSpacing(8)

        env_top = QHBoxLayout()
        env_top.setSpacing(8)
        env_label = QLabel("Ambiente detectado")
        env_label.setProperty("class", "muted")
        env_label.setStyleSheet("font-size: 11px; font-weight: 600; letter-spacing: 1px;")
        env_top.addWidget(env_label)
        env_top.addStretch()

        self.runtime_badge = StatusBadge("runtime", "ok")
        env_top.addWidget(self.runtime_badge)
        env_layout.addLayout(env_top)

        self.env_value = QLabel("Carregando ambiente...")
        self.env_value.setProperty("class", "h3")
        self.env_value.setWordWrap(True)
        self.env_value.setStyleSheet("font-size: 13px; font-weight: 600;")
        env_layout.addWidget(self.env_value)

        self.env_details = QLabel("")
        self.env_details.setProperty("class", "muted")
        self.env_details.setWordWrap(True)
        self.env_details.setStyleSheet("font-size: 12px;")
        env_layout.addWidget(self.env_details)

        layout.addWidget(self.env_card)

        # --- Greeting ---
        greeting = QLabel("O que voce quer fazer agora?")
        greeting.setProperty("class", "h2")
        layout.addWidget(greeting)

        # --- Grid de cards ---
        grid_wrap = QFrame()
        grid_wrap.setStyleSheet("background: transparent;")
        grid = QGridLayout(grid_wrap)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(16)

        for index, (key, title, subtitle, description, cta, primary) in enumerate(CARDS):
            card = DashboardCard(
                key=key,
                title=title,
                subtitle=subtitle,
                description=description,
                cta_text=cta,
                primary=primary,
            )
            card.activated.connect(self.window_ref.show_view)
            row = index // 3
            col = index % 3
            grid.addWidget(card, row, col)

        for col in range(3):
            grid.setColumnStretch(col, 1)

        layout.addWidget(grid_wrap)
        layout.addStretch()

    def on_show(self) -> None:
        self._refresh_env()

    def _refresh_env(self) -> None:
        def worker():
            return self.backend.describe()

        def on_success(desc):
            mgr = desc.package_manager or "—"
            trust = desc.trust_store.path_or_store if desc.trust_store else "—"
            chromium = str(desc.chromium_nss_db) if desc.chromium_nss_db else "n/a (CryptoAPI nativo)"
            self.env_value.setText(desc.name)
            details = (
                f"Gerenciador: {mgr}    Trust store: {trust}    "
                f"NSS Chromium: {chromium}"
            )
            self.env_details.setText(details)
            if desc.missing_commands:
                self.runtime_badge.setText(f"faltando {len(desc.missing_commands)}")
                self.runtime_badge.set_level("warn")
            else:
                self.runtime_badge.setText("runtime ok")
                self.runtime_badge.set_level("ok")

        def on_error(_exc):
            self.env_value.setText("Nao consegui detectar ambiente.")
            self.runtime_badge.setText("erro")
            self.runtime_badge.set_level("danger")

        self.run_async(worker, on_success=on_success, on_error=on_error)
