from __future__ import annotations

import ctypes
import os
import platform as platform_mod
import shutil
import subprocess
import webbrowser
from pathlib import Path
from typing import Callable, Sequence

from cert_installer.core import InstallerError
from cert_installer_v2.platform.base import (
    PlatformBackend,
    PlatformDescription,
    TrustStoreInfo,
)


class WindowsBackend(PlatformBackend):
    """Backend Windows. Usa certutil.exe (built-in) + PowerShell para CryptoAPI.

    NSS (Firefox + pk12util/certutil do Mozilla) ainda usa o mesmo caminho do Linux,
    mas binarios precisam estar no PATH ou em local conhecido.
    """

    NSS_BIN_DIRS = (
        r"C:\Program Files\NSS\bin",
        r"C:\Program Files (x86)\NSS\bin",
        r"C:\Tools\nss\bin",
    )

    def __init__(self) -> None:
        self._project_root = Path(__file__).resolve().parents[2]
        self.target_user = os.environ.get("USERNAME") or os.environ.get("USER") or ""
        self.target_home = Path(os.environ.get("USERPROFILE") or os.path.expanduser("~"))
        self.firefox_base = self.target_home / "AppData" / "Roaming" / "Mozilla" / "Firefox" / "Profiles"
        self._extend_path_with_nss()

    def _extend_path_with_nss(self) -> None:
        path = os.environ.get("PATH", "")
        for candidate in self.NSS_BIN_DIRS:
            if Path(candidate).exists() and candidate.lower() not in path.lower():
                os.environ["PATH"] = f"{candidate};{path}"
                path = os.environ["PATH"]

    def describe(self) -> PlatformDescription:
        try:
            pretty = f"Windows {platform_mod.release()} {platform_mod.version()}"
        except Exception:
            pretty = "Windows"

        package_manager = ""
        if shutil.which("winget"):
            package_manager = "winget"
        elif shutil.which("choco"):
            package_manager = "choco"

        trust = TrustStoreInfo(
            backend_name="windows-cryptoapi",
            path_or_store="Cert:\\LocalMachine\\Root",
            update_command=("certutil.exe", "-addstore", "Root"),
            requires_elevation=True,
        )

        missing = []
        for cmd in ("openssl", "pk12util", "certutil"):
            if not shutil.which(cmd):
                missing.append(cmd)

        return PlatformDescription(
            name=pretty,
            os_family="windows",
            package_manager=package_manager,
            trust_store=trust,
            firefox_profile_root=self.firefox_base,
            chromium_nss_db=None,
            can_elevate=True,
            missing_commands=missing,
        )

    def required_runtime_packages(self) -> list[str]:
        # winget/choco package IDs (best-effort)
        return ["ShiningLight.OpenSSL", "Mozilla.NSS"]

    def tk_runtime_package(self) -> str:
        return ""  # tkinter ja vem com Python no Windows

    def install_system_packages(
        self, packages: Sequence[str], log: Callable[[str], None]
    ) -> None:
        if shutil.which("winget"):
            log(f"Instalando via winget: {', '.join(packages)}")
            for pkg in packages:
                self._run_elevated(
                    ["winget", "install", "--id", pkg, "--silent", "--accept-package-agreements", "--accept-source-agreements"],
                    log,
                )
            return
        if shutil.which("choco"):
            log(f"Instalando via choco: {', '.join(packages)}")
            self._run_elevated(["choco", "install", "-y", *packages], log)
            return
        raise InstallerError(
            "Nem winget nem choco encontrados. Instale OpenSSL e NSS Tools manualmente "
            "e garanta que estejam no PATH."
        )

    def install_trust_anchor(
        self,
        cert_paths: Sequence[Path],
        *,
        name_prefix: str,
        log: Callable[[str], None],
    ) -> None:
        if not cert_paths:
            raise InstallerError("nenhum certificado informado para o trust store.")
        for cert in cert_paths:
            if not cert.exists():
                raise InstallerError(f"arquivo nao encontrado: {cert}")
            log(f"Adicionando {cert.name} ao 'LocalMachine\\Root' via certutil.exe")
            self._run_elevated(
                ["certutil.exe", "-addstore", "Root", str(cert)],
                log,
            )

    def remove_trust_anchor(self, identifier: str, log: Callable[[str], None]) -> None:
        log(f"Removendo do trust store: {identifier}")
        self._run_elevated(
            ["certutil.exe", "-delstore", "Root", identifier],
            log,
        )

    def list_trust_anchors(self) -> list[dict[str, str]]:
        if not shutil.which("certutil"):
            return []
        try:
            completed = subprocess.run(
                ["certutil.exe", "-store", "Root"],
                capture_output=True,
                text=True,
                timeout=120,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return []
        return self._parse_certutil_store(completed.stdout)

    def _parse_certutil_store(self, output: str) -> list[dict[str, str]]:
        items: list[dict[str, str]] = []
        current: dict[str, str] | None = None
        for line in output.splitlines():
            stripped = line.strip()
            if stripped.startswith("=="):
                if current and current.get("name"):
                    items.append(current)
                current = {"id": "", "name": "", "subject": "", "issuer": "", "not_after": "", "expired": "0"}
                continue
            if current is None:
                continue
            if stripped.startswith("Subject:"):
                current["subject"] = stripped.split(":", 1)[1].strip()
                if not current["name"]:
                    current["name"] = current["subject"]
            elif stripped.startswith("Issuer:"):
                current["issuer"] = stripped.split(":", 1)[1].strip()
            elif "NotAfter" in stripped:
                parts = stripped.split(":", 1)
                if len(parts) == 2:
                    current["not_after"] = parts[1].strip()
            elif stripped.startswith("Serial Number:"):
                current["id"] = stripped.split(":", 1)[1].strip()
        if current and current.get("name"):
            items.append(current)
        return items

    def open_url(self, url: str) -> bool:
        if not url:
            return False
        try:
            os.startfile(url)  # type: ignore[attr-defined]
            return True
        except (OSError, AttributeError):
            pass
        try:
            return webbrowser.open(url, new=2)
        except (webbrowser.Error, OSError):
            return False

    def _is_admin(self) -> bool:
        try:
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except (OSError, AttributeError):
            return False

    def _run_elevated(
        self, command: Sequence[str], log: Callable[[str], None]
    ) -> None:
        if self._is_admin():
            completed = subprocess.run(
                list(command),
                capture_output=True,
                text=True,
                timeout=1800,
                check=False,
            )
            if completed.stdout:
                log(completed.stdout.strip())
            if completed.returncode != 0:
                stderr = completed.stderr.strip() or "comando falhou"
                raise InstallerError(f"{command[0]} falhou: {stderr}")
            return

        # UAC via ShellExecute. powershell -Verb RunAs lanca prompt UAC.
        joined = subprocess.list2cmdline(list(command))
        ps_cmd = [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            f"Start-Process -FilePath cmd.exe -ArgumentList '/c {joined}' -Verb RunAs -Wait",
        ]
        log(f"Solicitando elevacao UAC para: {command[0]}")
        completed = subprocess.run(ps_cmd, capture_output=True, text=True, timeout=1800, check=False)
        if completed.returncode != 0:
            stderr = completed.stderr.strip() or "elevacao cancelada"
            raise InstallerError(f"Elevacao falhou: {stderr}")
