from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

from cert_installer.core import (
    CERT_BLOCK_RE,
    CommandFailure,
    InstallerError,
    NoCertificateChainError,
    secret_file,
)


@dataclass(slots=True)
class ConversionResult:
    output_paths: list[Path]
    used_legacy: bool = False
    notes: list[str] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.notes is None:
            self.notes = []


def _run(command: Sequence[str], *, input_text: str | None = None, timeout: int = 300) -> subprocess.CompletedProcess[str]:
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


def _try_with_legacy_fallback(build_command: Callable[[bool], list[str]]) -> tuple[subprocess.CompletedProcess[str], bool]:
    last_error: CommandFailure | None = None
    for legacy in (False, True):
        try:
            return _run(build_command(legacy)), legacy
        except CommandFailure as exc:
            last_error = exc
            continue
    assert last_error is not None
    raise last_error


def pfx_extract_certificate(pfx_path: Path, password: str, output_path: Path) -> ConversionResult:
    if not pfx_path.exists():
        raise InstallerError(f"arquivo PFX/P12 nao encontrado: {pfx_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with secret_file(password) as secret:
        def build(legacy: bool) -> list[str]:
            cmd = ["openssl", "pkcs12"]
            if legacy:
                cmd.append("-legacy")
            cmd.extend([
                "-in", str(pfx_path),
                "-clcerts", "-nokeys",
                "-passin", f"file:{secret}",
                "-out", str(output_path),
            ])
            return cmd
        _, used_legacy = _try_with_legacy_fallback(build)
    return ConversionResult(output_paths=[output_path], used_legacy=used_legacy)


def pfx_extract_private_key(pfx_path: Path, password: str, output_path: Path, *, encrypt_with: str | None = None) -> ConversionResult:
    if not pfx_path.exists():
        raise InstallerError(f"arquivo PFX/P12 nao encontrado: {pfx_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with secret_file(password) as pwd_secret:
        if encrypt_with:
            with secret_file(encrypt_with) as out_secret:
                def build(legacy: bool) -> list[str]:
                    cmd = ["openssl", "pkcs12"]
                    if legacy:
                        cmd.append("-legacy")
                    cmd.extend([
                        "-in", str(pfx_path),
                        "-nocerts",
                        "-passin", f"file:{pwd_secret}",
                        "-passout", f"file:{out_secret}",
                        "-out", str(output_path),
                    ])
                    return cmd
                _, used_legacy = _try_with_legacy_fallback(build)
        else:
            def build(legacy: bool) -> list[str]:
                cmd = ["openssl", "pkcs12"]
                if legacy:
                    cmd.append("-legacy")
                cmd.extend([
                    "-in", str(pfx_path),
                    "-nocerts", "-nodes",
                    "-passin", f"file:{pwd_secret}",
                    "-out", str(output_path),
                ])
                return cmd
            _, used_legacy = _try_with_legacy_fallback(build)
    output_path.chmod(0o600)
    return ConversionResult(output_paths=[output_path], used_legacy=used_legacy)


def pfx_extract_chain(pfx_path: Path, password: str, output_path: Path) -> ConversionResult:
    if not pfx_path.exists():
        raise InstallerError(f"arquivo PFX/P12 nao encontrado: {pfx_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with secret_file(password) as secret:
        def build(legacy: bool) -> list[str]:
            cmd = ["openssl", "pkcs12"]
            if legacy:
                cmd.append("-legacy")
            cmd.extend([
                "-in", str(pfx_path),
                "-cacerts", "-nokeys",
                "-passin", f"file:{secret}",
                "-out", str(output_path),
            ])
            return cmd
        _, used_legacy = _try_with_legacy_fallback(build)

    pem_text = output_path.read_text(encoding="utf-8") if output_path.exists() else ""
    if not CERT_BLOCK_RE.search(pem_text):
        output_path.unlink(missing_ok=True)
        raise NoCertificateChainError(
            "esse PFX nao trouxe CA/intermediaria. Use a opcao 'extrair certificado' para o certificado do cliente."
        )

    return ConversionResult(output_paths=[output_path], used_legacy=used_legacy)


def pem_to_pfx(
    cert_pem: Path,
    key_pem: Path,
    output_path: Path,
    *,
    pfx_password: str,
    chain_pem: Path | None = None,
    friendly_name: str | None = None,
    key_password: str | None = None,
) -> ConversionResult:
    if not cert_pem.exists():
        raise InstallerError(f"certificado PEM nao encontrado: {cert_pem}")
    if not key_pem.exists():
        raise InstallerError(f"chave privada PEM nao encontrada: {key_pem}")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with secret_file(pfx_password) as pfx_secret:
        cmd = [
            "openssl", "pkcs12", "-export",
            "-in", str(cert_pem),
            "-inkey", str(key_pem),
            "-out", str(output_path),
            "-passout", f"file:{pfx_secret}",
        ]
        if chain_pem and chain_pem.exists():
            cmd.extend(["-certfile", str(chain_pem)])
        if friendly_name:
            cmd.extend(["-name", friendly_name])

        if key_password:
            with secret_file(key_password) as key_secret:
                cmd.extend(["-passin", f"file:{key_secret}"])
                _run(cmd)
        else:
            _run(cmd)

    output_path.chmod(0o600)
    return ConversionResult(output_paths=[output_path])


def pem_to_der(input_path: Path, output_path: Path, *, kind: str = "x509") -> ConversionResult:
    if not input_path.exists():
        raise InstallerError(f"arquivo PEM nao encontrado: {input_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tool = {"x509": "x509", "key": "rsa", "csr": "req"}.get(kind, "x509")
    cmd = [
        "openssl", tool,
        "-in", str(input_path),
        "-inform", "PEM",
        "-out", str(output_path),
        "-outform", "DER",
    ]
    _run(cmd)
    if kind == "key":
        output_path.chmod(0o600)
    return ConversionResult(output_paths=[output_path])


def der_to_pem(input_path: Path, output_path: Path, *, kind: str = "x509") -> ConversionResult:
    if not input_path.exists():
        raise InstallerError(f"arquivo DER nao encontrado: {input_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tool = {"x509": "x509", "key": "rsa", "csr": "req"}.get(kind, "x509")
    cmd = [
        "openssl", tool,
        "-in", str(input_path),
        "-inform", "DER",
        "-out", str(output_path),
        "-outform", "PEM",
    ]
    _run(cmd)
    if kind == "key":
        output_path.chmod(0o600)
    return ConversionResult(output_paths=[output_path])


def inspect_file(path: Path) -> dict[str, str]:
    if not path.exists():
        raise InstallerError(f"arquivo nao encontrado: {path}")
    suffix = path.suffix.lower()
    if suffix in {".pfx", ".p12"}:
        return {"kind": "pkcs12", "info": "arquivo PKCS#12 (PFX/P12). Informe a senha para inspecionar conteudo."}
    if suffix in {".der", ".cer"}:
        try:
            completed = _run(["openssl", "x509", "-in", str(path), "-inform", "DER", "-noout", "-subject", "-issuer", "-dates"])
            return {"kind": "x509-der", "info": completed.stdout}
        except CommandFailure as exc:
            return {"kind": "binario", "info": f"nao consegui interpretar como X.509 DER: {exc}"}
    try:
        completed = _run(["openssl", "x509", "-in", str(path), "-noout", "-subject", "-issuer", "-dates"])
        return {"kind": "x509-pem", "info": completed.stdout}
    except CommandFailure:
        try:
            completed = _run(["openssl", "rsa", "-in", str(path), "-noout", "-text"])
            return {"kind": "rsa-key", "info": "chave RSA PEM"}
        except CommandFailure:
            try:
                completed = _run(["openssl", "req", "-in", str(path), "-noout", "-subject"])
                return {"kind": "csr", "info": completed.stdout}
            except CommandFailure:
                return {"kind": "desconhecido", "info": "nao consegui interpretar como X.509, chave ou CSR."}
