# Cerys Cert Installer

Suite local para gerenciar certificados digitais em Linux. Funciona em distros
Debian-like, Fedora-like, openSUSE e Arch, com a mesma interface.

Site oficial: https://www.cerys.com.br/

## O que faz

Dashboard com cards para cada area da suite:

1. **Instalar certificado** - PFX/P12 -> Chromium/Chrome/Brave/Vivaldi, perfis Firefox e trust store do sistema. Diagnostico ICP-Brasil automatico ao final.
2. **Gerenciar certificados** - lista o que esta nas bases NSS e no trust store local, com remocao por destino e destaque de expirados.
3. **Converter formatos** - extrai certificado, chave privada e cadeia de um PFX. Empacota PEM+chave de volta em PFX. Converte X.509/chaves/CSR entre PEM e DER.
4. **Gerar CSR / auto-assinado** - cria chave RSA ou EC, gera pedido de assinatura (CSR) e certificados auto-assinados com SAN/DNS para testes locais.
5. **Smartcard / PKCS#11** - detecta bibliotecas comuns (OpenSC, eToken, SafeNet, SafeSign, Watchdata, Gemalto, Coolkey) e registra no NSS dos navegadores via `modutil`.
6. **Backup e exportacao** - exporta certificados instalados de volta para PFX (`pk12util -o`), faz backup `.tar.gz` da base NSS escolhida e restaura quando precisar.

Mais: tema claro/escuro (toggle no topo direito, preferencia salva por usuario),
sidebar de marca configuravel (`config.json`) com banner 250x250 e CTA de venda,
elevacao unica via pkexec/sudo para evitar prompts no meio do fluxo.

## Distros suportadas

| Familia        | Gerenciador      | Pacote NSS              | Trust store                                  |
|----------------|------------------|-------------------------|----------------------------------------------|
| Debian/Mint/Ubuntu/Pop! | `apt-get`   | `libnss3-tools`         | `/usr/local/share/ca-certificates` + `update-ca-certificates` |
| Fedora/RHEL/Rocky/Alma  | `dnf`       | `nss-tools`             | `/etc/pki/ca-trust/source/anchors` + `update-ca-trust extract` |
| openSUSE/SLE            | `zypper`    | `mozilla-nss-tools`     | `/etc/pki/trust/anchors` + `update-ca-certificates` |
| Arch/Manjaro/Endeavour  | `pacman`    | `nss`                   | `/etc/ca-certificates/trust-source/anchors` + `trust extract-compat` |

A deteccao e automatica via `/etc/os-release` + presenca dos binarios. O nome
correto do pacote `python3-tk` (ou `python3-tkinter`/`tk`) e escolhido pelo
[run.sh](run.sh) na hora de subir o app.

## Como rodar (sem instalar)

```bash
./run.sh
```

O `run.sh` sobe a **interface v2 (Qt/PySide6)**: seletor de arquivo nativo do
sistema e **arrastar-e-soltar** o certificado direto na janela. Ele pede
privilegio uma vez na abertura, libera o display X para root via
`xhost +SI:localuser:root` (revoga no exit), instala o PySide6 pelo gerenciador
da distro se faltar (`python3-pyside6.qtwidgets` no apt, etc.) e sobe o app ja
elevado.

> A interface antiga em Tk continua disponivel em `./run-v1.sh` (instala o
> tkinter se faltar). `./run-v2.sh` chama a v2 explicitamente; `run.sh` e um
> atalho para ela.

## Como instalar (sistema do usuario)

Existem tres opcoes de empacotamento em [packaging/](packaging/):

### 1. tar.gz universal (recomendado para distros sem packaging custom)

```bash
./packaging/build-tarball.sh
# saida: dist/cerys-cert-installer-<versao>.tar.gz

# no destino:
tar -xzf cerys-cert-installer-*.tar.gz
cd cerys-cert-installer-*/
./packaging/install.sh           # instala em ~/.local/share/cerys-cert-installer
./packaging/install.sh uninstall # remove
```

O `install.sh` detecta a distro, instala dependencias com o gerenciador certo,
copia o app para `~/.local/share/cerys-cert-installer`, cria launcher em
`~/.local/bin/cerys-cert-installer` e um `.desktop` em
`~/.local/share/applications/` com o icone SVG.

### 2. AppImage

```bash
./packaging/build-appimage.sh
# saida: dist/Cerys-CertInstaller-<versao>-<arch>.AppImage
```

