from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

from cert_installer.core import CommandFailure, InstallerError


KNOWN_PKCS11_LIBRARIES: list[tuple[str, list[str]]] = [
    ("OpenSC (cartoes genericos, e-CPF/A3)", [
        "/usr/lib/x86_64-linux-gnu/opensc-pkcs11.so",
        "/usr/lib64/opensc-pkcs11.so",
        "/usr/lib/opensc-pkcs11.so",
        "/usr/local/lib/opensc-pkcs11.so",
    ]),
    ("SafeNet Authentication Client", [
        "/usr/lib/libeToken.so",
        "/usr/lib/x86_64-linux-gnu/libeToken.so",
        "/usr/lib64/libeToken.so",
    ]),
    ("SafeNet eTPKCS11", [
        "/usr/lib/libeTPkcs11.so",
        "/usr/lib/libeTPKCS11.so",
        "/usr/lib64/libeTPkcs11.so",
    ]),
    ("SafeSign (A.E.T.)", [
        "/usr/lib/libaetpkss.so.3",
        "/usr/lib/x86_64-linux-gnu/libaetpkss.so.3",
        "/usr/lib64/libaetpkss.so.3",
    ]),
    ("Watchdata ProxKey", [
        "/usr/lib/libwdpkcs.so",
        "/usr/lib/libwdpkcs-icp.so",
        "/usr/lib64/libwdpkcs.so",
    ]),
    ("Gemalto Classic Client", [
        "/usr/lib/libgclib.so",
        "/usr/lib/Gemalto/libgclib.so",
        "/usr/lib64/libgclib.so",
    ]),
    ("Coolkey", [
        "/usr/lib/pkcs11/libcoolkeypk11.so",
        "/usr/lib64/pkcs11/libcoolkeypk11.so",
    ]),
]


@dataclass(slots=True)
class Pkcs11Library:
    label: str
    path: Path
    found: bool


@dataclass(slots=True)
class Pkcs11Module:
    name: str
    library: str
    db_path: Path
    raw_block: str


def detect_libraries() -> list[Pkcs11Library]:
    results: list[Pkcs11Library] = []
    for label, candidates in KNOWN_PKCS11_LIBRARIES:
        match: Path | None = None
        for candidate in candidates:
            path = Path(candidate)
            if path.exists():
                match = path
                break
        results.append(
            Pkcs11Library(
                label=label,
                path=match or Path(candidates[0]),
                found=match is not None,
            )
        )
    return results


def _nss_db_initialized(db_path: Path) -> bool:
    return (db_path / "cert9.db").exists() or (db_path / "cert8.db").exists()


def _initialize_nss_db(db_path: Path) -> None:
    if not shutil.which("certutil"):
        raise InstallerError("o utilitario 'certutil' do NSS nao foi encontrado.")
    db_path.mkdir(parents=True, exist_ok=True)
    if _nss_db_initialized(db_path):
        return
    _run(["certutil", "-d", f"sql:{db_path}", "-N", "--empty-password"])


def list_registered_modules(db_path: Path) -> list[Pkcs11Module]:
    if not _modutil_available():
        raise InstallerError("o utilitario 'modutil' do NSS nao foi encontrado. Instale o pacote nss-tools / libnss3-tools.")
    if not _nss_db_initialized(db_path):
        return []

    completed = _run(["modutil", "-dbdir", f"sql:{db_path}", "-list"])
    return _parse_modutil_output(completed.stdout, db_path=db_path)


def register_module(
    db_path: Path,
    module_name: str,
    library_path: Path,
) -> None:
    if not _modutil_available():
        raise InstallerError("o utilitario 'modutil' do NSS nao foi encontrado.")
    if not library_path.exists():
        raise InstallerError(f"biblioteca PKCS#11 nao encontrada: {library_path}")
    _initialize_nss_db(db_path)

    completed = subprocess.run(
        [
            "modutil",
            "-dbdir", f"sql:{db_path}",
            "-add", module_name,
            "-libfile", str(library_path),
            "-force",
        ],
        capture_output=True,
        text=True,
        input="\n",
        timeout=300,
        check=False,
    )
    if completed.returncode != 0:
        raise CommandFailure(
            "falha ao registrar modulo PKCS#11",
            command=("modutil", "-add", module_name),
            returncode=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
        )


def unregister_module(db_path: Path, module_name: str) -> None:
    if not _modutil_available():
        raise InstallerError("o utilitario 'modutil' do NSS nao foi encontrado.")
    if not _nss_db_initialized(db_path):
        raise InstallerError(f"base NSS nao inicializada em {db_path}.")

    completed = subprocess.run(
        [
            "modutil",
            "-dbdir", f"sql:{db_path}",
            "-delete", module_name,
            "-force",
        ],
        capture_output=True,
        text=True,
        input="\n",
        timeout=300,
        check=False,
    )
    if completed.returncode != 0:
        raise CommandFailure(
            "falha ao remover modulo PKCS#11",
            command=("modutil", "-delete", module_name),
            returncode=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
        )


_MODULE_HEADER_RE = re.compile(r"^\s*\d+\.\s+(?P<name>.+?)\s*$")
_LIBRARY_RE = re.compile(r"^\s*library(?:\s+file)?:\s*(?P<lib>.+?)\s*$", re.IGNORECASE)


def _parse_modutil_output(output: str, *, db_path: Path) -> list[Pkcs11Module]:
    modules: list[Pkcs11Module] = []
    current_name: str | None = None
    current_library: str | None = None
    current_block: list[str] = []

    def flush() -> None:
        if current_name is None:
            return
        modules.append(
            Pkcs11Module(
                name=current_name,
                library=current_library or "",
                db_path=db_path,
                raw_block="\n".join(current_block),
            )
        )

    for raw_line in output.splitlines():
        line = raw_line.rstrip()

        header = _MODULE_HEADER_RE.match(line)
        if header:
            flush()
            current_name = header.group("name").strip()
            current_library = None
            current_block = [line]
            continue

        if current_name is not None:
            current_block.append(line)
            lib_match = _LIBRARY_RE.match(line)
            if lib_match:
                current_library = lib_match.group("lib").strip()

    flush()
    return modules


def _modutil_available() -> bool:
    return bool(shutil.which("modutil"))


def _run(command: Sequence[str], *, timeout: int = 300) -> subprocess.CompletedProcess[str]:
    completed = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=timeout,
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
