# PyInstaller spec do Cerys Cert Installer v2 para Windows.
# Uso: pyinstaller packaging/build-windows.spec --clean
# Saida: dist/Cerys-CertInstaller.exe + dependencias

# -*- mode: python ; coding: utf-8 -*-
import sys
from pathlib import Path

block_cipher = None

ROOT = Path(SPECPATH).parent  # type: ignore[name-defined]

datas = [
    (str(ROOT / "config.json"), "."),
    (str(ROOT / "assets"), "assets"),
    (str(ROOT / "packaging" / "cerys-cert-installer.svg"), "."),
]

# Inclui os modulos backend reusados pelo v2
hidden_imports = [
    "cert_installer",
    "cert_installer.core",
    "cert_installer.distro",
    "cert_installer.config",
    "cert_installer.conversions",
    "cert_installer.csr",
    "cert_installer.pkcs11",
    "cert_installer.backup",
    "cert_installer_v2",
    "cert_installer_v2.platform.windows",
]

a = Analysis(
    [str(ROOT / "cert_installer_v2" / "app.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Cerys-CertInstaller",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(ROOT / "packaging" / "cerys-cert-installer.ico") if (ROOT / "packaging" / "cerys-cert-installer.ico").exists() else None,
    uac_admin=False,  # elevacao sob demanda via UAC dentro do app
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="Cerys-CertInstaller",
)
