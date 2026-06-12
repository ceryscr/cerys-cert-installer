# Cerys Cert Installer v2

UI moderna em **PySide6 (Qt)** rodando lado-a-lado com a v1 (Tk). Cross-platform:
**Linux** (Debian, Fedora, SUSE, Arch) e **Windows** (10/11) com paridade de features.

## Por que v2

- Visual refinado, tipografia decente (Inter / Segoe UI / SF Pro), cantos arredondados, hover states, badges semanticos.
- Widgets nativos Qt no lugar de Tk: scrollbars que funcionam, comboboxes modernos, tabelas com headers, splitters arrastaveis.
- Mesmo backend da v1: `cert_installer/core.py`, `distro.py`, `conversions.py`, `csr.py`, `pkcs11.py`, `backup.py` sao reutilizados sem mudancas.
- Abstracao de plataforma (`cert_installer_v2/platform/`) com backend Linux e Windows.

## Rodar (Linux)

```bash
./run-v2.sh
```

O launcher:
1. Instala PySide6 via `pip --user` se faltar (~80MB no primeiro run)
2. Libera `xhost +SI:localuser:root` (pra X passar pelo pkexec) e revoga ao sair
3. Eleva via pkexec/sudo
4. Roda `python3 -m cert_installer_v2.app`

## Rodar (Windows)

Pre-requisitos: Python 3.10+ no PATH (`python --version`).

```cmd
run-v2.bat
```

O .bat instala PySide6 via pip se faltar. Para operacoes que precisam de
administrador (instalar trust anchor, instalar pacotes via winget), o app pede
UAC sob demanda — voce pode rodar sem elevacao para o resto.

## Stack visual

- **Framework**: PySide6 (Qt 6) — LGPL, livre para uso comercial
- **Theming**: QSS (CSS-like) em [theme.py](theme.py)
- **Tipografia**: Inter / Segoe UI Variable / Cantarell / system stack
- **Paleta**: dark (azul-marinho profundo + teal Cerys) e light (off-white + teal escuro)
- **Toggle**: botao no header. Preferencia salva em `~/.config/cerys-cert-installer/preferences.json` chave `theme_v2`.

## Estrutura

```
cert_installer_v2/
├── app.py                  # MainWindow, screen manager, theming
├── theme.py                # Palette (dataclass) + build_qss()
├── platform/
│   ├── base.py             # PlatformBackend abstrato
│   ├── linux.py            # Reusa InstallerService + root_helper.sh
│   └── windows.py          # certutil.exe + PowerShell UAC + winget/choco
├── widgets/
│   ├── card.py             # DashboardCard, InfoCard, StatusBadge
│   ├── header.py           # Header com breadcrumb + back + theme toggle
│   ├── sidebar.py          # Sidebar com brand, nav, banner 250x250, CTA
│   └── async_worker.py     # QThread wrapper com sinais success/error/finished
└── views/
    ├── base.py             # BaseView (lifecycle + run_async)
    ├── dashboard.py        # Cards do menu inicial + env detection
    ├── install.py          # Fluxo PFX -> NSS + trust store + ICP diagnostico
    ├── manage.py           # Tabela de certificados instalados + remocao
    ├── convert.py          # PFX <-> PEM, DER <-> PEM
    ├── generate.py         # CSR + auto-assinado (RSA/EC)
    ├── pkcs11.py           # Smartcard / PKCS#11 + modutil
    └── backup.py           # Backup/restore NSS + export PFX
```

## Diferencas de plataforma

| Operacao                  | Linux (LinuxBackend)                                | Windows (WindowsBackend)                   |
|---------------------------|------------------------------------------------------|--------------------------------------------|
| Detectar SO               | `/etc/os-release` + `distro.py`                     | `platform.release()` + `platform.version()` |
| Gerenciador de pacotes    | apt / dnf / zypper / pacman                         | winget / choco                             |
| Trust store               | `update-ca-certificates` / `update-ca-trust`        | `certutil.exe -addstore Root`              |
| Elevacao                  | pkexec / sudo                                        | UAC via `Start-Process -Verb RunAs`        |
| NSS Chromium              | `~/.local/share/pki/nssdb` (Chrome usa NSS)         | n/a (Chrome usa Windows CryptoAPI)         |
| Firefox profile           | `~/.mozilla/firefox/`                                | `%APPDATA%\Mozilla\Firefox\Profiles\`      |
| Abrir URL                 | `xdg-open` (como user via runuser/sudo se root)     | `os.startfile()` ou `webbrowser.open`      |

## Build Windows distribuivel

Pre-req: PyInstaller (`pip install pyinstaller`).

```powershell
.\packaging\build-windows.ps1
```

Saida:
- `dist/Cerys-CertInstaller/Cerys-CertInstaller.exe` — executavel + DLLs
- `dist/Cerys-CertInstaller.zip` — distribuivel zip

Para um installer .exe mais polido, use **NSIS**:
```bash
makensis packaging/installer.nsi   # (script NSIS — opcional, nao incluido ainda)
```

Ou converter para **MSIX**:
```powershell
.\MSIX Packaging Tool
```

## V1 (Tk) continua funcionando

O codigo Tk da v1 nao foi tocado:
- `./run.sh` ainda sobe a v1
- `cert_installer/screens/` da v1 fica intacto
- Backend (`cert_installer/core.py` etc.) e compartilhado

Quando a v2 estiver validada, basta apontar `run.sh` para `cert_installer_v2.app`
ou remover a v1.
