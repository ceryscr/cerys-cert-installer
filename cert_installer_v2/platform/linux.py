from __future__ import annotations

import os
import shutil
import subprocess
import webbrowser
from pathlib import Path
from typing import Callable, Sequence

from cert_installer.core import InstallerService, InstallerError
from cert_installer.distro import detect_distro, distro_pretty_name, runtime_status
from cert_installer_v2.platform.base import (
    PlatformBackend,
    PlatformDescription,
    TrustStoreInfo,
)


class LinuxBackend(PlatformBackend):
    """Backend Linux reusa o servico atual do cert_installer/."""

    def __init__(self) -> None:
        self._project_root = Path(__file__).resolve().parents[2]
        self.service = InstallerService(self._project_root)
        self.distro = detect_distro()

    def describe(self) -> PlatformDescription:
        status = runtime_status()
        env = self.service.describe_environment()

        trust = None
        if self.distro is not None:
            trust = TrustStoreInfo(
                backend_name=f"{self.distro.family}-{'-'.join(self.distro.trust_store_update_command)}",
                path_or_store=str(self.distro.trust_store_dir),
                update_command=self.distro.trust_store_update_command,
                requires_elevation=True,
            )
        return PlatformDescription(
            name=distro_pretty_name(),
            os_family="linux",
            package_manager=self.distro.package_manager if self.distro else "",
            trust_store=trust,
            firefox_profile_root=self.service.firefox_base,
            chromium_nss_db=env.chromium_db_path,
            can_elevate=env.can_elevate,
            missing_commands=status.missing_commands,
        )

    def required_runtime_packages(self) -> list[str]:
        return self.service.required_runtime_packages()

    def tk_runtime_package(self) -> str:
        if self.distro is None:
            return "python3-tk"
        return self.distro.tk_package

    def install_system_packages(
        self, packages: Sequence[str], log: Callable[[str], None]
    ) -> None:
        self.service.install_runtime_dependencies(packages, log)

    def install_trust_anchor(
        self,
        cert_paths: Sequence[Path],
        *,
        name_prefix: str,
        log: Callable[[str], None],
    ) -> None:
        self.service.install_system_certificates(
            cert_paths, name_prefix=name_prefix, log=log
        )

    def remove_trust_anchor(self, identifier: str, log: Callable[[str], None]) -> None:
        path = Path(identifier).expanduser()
        if not path.exists():
            raise InstallerError(f"certificado nao encontrado: {identifier}")
        log(f"Removendo {path} do trust store local")
        command = self.service._privileged_command(["remove-system-certs", str(path)])
        self.service._run(command, timeout=600)

    def list_trust_anchors(self) -> list[dict[str, str]]:
        items: list[dict[str, str]] = []
        for cert in self.service._list_local_system_certificates():
            items.append(
                {
                    "id": str(cert.file_path or ""),
                    "name": cert.display_name,
                    "subject": cert.subject,
                    "issuer": cert.issuer,
                    "not_after": cert.not_after,
                    "expired": "1" if cert.is_expired else "0",
                }
            )
        return items

    def open_url(self, url: str) -> bool:
        if not url:
            return False
        if os.geteuid() == 0:
            if self._open_url_as_target_user(url):
                return True
        try:
            return webbrowser.open(url, new=2)
        except (webbrowser.Error, OSError):
            return False

    def _open_url_as_target_user(self, url: str) -> bool:
        target_user = self.service.target_user
        target_uid = self.service.target_uid
        if not target_user or target_user == "root":
            return False

        env_vars = {
            "DISPLAY": os.environ.get("DISPLAY", ":0"),
            "HOME": str(self.service.target_home),
            "USER": target_user,
            "LOGNAME": target_user,
            "PATH": "/usr/local/bin:/usr/bin:/bin",
            "LANG": os.environ.get("LANG", "C.UTF-8"),
        }
        xauth = os.environ.get("XAUTHORITY", "").strip()
        if xauth and Path(xauth).exists():
            env_vars["XAUTHORITY"] = xauth

        if target_uid is not None:
            runtime_dir = Path(f"/run/user/{target_uid}")
            if runtime_dir.exists():
                env_vars["XDG_RUNTIME_DIR"] = str(runtime_dir)
                bus = runtime_dir / "bus"
                if bus.exists():
                    env_vars["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={bus}"

        opener = next(
            (cmd for cmd in ("xdg-open", "gio", "gnome-open", "kde-open") if shutil.which(cmd)),
            None,
        )
        if opener is None:
            return False
        inner = ["gio", "open", url] if opener == "gio" else [opener, url]
        env_args = [f"{k}={v}" for k, v in env_vars.items()]

        if shutil.which("runuser"):
            cmd = ["runuser", "-u", target_user, "--", "env", *env_args, *inner]
        elif shutil.which("sudo"):
            cmd = ["sudo", "-u", target_user, "--", "env", *env_args, *inner]
        else:
            return False

        try:
            subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
                close_fds=True,
            )
            return True
        except (OSError, FileNotFoundError):
            return False
