from __future__ import annotations

import abc
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Sequence


@dataclass(slots=True)
class TrustStoreInfo:
    backend_name: str  # "debian-ca-certificates", "fedora-update-ca-trust", "windows-cryptoapi", etc.
    path_or_store: str  # path on Linux, "Cert:\LocalMachine\Root" on Windows
    update_command: tuple[str, ...]  # informational
    requires_elevation: bool


@dataclass(slots=True)
class PlatformDescription:
    name: str  # "Linux Mint 22.3", "Windows 11 Pro 22H2"
    os_family: str  # "linux" or "windows"
    package_manager: str  # "apt", "dnf", "zypper", "pacman", "winget", "choco", or ""
    trust_store: TrustStoreInfo | None
    firefox_profile_root: Path
    chromium_nss_db: Path | None  # None on Windows (Chrome uses CryptoAPI)
    can_elevate: bool
    missing_commands: list[str] = field(default_factory=list)


class PlatformBackend(abc.ABC):
    """Backend especifico de plataforma para operacoes que dependem do SO."""

    @abc.abstractmethod
    def describe(self) -> PlatformDescription: ...

    @abc.abstractmethod
    def install_system_packages(self, packages: Sequence[str], log: Callable[[str], None]) -> None: ...

    @abc.abstractmethod
    def install_trust_anchor(
        self,
        cert_paths: Sequence[Path],
        *,
        name_prefix: str,
        log: Callable[[str], None],
    ) -> None: ...

    @abc.abstractmethod
    def remove_trust_anchor(self, identifier: str, log: Callable[[str], None]) -> None: ...

    @abc.abstractmethod
    def list_trust_anchors(self) -> list[dict[str, str]]: ...

    @abc.abstractmethod
    def open_url(self, url: str) -> bool: ...

    @abc.abstractmethod
    def required_runtime_packages(self) -> list[str]: ...

    @abc.abstractmethod
    def tk_runtime_package(self) -> str: ...


def detect_platform() -> str:
    if sys.platform.startswith("linux"):
        return "linux"
    if sys.platform in ("win32", "cygwin"):
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "unknown"


_backend_cache: PlatformBackend | None = None


def get_backend() -> PlatformBackend:
    global _backend_cache
    if _backend_cache is not None:
        return _backend_cache

    platform = detect_platform()
    if platform == "linux":
        from cert_installer_v2.platform.linux import LinuxBackend
        _backend_cache = LinuxBackend()
    elif platform == "windows":
        from cert_installer_v2.platform.windows import WindowsBackend
        _backend_cache = WindowsBackend()
    else:
        raise RuntimeError(
            f"Plataforma '{platform}' nao suportada. Suporte: Linux e Windows."
        )
    return _backend_cache
