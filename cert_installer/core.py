from __future__ import annotations

import configparser
import contextlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterator, Sequence

from cert_installer.distro import DistroProfile, detect_distro, distro_pretty_name

try:
    import pwd  # POSIX-only
except ImportError:  # Windows
    pwd = None  # type: ignore[assignment]


CERT_BLOCK_RE = re.compile(
    r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----",
    re.DOTALL,
)


class InstallerError(RuntimeError):
    """Base exception for installer failures."""


class CommandFailure(InstallerError):
    def __init__(
        self,
        message: str,
        *,
        command: Sequence[str],
        returncode: int,
        stdout: str,
        stderr: str,
    ) -> None:
        super().__init__(message)
        self.command = list(command)
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr

    def __str__(self) -> str:
        parts = [super().__str__()]
        if self.stderr.strip():
            parts.append(self.stderr.strip())
        elif self.stdout.strip():
            parts.append(self.stdout.strip())
        return " | ".join(parts)


class PrivilegeError(InstallerError):
    """Raised when privilege escalation is not available."""


class UnsupportedSystemError(InstallerError):
    """Raised when the current distro is outside the supported path."""


class NoCertificateChainError(InstallerError):
    """Raised when the PFX does not contain CA certificates."""


@dataclass(slots=True)
class FirefoxProfile:
    name: str
    path: Path
    is_default: bool = False


@dataclass(slots=True)
class EnvironmentInfo:
    pretty_name: str
    distro_id: str
    id_like: tuple[str, ...]
    supports_apt: bool
    can_elevate: bool
    chromium_db_path: Path
    firefox_profiles: list[FirefoxProfile]
    missing_runtime_commands: list[str]
    distro_profile: DistroProfile | None = None
    package_manager: str = ""
    trust_store_dir: Path | None = None


@dataclass(slots=True)
class CertificateProbe:
    subject: str
    issuer: str
    not_before: str
    not_after: str
    uses_legacy_openssl: bool
    is_expired: bool = False
    sha256: str = ""


@dataclass(slots=True)
class InstalledCertificate:
    source_kind: str
    source_id: str
    source_label: str
    display_name: str
    subject: str
    issuer: str
    not_before: str
    not_after: str
    sha256: str
    is_expired: bool = False
    trust_flags: str = ""
    db_path: Path | None = None
    file_path: Path | None = None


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


