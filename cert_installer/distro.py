from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(slots=True, frozen=True)
class DistroProfile:
    family: str
    pretty_name: str
    package_manager: str
    update_command: tuple[str, ...]
    install_command: tuple[str, ...]
    nss_tools_package: str
    openssl_package: str
    ca_certificates_package: str
    pkcs11_helpers_packages: tuple[str, ...]
    tk_package: str
    trust_store_dir: Path
    trust_store_update_command: tuple[str, ...]
    trust_store_format: str  # "pem-crt" or "pem-anchor"


DEBIAN = DistroProfile(
    family="debian",
    pretty_name="Debian / Ubuntu / Mint",
    package_manager="apt-get",
    update_command=("apt-get", "update"),
    install_command=("apt-get", "install", "-y"),
    nss_tools_package="libnss3-tools",
    openssl_package="openssl",
    ca_certificates_package="ca-certificates",
    pkcs11_helpers_packages=("opensc", "p11-kit", "p11-kit-modules"),
    tk_package="python3-tk",
    trust_store_dir=Path("/usr/local/share/ca-certificates"),
    trust_store_update_command=("update-ca-certificates",),
    trust_store_format="pem-crt",
)


FEDORA = DistroProfile(
    family="fedora",
    pretty_name="Fedora / RHEL / Rocky / Alma",
    package_manager="dnf",
    update_command=("dnf", "makecache", "--refresh"),
    install_command=("dnf", "install", "-y"),
    nss_tools_package="nss-tools",
    openssl_package="openssl",
    ca_certificates_package="ca-certificates",
    pkcs11_helpers_packages=("opensc", "p11-kit", "p11-kit-trust"),
    tk_package="python3-tkinter",
    trust_store_dir=Path("/etc/pki/ca-trust/source/anchors"),
    trust_store_update_command=("update-ca-trust", "extract"),
    trust_store_format="pem-anchor",
)


SUSE = DistroProfile(
    family="suse",
    pretty_name="openSUSE / SLE",
    package_manager="zypper",
    update_command=("zypper", "refresh"),
    install_command=("zypper", "--non-interactive", "install"),
    nss_tools_package="mozilla-nss-tools",
    openssl_package="openssl",
    ca_certificates_package="ca-certificates",
    pkcs11_helpers_packages=("opensc", "p11-kit", "p11-kit-tools"),
    tk_package="python3-tk",
    trust_store_dir=Path("/etc/pki/trust/anchors"),
    trust_store_update_command=("update-ca-certificates",),
    trust_store_format="pem-anchor",
)


ARCH = DistroProfile(
    family="arch",
    pretty_name="Arch / Manjaro / EndeavourOS",
    package_manager="pacman",
    update_command=("pacman", "-Sy"),
    install_command=("pacman", "-S", "--noconfirm", "--needed"),
    nss_tools_package="nss",
    openssl_package="openssl",
    ca_certificates_package="ca-certificates",
    pkcs11_helpers_packages=("opensc", "p11-kit"),
    tk_package="tk",
    trust_store_dir=Path("/etc/ca-certificates/trust-source/anchors"),
    trust_store_update_command=("trust", "extract-compat"),
    trust_store_format="pem-anchor",
)


KNOWN_FAMILIES: dict[str, DistroProfile] = {
    "debian": DEBIAN,
    "ubuntu": DEBIAN,
    "linuxmint": DEBIAN,
    "pop": DEBIAN,
    "elementary": DEBIAN,
    "kali": DEBIAN,
    "raspbian": DEBIAN,
    "fedora": FEDORA,
    "rhel": FEDORA,
    "centos": FEDORA,
    "rocky": FEDORA,
    "almalinux": FEDORA,
    "ol": FEDORA,
    "amzn": FEDORA,
    "opensuse": SUSE,
    "opensuse-leap": SUSE,
    "opensuse-tumbleweed": SUSE,
    "sled": SUSE,
    "sles": SUSE,
    "suse": SUSE,
    "arch": ARCH,
    "manjaro": ARCH,
    "endeavouros": ARCH,
    "garuda": ARCH,
}


def _read_os_release() -> dict[str, str]:
    data: dict[str, str] = {}
    path = Path("/etc/os-release")
    if not path.exists():
        return data
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" not in line or line.startswith("#"):
            continue
        key, value = line.split("=", 1)
        data[key.strip()] = value.strip().strip('"')
    return data


def detect_distro() -> DistroProfile | None:
    os_release = _read_os_release()
    distro_id = os_release.get("ID", "").lower().strip()
    if distro_id in KNOWN_FAMILIES:
        return KNOWN_FAMILIES[distro_id]

    for like in os_release.get("ID_LIKE", "").split():
        like = like.strip().lower()
        if like in KNOWN_FAMILIES:
            return KNOWN_FAMILIES[like]

    if shutil.which("apt-get"):
        return DEBIAN
    if shutil.which("dnf"):
        return FEDORA
    if shutil.which("zypper"):
        return SUSE
    if shutil.which("pacman"):
        return ARCH
    return None


def distro_pretty_name() -> str:
    os_release = _read_os_release()
    return os_release.get("PRETTY_NAME", "Linux")


@dataclass(slots=True)
class RuntimeStatus:
    distro: DistroProfile | None
    pretty_name: str
    missing_commands: list[str] = field(default_factory=list)
    has_pkcs11_helper: bool = False


def required_runtime_commands() -> list[str]:
    return ["openssl", "pk12util", "certutil", "modutil"]


def runtime_status() -> RuntimeStatus:
    profile = detect_distro()
    missing = [cmd for cmd in required_runtime_commands() if not shutil.which(cmd)]
    return RuntimeStatus(
        distro=profile,
        pretty_name=distro_pretty_name(),
        missing_commands=missing,
        has_pkcs11_helper=bool(shutil.which("modutil")),
    )
