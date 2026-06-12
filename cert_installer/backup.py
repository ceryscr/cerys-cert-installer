from __future__ import annotations

import shutil
import subprocess
import tarfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Sequence

from cert_installer.core import (
    CommandFailure,
    InstallerError,
    secret_file,
)


@dataclass(slots=True)
class BackupResult:
    archive_path: Path
    db_path: Path
    included_files: list[str]


def backup_nss_db(db_path: Path, output_dir: Path, *, label: str = "") -> BackupResult:
    if not db_path.exists():
        raise InstallerError(f"base NSS nao encontrada: {db_path}")

    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    safe_label = "".join(c if c.isalnum() or c in "._-" else "-" for c in (label or "nssdb"))
    archive_path = output_dir / f"cerys-nss-{safe_label}-{timestamp}.tar.gz"

    included: list[str] = []
    with tarfile.open(archive_path, "w:gz") as tar:
        for entry in sorted(db_path.iterdir()):
            if entry.name.startswith("."):
                continue
            tar.add(entry, arcname=entry.name)
            included.append(entry.name)

    return BackupResult(archive_path=archive_path, db_path=db_path, included_files=included)


def restore_nss_db(archive_path: Path, target_db_path: Path) -> None:
    if not archive_path.exists():
        raise InstallerError(f"arquivo de backup nao encontrado: {archive_path}")
    target_db_path.mkdir(parents=True, exist_ok=True)
    target_root = target_db_path.resolve()

    with tarfile.open(archive_path, "r:gz") as tar:
        members = tar.getmembers()
        for member in members:
            name = member.name
            if (
                name.startswith("/")
                or "/" in name
                or name in ("", ".", "..")
                or name.startswith("..")
            ):
                raise InstallerError(
                    f"arquivo de backup com caminho suspeito: {member.name}"
                )
            if member.issym() or member.islnk():
                raise InstallerError(
                    f"links nao sao permitidos em backup NSS: {member.name}"
                )
            destination = (target_root / name).resolve()
            try:
                destination.relative_to(target_root)
            except ValueError:
                raise InstallerError(
                    f"caminho do backup escapa do destino: {member.name}"
                ) from None
        tar.extractall(target_db_path)


@dataclass(slots=True)
class ExportResult:
    output_path: Path
    nickname: str
    db_path: Path


def export_certificate_to_pfx(
    db_path: Path,
    nickname: str,
    output_path: Path,
    *,
    pfx_password: str,
    nss_password: str = "",
) -> ExportResult:
    if not db_path.exists():
        raise InstallerError(f"base NSS nao encontrada: {db_path}")
    if shutil.which("pk12util") is None:
        raise InstallerError("pk12util nao foi encontrado. Instale o pacote nss-tools / libnss3-tools.")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with secret_file(pfx_password) as pfx_secret, secret_file(nss_password) as nss_secret:
        cmd = [
            "pk12util",
            "-o", str(output_path),
            "-n", nickname,
            "-d", f"sql:{db_path}",
            "-w", str(pfx_secret),
            "-k", str(nss_secret),
        ]
        completed = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=600,
            check=False,
        )
        if completed.returncode != 0:
            raise CommandFailure(
                "falha ao exportar certificado para PFX",
                command=cmd,
                returncode=completed.returncode,
                stdout=completed.stdout,
                stderr=completed.stderr,
            )

    output_path.chmod(0o600)
    return ExportResult(output_path=output_path, nickname=nickname, db_path=db_path)