O script baixa `appimagetool` se nao estiver presente, monta o `AppDir`
(cert_installer + run.sh + helper + config + assets), copia o `AppRun` e gera
o `.AppImage` executavel. O Python ainda vem do host (depende de `python3 + tk`
estarem disponiveis). Para um AppImage *totalmente* self-contained com Python
embutido, use [python-appimage](https://github.com/niess/python-appimage) ou
linuxdeploy-plugin-conda em cima do `AppDir` gerado.

### 3. Rodar direto da pasta

Sem instalar nada no sistema: `./run.sh` na pasta extraida.

## Personalizacao (whitelabel via `config.json`)

Todos os textos, links, banner e cor primaria sao lidos de
[config.json](config.json). Defaults apontam para Cerys / www.cerys.com.br.

```jsonc
{
  "brand": {
    "name": "Cerys",
    "tagline": "certificate installer",
    "site_url": "https://www.cerys.com.br/",
    "site_label": "www.cerys.com.br",
    "app_title": "Cerys Cert Installer",
    "hero_title": "Instalador local de certificado PFX",
    "hero_subtitle": "...",
    "powered_by": "Powered by Cerys - www.cerys.com.br"
  },
  "banner": {
    "image_path": "assets/banner.png",  // PNG/GIF 250x250
    "cta_text": "Comprar certificado",
    "cta_url": "https://www.cerys.com.br/",
    "placeholder_title": "Novos certificados",
    "placeholder_subtitle": "e-CPF, e-CNPJ, NF-e, A1 e A3",
    "placeholder_footer": "www.cerys.com.br"
  },
  "theme": {
    "default": "dark",          // "dark" ou "light"
    "primary_color": "#14B8A6"  // cor de destaque (botoes, chip, placeholder)
  }
}
```

Override por env: `CERYS_CONFIG=/caminho/meu-config.json ./run.sh`

### Banner 250x250

Coloque um arquivo `assets/banner.png` (PNG ou GIF, 250x250). O Tk 8.6+ carrega
nativamente sem Pillow. Se nao houver banner, o app desenha um placeholder com
nome da marca, titulo e subtitulo configuraveis.

### Tema claro/escuro

Toggle no topo direito. Preferencia salva em
`~/.config/cerys-cert-installer/preferences.json`. Default vem de
`theme.default`. A cor primaria afeta botoes, chip da marca e placeholder do
banner.

## Estrutura

```
certificate-installer/
├── cert_installer/
│   ├── app.py            # AppShell + screen manager
│   ├── core.py           # InstallerService (PFX, NSS, trust store)
│   ├── distro.py         # detecao apt/dnf/zypper/pacman + paths por distro
│   ├── conversions.py    # PFX <-> PEM, DER <-> PEM
│   ├── csr.py            # chave + CSR + auto-assinado
│   ├── pkcs11.py         # detecao + registro de modulos no NSS
│   ├── backup.py         # backup/restore NSS + export para PFX
│   ├── config.py         # leitura de config.json + preferencias
│   ├── theme.py          # paletas dark/light + estilos ttk
│   └── screens/
│       ├── base.py
│       ├── dashboard.py
│       ├── install.py
│       ├── manage.py
│       ├── convert.py
│       ├── generate.py
│       ├── pkcs11.py
│       └── backup.py
├── packaging/
│   ├── install.sh                  # instalador universal (apt/dnf/zypper/pacman)
│   ├── build-tarball.sh            # gera dist/cerys-cert-installer-VERSAO.tar.gz
│   ├── build-appimage.sh           # gera dist/Cerys-CertInstaller-VERSAO-ARCH.AppImage
│   ├── AppRun
│   ├── cerys-cert-installer.desktop
│   └── cerys-cert-installer.svg
├── assets/
│   └── (banner.png opcional)
├── config.json
├── root_helper.sh
├── run.sh
├── README.md
└── PLANEJAMENTO.md
```

## Observacoes de seguranca

- Senhas (PFX, NSS, chave privada exportada) passam por arquivos temporarios
  modo `0600`, nunca por linha de comando.
- Helper privilegiado isolado em `root_helper.sh` com whitelisting de caminhos
  na remocao do trust store.
- Operacoes NSS/Firefox sao executadas com o usuario alvo preservado (`runuser`
  / `sudo -u`) para nao sujar permissoes do `HOME` com arquivos de root.
- Backup/restore do NSS rejeita arquivos `.tar.gz` com caminhos suspeitos
  (`..` ou paths com `/`).