def _slugify(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip("-")
    return slug or "cerys-cert"


def _parse_certificate_datetime(value: str) -> datetime | None:
    normalized = re.sub(r"\s+", " ", value.strip())
    if not normalized:
        return None

    for fmt in ("%b %d %H:%M:%S %Y %Z",):
        try:
            parsed = datetime.strptime(normalized, fmt)
            return parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def _is_certificate_expired(value: str) -> bool:
    parsed = _parse_certificate_datetime(value)
    if parsed is None:
        return False
    return parsed <= datetime.now(timezone.utc)


@contextlib.contextmanager
def secret_file(
    secret: str,
    *,
    uid: int | None = None,
    gid: int | None = None,
) -> Iterator[Path]:
    fd, raw_path = tempfile.mkstemp(prefix="cerys-secret-", text=True)
    path = Path(raw_path)
    try:
        os.write(fd, secret.encode("utf-8"))
        os.close(fd)
        if (uid is not None or gid is not None) and hasattr(os, "chown"):
            os.chown(path, -1 if uid is None else uid, -1 if gid is None else gid)
        path.chmod(0o600)
        yield path
    finally:
        with contextlib.suppress(FileNotFoundError):
            path.unlink()


def _is_root() -> bool:
    """Cross-platform 'sou root/admin?' check."""
    if hasattr(os, "geteuid"):
        return os.geteuid() == 0  # type: ignore[attr-defined]
    return False


def _extract_cert_blocks(pem_text: str) -> list[str]:
    return [match.group(0).strip() for match in CERT_BLOCK_RE.finditer(pem_text)]


class InstallerService:
    def __init__(self, project_root: Path) -> None:
        self.project_root = project_root
        self.root_helper = project_root / "root_helper.sh"
        target_home = os.environ.get("CERYS_TARGET_HOME")
        self.target_home = Path(target_home).expanduser() if target_home else Path.home()
        self.target_user = (
            os.environ.get("CERYS_TARGET_USER")
            or os.environ.get("USER")
            or os.environ.get("USERNAME")
            or "usuario"
        )
        self.firefox_base = self._detect_firefox_base()
        self.distro: DistroProfile | None = detect_distro()
        local_ca_dir = os.environ.get("CERYS_LOCAL_CA_DIR")
        if local_ca_dir:
            self.local_ca_dir = Path(local_ca_dir).expanduser()
        elif self.distro is not None:
            self.local_ca_dir = self.distro.trust_store_dir
        elif sys.platform.startswith("win"):
            self.local_ca_dir = Path("")  # n/a (CryptoAPI)
        else:
            self.local_ca_dir = Path("/usr/local/share/ca-certificates")
        user_info = None
        if pwd is not None:
            try:
                user_info = pwd.getpwnam(self.target_user)
            except KeyError:
                user_info = None
        self.target_uid = user_info.pw_uid if user_info else None
        self.target_gid = user_info.pw_gid if user_info else None

    def _detect_firefox_base(self) -> Path:
        if sys.platform.startswith("win"):
            appdata = os.environ.get("APPDATA")
            if appdata:
                return Path(appdata) / "Mozilla" / "Firefox"
            return self.target_home / "AppData" / "Roaming" / "Mozilla" / "Firefox"
        if sys.platform == "darwin":
            return self.target_home / "Library" / "Application Support" / "Firefox"
        return self.target_home / ".mozilla" / "firefox"

    def describe_environment(self) -> EnvironmentInfo:
        os_release = _read_os_release()
        distro_id = os_release.get("ID", "").lower()
        id_like = tuple(
            item.strip().lower()
            for item in os_release.get("ID_LIKE", "").split()
            if item.strip()
        )
        supports_pkg = self.distro is not None and bool(shutil.which(self.distro.package_manager.split()[0]))
        return EnvironmentInfo(
            pretty_name=distro_pretty_name(),
            distro_id=distro_id,
            id_like=id_like,
            supports_apt=supports_pkg,
            can_elevate=(_is_root())
            or bool(shutil.which("pkexec"))
            or bool(shutil.which("sudo")),
            chromium_db_path=self.chromium_db_path(),
            firefox_profiles=self.list_firefox_profiles(),
            missing_runtime_commands=self.missing_runtime_commands(),
            distro_profile=self.distro,
            package_manager=self.distro.package_manager if self.distro else "",
            trust_store_dir=self.distro.trust_store_dir if self.distro else None,
        )

    def required_runtime_packages(self) -> list[str]:
        if self.distro is None:
            return ["openssl"]
        return [
            self.distro.nss_tools_package,
            self.distro.openssl_package,
            self.distro.ca_certificates_package,
        ]

    def chromium_db_path(self) -> Path:
        if sys.platform.startswith("win") or sys.platform == "darwin":
            # Chrome/Brave/Edge usam CryptoAPI no Windows e Keychain no macOS,
            # nao tem NSS DB compartilhada gerenciada pelo nosso fluxo.
            return Path("")
        legacy_path = self.target_home / ".pki" / "nssdb"
        if legacy_path.exists():
            return legacy_path
        return self.target_home / ".local" / "share" / "pki" / "nssdb"

    def list_firefox_profiles(self) -> list[FirefoxProfile]:
        profiles_ini = self.firefox_base / "profiles.ini"
        installs_ini = self.firefox_base / "installs.ini"
        if not profiles_ini.exists():
            return []

        parser = configparser.RawConfigParser()
        parser.read(profiles_ini, encoding="utf-8")

        default_paths: set[str] = set()
        for section in parser.sections():
            if section.startswith("Install"):
                default_path = parser.get(section, "Default", fallback="").strip()
                if default_path:
                    default_paths.add(default_path)

        if installs_ini.exists():
            installs_parser = configparser.RawConfigParser()
            installs_parser.read(installs_ini, encoding="utf-8")
            for section in installs_parser.sections():
                default_path = installs_parser.get(section, "Default", fallback="").strip()
                if default_path:
                    default_paths.add(default_path)

        profiles: list[FirefoxProfile] = []
        for section in parser.sections():
            if not section.startswith("Profile"):
                continue

            name = parser.get(section, "Name", fallback=section)
            relative = parser.get(section, "IsRelative", fallback="1") == "1"
            raw_path = parser.get(section, "Path", fallback="").strip()
            if not raw_path:
                continue

            path = (self.firefox_base / raw_path) if relative else Path(raw_path).expanduser()
            is_default = (
                parser.get(section, "Default", fallback="0") == "1"
                or raw_path in default_paths
                or path.name in default_paths
            )
            profiles.append(FirefoxProfile(name=name, path=path, is_default=is_default))

        profiles.sort(key=lambda profile: (not profile.is_default, profile.name.lower()))
        return profiles

    def missing_runtime_commands(self) -> list[str]:
        required = ["openssl", "pk12util", "certutil"]
        return [command for command in required if not shutil.which(command)]

    def require_runtime_commands(self) -> None:
        missing = self.missing_runtime_commands()
        if missing:
            joined = ", ".join(missing)
            raise InstallerError(
                "faltam dependencias de linha de comando: "
                f"{joined}. Marque a instalacao de dependencias e tente de novo."
            )

    def install_runtime_dependencies(self, packages: Sequence[str], log: Callable[[str], None]) -> None:
        if not packages:
            return
        env = self.describe_environment()
        if not env.supports_apt:
            raise UnsupportedSystemError(
                f"{env.pretty_name} nao tem um gerenciador de pacotes suportado (apt/dnf/zypper/pacman)."
            )
        if not env.can_elevate:
            raise PrivilegeError("nao encontrei pkexec ou sudo para elevar privilegios.")

        command = self._privileged_command(["install-apt-packages", *packages])
        log(f"Instalando dependencias do sistema ({env.package_manager}): {', '.join(packages)}")
        self._run(command, timeout=1800)

    def probe_certificate(self, pfx_path: Path, password: str) -> CertificateProbe:
        if not pfx_path.exists():
            raise InstallerError(f"arquivo PFX/P12 nao encontrado: {pfx_path}")

        with secret_file(password) as pfx_secret:
            with tempfile.TemporaryDirectory(prefix="cerys-pfx-probe-") as temp_dir_raw:
                temp_dir = Path(temp_dir_raw)
                export_path = temp_dir / "client-cert.pem"
                last_error: CommandFailure | None = None

                for use_legacy in (False, True):
                    command = [
                        "openssl",
                        "pkcs12",
                    ]
                    if use_legacy:
                        command.append("-legacy")
                    command.extend(
                        [
                            "-in",
                            str(pfx_path),
                            "-clcerts",
                            "-nokeys",
                            "-passin",
                            f"file:{pfx_secret}",
                            "-out",
                            str(export_path),
                        ]
                    )

                    try:
                        self._run(command)
                    except CommandFailure as exc:
                        last_error = exc
                        continue

                    pem_text = export_path.read_text(encoding="utf-8")
                    cert_blocks = _extract_cert_blocks(pem_text)
                    if not cert_blocks:
                        last_error = CommandFailure(
                            "o arquivo nao trouxe um certificado de cliente legivel",
                            command=command,
                            returncode=1,
                            stdout="",
                            stderr="nenhum bloco PEM foi extraido",
                        )
                        continue

                    pure_cert_path = temp_dir / "parsed-client-cert.pem"
                    pure_cert_path.write_text(cert_blocks[0] + "\n", encoding="utf-8")
                    meta = self._run(
                        [
                            "openssl",
                            "x509",
                            "-in",
                            str(pure_cert_path),
                            "-noout",
                            "-subject",
                            "-issuer",
                            "-dates",
                            "-fingerprint",
                            "-sha256",
                            "-nameopt",
                            "RFC2253",
                        ]
                    )
                    parsed = self._parse_x509_lines(meta.stdout)
                    return CertificateProbe(
                        subject=parsed.get("subject", "desconhecido"),
                        issuer=parsed.get("issuer", "desconhecido"),
                        not_before=parsed.get("notbefore", "desconhecido"),
                        not_after=parsed.get("notafter", "desconhecido"),
                        uses_legacy_openssl=use_legacy,
                        is_expired=_is_certificate_expired(parsed.get("notafter", "")),
                        sha256=parsed.get("sha256 fingerprint", ""),
                    )

                if last_error is None:
                    raise InstallerError("nao foi possivel ler o certificado informado.")
                raise InstallerError(
                    "nao consegui validar o PFX/P12. Confira a senha ou tente um arquivo diferente."
                ) from last_error

    def import_into_chromium(
        self,
        pfx_path: Path,
        pfx_password: str,
        nss_password: str,
        log: Callable[[str], None],
    ) -> None:
        db_path = self.chromium_db_path()
        if not str(db_path):
            raise UnsupportedSystemError(
                "Chrome/Brave/Edge nao usam NSS nesta plataforma — use o trust store "
                "do sistema operacional (Windows CryptoAPI ou macOS Keychain)."
            )
        log(f"Preparando base NSS compartilhada em {db_path}")
        self._ensure_nss_db(db_path)
        self._import_into_nss_db(db_path, pfx_path, pfx_password, nss_password)
        log("Certificado importado na base NSS compartilhada do Chromium.")

    def import_into_firefox_profile(
        self,
        profile: FirefoxProfile,
        pfx_path: Path,
        pfx_password: str,
        nss_password: str,
        log: Callable[[str], None],
    ) -> None:
        if not profile.path.exists():
            raise InstallerError(f"perfil Firefox nao encontrado: {profile.path}")

        log(f"Importando para o perfil Firefox '{profile.name}'")
        self._ensure_nss_db(profile.path)
        self._import_into_nss_db(profile.path, pfx_path, pfx_password, nss_password)
        log(f"Certificado importado no perfil Firefox '{profile.name}'.")

    def extract_ca_certificates(
        self,
        pfx_path: Path,
        password: str,
        *,
        legacy_mode: bool,
    ) -> tuple[Path, list[Path]]:
        with secret_file(password) as pfx_secret:
            temp_dir = Path(tempfile.mkdtemp(prefix="cerys-system-ca-"))
            bundle_path = temp_dir / "ca-bundle.pem"

            command = ["openssl", "pkcs12"]
            if legacy_mode:
                command.append("-legacy")
            command.extend(
                [
                    "-in",
                    str(pfx_path),
                    "-cacerts",
                    "-nokeys",
                    "-passin",
                    f"file:{pfx_secret}",
                    "-out",
                    str(bundle_path),
                ]
            )
            self._run(command)

            pem_text = bundle_path.read_text(encoding="utf-8")
            cert_blocks = _extract_cert_blocks(pem_text)
            if not cert_blocks:
                shutil.rmtree(temp_dir, ignore_errors=True)
                raise NoCertificateChainError(
                    "esse PFX nao trouxe CA/intermediaria para instalar no sistema."
                )

            cert_paths: list[Path] = []
            for index, cert_block in enumerate(cert_blocks, start=1):
                cert_path = temp_dir / f"ca-{index}.crt"
                cert_path.write_text(cert_block + "\n", encoding="utf-8")
                cert_paths.append(cert_path)

            return temp_dir, cert_paths

    def install_system_certificates(
        self,
        cert_paths: Sequence[Path],
        *,
        name_prefix: str,
        log: Callable[[str], None],
    ) -> None:
        if not cert_paths:
            raise InstallerError("nenhum certificado foi informado para o trust store.")
        if self.distro is None:
            raise UnsupportedSystemError(
                "nao consegui detectar a distribuicao. O helper precisa de apt/dnf/zypper/pacman para atualizar o trust store."
            )
        command = self._privileged_command(
            ["install-system-certs", name_prefix, *[str(path) for path in cert_paths]]
        )
        log(f"Instalando certificados da cadeia no trust store ({self.distro.trust_store_dir}).")
        self._run(command, timeout=1800)

    def build_system_cert_prefix(self, pfx_path: Path, probe: CertificateProbe) -> str:
        subject = probe.subject or pfx_path.stem
        if "=" in subject:
            subject = subject.split("=", 1)[1]
        return _slugify(subject or pfx_path.stem)

    def count_ca_certificates_in_pfx(
        self,
        pfx_path: Path,
        password: str,
        *,
        legacy_mode: bool,
    ) -> int:
        with secret_file(password) as pfx_secret:
            with tempfile.TemporaryDirectory(prefix="cerys-pfx-chain-") as temp_dir_raw:
                temp_dir = Path(temp_dir_raw)
                bundle_path = temp_dir / "ca-bundle.pem"

                command = ["openssl", "pkcs12"]
                if legacy_mode:
                    command.append("-legacy")
                command.extend(
                    [
                        "-in",
                        str(pfx_path),
                        "-cacerts",
                        "-nokeys",
                        "-passin",
                        f"file:{pfx_secret}",
                        "-out",
                        str(bundle_path),
                    ]
                )
                self._run(command)
                if not bundle_path.exists():
                    return 0
                pem_text = bundle_path.read_text(encoding="utf-8")
                return len(_extract_cert_blocks(pem_text))

    def list_installed_certificates(self) -> list[InstalledCertificate]:
        self.require_runtime_commands()

        items: list[InstalledCertificate] = []
        chromium_db = self.chromium_db_path()
        if str(chromium_db):
            items.extend(
                self._list_nss_certificates(
                    chromium_db,
                    source_id="chromium-shared",
                    source_label="Chromium compartilhado",
                )
            )

        for profile in self.list_firefox_profiles():
            items.extend(
                self._list_nss_certificates(
                    profile.path,
                    source_id=f"firefox:{profile.path}",
                    source_label=f"Firefox - {profile.name}",
                )
            )

        items.extend(self._list_local_system_certificates())
        items.sort(key=lambda item: (item.source_label.lower(), item.display_name.lower()))
        return items

    def remove_installed_certificate(self, certificate: InstalledCertificate, nss_password: str) -> None:
        if certificate.source_kind == "nss":
            self._remove_nss_certificate(certificate, nss_password)
            return
        if certificate.source_kind == "system":
            self._remove_system_certificate(certificate)
            return
        raise InstallerError(f"tipo de armazenamento desconhecido: {certificate.source_kind}")

    def _ensure_nss_db(self, db_path: Path) -> None:
        self._run_as_target_user(["mkdir", "-p", str(db_path)])
        if self._nss_db_exists(db_path):
            return
        self._run_as_target_user(["certutil", "-d", f"sql:{db_path}", "-N", "--empty-password"])

    def _import_into_nss_db(
        self,
        db_path: Path,
        pfx_path: Path,
        pfx_password: str,
        nss_password: str,
    ) -> None:
        with secret_file(
            pfx_password,
            uid=self.target_uid if _is_root() else None,
            gid=self.target_gid if _is_root() else None,
        ) as pfx_secret, secret_file(
            nss_password,
            uid=self.target_uid if _is_root() else None,
            gid=self.target_gid if _is_root() else None,
        ) as nss_secret:
            command = [
                "pk12util",
                "-i",
                str(pfx_path),
                "-d",
                f"sql:{db_path}",
                "-w",
                str(pfx_secret),
                "-k",
                str(nss_secret),
            ]
            self._run_as_target_user(command, timeout=600)

    def _list_nss_certificates(
        self,
        db_path: Path,
        *,
        source_id: str,
        source_label: str,
    ) -> list[InstalledCertificate]:
        if not self._nss_db_exists(db_path):
            return []

        output = self._run_as_target_user(
            ["certutil", "-d", f"sql:{db_path}", "-L"],
            timeout=600,
        ).stdout

        items: list[InstalledCertificate] = []
        for nickname, trust_flags in self._parse_certutil_listing(output):
            try:
                pem_text = self._run_as_target_user(
                    ["certutil", "-d", f"sql:{db_path}", "-L", "-n", nickname, "-a"],
                    timeout=600,
                ).stdout
                metadata = self._describe_pem_certificate(pem_text)
            except InstallerError as exc:
                metadata = {
                    "subject": "nao foi possivel ler",
                    "issuer": str(exc),
                    "not_before": "",
                    "not_after": "",
                    "sha256": "",
                    "is_expired": False,
                }

            items.append(
                InstalledCertificate(
                    source_kind="nss",
                    source_id=source_id,
                    source_label=source_label,
                    display_name=nickname,
                    subject=metadata["subject"],
                    issuer=metadata["issuer"],
                    not_before=metadata["not_before"],
                    not_after=metadata["not_after"],
                    sha256=metadata["sha256"],
                    is_expired=metadata["is_expired"],
                    trust_flags=trust_flags,
                    db_path=db_path,
                )
            )
        return items

    def _list_local_system_certificates(self) -> list[InstalledCertificate]:
        if not self.local_ca_dir.exists():
            return []

        items: list[InstalledCertificate] = []
        patterns = ("*.crt", "*.pem")
        cert_files: list[Path] = []
        for pattern in patterns:
            cert_files.extend(self.local_ca_dir.glob(pattern))
        for cert_path in sorted(set(cert_files)):
            try:
                metadata = self._describe_certificate_file(cert_path)
            except InstallerError as exc:
                metadata = {
                    "subject": cert_path.name,
                    "issuer": str(exc),
                    "not_before": "",
                    "not_after": "",
                    "sha256": "",
                    "is_expired": False,
                }

            items.append(
                InstalledCertificate(
                    source_kind="system",
                    source_id=f"system:{cert_path}",
                    source_label="Sistema local (/usr/local/share/ca-certificates)",
                    display_name=cert_path.name,
                    subject=metadata["subject"],
                    issuer=metadata["issuer"],
                    not_before=metadata["not_before"],
                    not_after=metadata["not_after"],
                    sha256=metadata["sha256"],
                    is_expired=metadata["is_expired"],
                    file_path=cert_path,
                )
            )
        return items

    def _remove_nss_certificate(self, certificate: InstalledCertificate, nss_password: str) -> None:
        if certificate.db_path is None:
            raise InstallerError("nao encontrei a base NSS do certificado selecionado.")

        with secret_file(
            nss_password,
            uid=self.target_uid if _is_root() else None,
            gid=self.target_gid if _is_root() else None,
        ) as nss_secret:
            try:
                self._run_as_target_user(
                    [
                        "certutil",
                        "-d",
                        f"sql:{certificate.db_path}",
                        "-F",
                        "-n",
                        certificate.display_name,
                        "-f",
                        str(nss_secret),
                    ],
                    timeout=600,
                )
                return
            except InstallerError:
                pass

        self._run_as_target_user(
            [
                "certutil",
                "-d",
                f"sql:{certificate.db_path}",
                "-D",
                "-n",
                certificate.display_name,
            ],
            timeout=600,
        )

    def _remove_system_certificate(self, certificate: InstalledCertificate) -> None:
        if certificate.file_path is None:
            raise InstallerError("nao encontrei o arquivo do certificado de sistema.")

        default_trust_dirs = {
            Path("/usr/local/share/ca-certificates"),
            Path("/etc/pki/ca-trust/source/anchors"),
            Path("/etc/pki/trust/anchors"),
            Path("/etc/ca-certificates/trust-source/anchors"),
        }
        if self.local_ca_dir not in default_trust_dirs:
            if not certificate.file_path.exists():
                return
            certificate.file_path.unlink()
            return

        command = self._privileged_command(["remove-system-certs", str(certificate.file_path)])
        self._run(command, timeout=1800)

    def _privileged_command(self, helper_args: Sequence[str]) -> list[str]:
        if not self.root_helper.exists():
            raise InstallerError(f"helper privilegiado nao encontrado: {self.root_helper}")

        base_command = [str(self.root_helper), *helper_args]
        if _is_root():
            return base_command
        if shutil.which("pkexec"):
            return ["pkexec", *base_command]
        if shutil.which("sudo"):
            return ["sudo", *base_command]
        raise PrivilegeError("nao encontrei pkexec ou sudo para elevar privilegios.")

    def _nss_db_exists(self, db_path: Path) -> bool:
        return (db_path / "cert9.db").exists() or (db_path / "cert8.db").exists()

    def _parse_certutil_listing(self, output: str) -> list[tuple[str, str]]:
        entries: list[tuple[str, str]] = []
        for raw_line in output.splitlines():
            line = raw_line.rstrip()
            if not line:
                continue
            stripped = line.strip()
            if stripped.startswith("Certificate Nickname") or stripped.startswith("SSL,S/MIME,JAR/XPI"):
                continue

            match = re.match(r"^(?P<nickname>.+?)(?:\s{2,}(?P<trust>[A-Za-z,]+))?$", stripped)
            if not match:
                continue

            nickname = match.group("nickname").strip()
            trust_flags = (match.group("trust") or "").strip()
            if nickname:
                entries.append((nickname, trust_flags))
        return entries

    def _describe_pem_certificate(self, pem_text: str) -> dict[str, str]:
        metadata = self._run(
            [
                "openssl",
                "x509",
                "-noout",
                "-subject",
                "-issuer",
                "-dates",
                "-fingerprint",
                "-sha256",
                "-nameopt",
                "RFC2253",
            ],
            input_text=pem_text,
        )
        parsed = self._parse_x509_lines(metadata.stdout)
        return {
            "subject": parsed.get("subject", "desconhecido"),
            "issuer": parsed.get("issuer", "desconhecido"),
            "not_before": parsed.get("notbefore", ""),
            "not_after": parsed.get("notafter", ""),
            "sha256": parsed.get("sha256 fingerprint", ""),
            "is_expired": _is_certificate_expired(parsed.get("notafter", "")),
        }

    def _describe_certificate_file(self, cert_path: Path) -> dict[str, str]:
        metadata = self._run(
            [
                "openssl",
                "x509",
                "-in",
                str(cert_path),
                "-noout",
                "-subject",
                "-issuer",
                "-dates",
                "-fingerprint",
                "-sha256",
                "-nameopt",
                "RFC2253",
            ],
        )
        parsed = self._parse_x509_lines(metadata.stdout)
        return {
            "subject": parsed.get("subject", cert_path.name),
            "issuer": parsed.get("issuer", "desconhecido"),
            "not_before": parsed.get("notbefore", ""),
            "not_after": parsed.get("notafter", ""),
            "sha256": parsed.get("sha256 fingerprint", ""),
            "is_expired": _is_certificate_expired(parsed.get("notafter", "")),
        }

    def _run_as_target_user(
        self,
        command: Sequence[str],
        *,
        timeout: int = 300,
        input_text: str | None = None,
    ) -> subprocess.CompletedProcess[str]:
        # No Windows nao precisa impersonate — apps rodam no contexto do usuario.
        if sys.platform.startswith("win"):
            return self._run(command, timeout=timeout, input_text=input_text)
        if not hasattr(os, "geteuid") or os.geteuid() != 0 or self.target_uid == 0:
            return self._run(command, timeout=timeout, input_text=input_text)

        env_command = [
            "env",
            f"HOME={self.target_home}",
            f"USER={self.target_user}",
            f"LOGNAME={self.target_user}",
            f"PATH={os.environ.get('PATH', '/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin')}",
            f"LANG={os.environ.get('LANG', 'C.UTF-8')}",
            *command,
        ]

        if shutil.which("runuser"):
            return self._run(
                ["runuser", "-u", self.target_user, "--", *env_command],
                timeout=timeout,
                input_text=input_text,
            )
        if shutil.which("sudo"):
            return self._run(
                ["sudo", "-u", self.target_user, *env_command],
                timeout=timeout,
                input_text=input_text,
            )
        raise PrivilegeError("nao encontrei runuser ou sudo para operar como o usuario alvo.")

    def _parse_x509_lines(self, output: str) -> dict[str, str]:
        parsed: dict[str, str] = {}
        for line in output.splitlines():
            if "=" not in line:
                continue
            key, value = line.split("=", 1)
            parsed[key.strip().lower()] = value.strip()
        return parsed

    def _run(
        self,
        command: Sequence[str],
        *,
        timeout: int = 300,
        input_text: str | None = None,
    ) -> subprocess.CompletedProcess[str]:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            input=input_text,
            check=False,
        )
        if completed.returncode != 0:
            raise CommandFailure(
                "falha ao executar comando",
                command=command,
                returncode=completed.returncode,
                stdout=completed.stdout,
                stderr=completed.stderr,
            )
        return completed
