from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

from cert_installer.core import CommandFailure, InstallerError, secret_file


@dataclass(slots=True)
class SubjectInfo:
    common_name: str
    organization: str = ""
    organizational_unit: str = ""
    country: str = "BR"
    state: str = ""
    locality: str = ""
    email: str = ""

    def to_openssl_subj(self) -> str:
        parts: list[str] = []
        if self.country:
            parts.append(f"/C={self.country}")
        if self.state:
            parts.append(f"/ST={self.state}")
        if self.locality:
            parts.append(f"/L={self.locality}")
        if self.organization:
            parts.append(f"/O={self.organization}")
        if self.organizational_unit:
            parts.append(f"/OU={self.organizational_unit}")
        parts.append(f"/CN={self.common_name}")
        if self.email:
            parts.append(f"/emailAddress={self.email}")
        return "".join(parts)


@dataclass(slots=True)
class KeyOptions:
    algorithm: str = "RSA"  # "RSA" or "EC"
    rsa_bits: int = 2048
    ec_curve: str = "prime256v1"
    key_password: str = ""


@dataclass(slots=True)
class GenerationResult:
    key_path: Path
    csr_path: Path | None = None
    cert_path: Path | None = None
    config_path: Path | None = None
    subject_alt_names: list[str] = field(default_factory=list)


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


def _write_openssl_config(
    output_dir: Path,
    subject: SubjectInfo,
    subject_alt_names: list[str],
) -> Path:
    cfg_path = output_dir / "openssl.cnf"
    san_lines = []
    for index, name in enumerate(subject_alt_names, start=1):
        if not name:
            continue
        if "@" in name:
            san_lines.append(f"email.{index} = {name}")
        elif name.replace(".", "").replace(":", "").isalnum():
            try:
                octets = name.split(".")
                if len(octets) == 4 and all(o.isdigit() for o in octets):
                    san_lines.append(f"IP.{index} = {name}")
                else:
                    san_lines.append(f"DNS.{index} = {name}")
            except ValueError:
                san_lines.append(f"DNS.{index} = {name}")
        else:
            san_lines.append(f"DNS.{index} = {name}")

    san_section = "\n".join(san_lines) if san_lines else "DNS.1 = " + subject.common_name

    dn_lines: list[str] = []
    if subject.country:
        dn_lines.append(f"C = {subject.country}")
    if subject.state:
        dn_lines.append(f"ST = {subject.state}")
    if subject.locality:
        dn_lines.append(f"L = {subject.locality}")
    if subject.organization:
        dn_lines.append(f"O = {subject.organization}")
    if subject.organizational_unit:
        dn_lines.append(f"OU = {subject.organizational_unit}")
    dn_lines.append(f"CN = {subject.common_name}")
    if subject.email:
        dn_lines.append(f"emailAddress = {subject.email}")
    dn_block = "\n".join(dn_lines)

    cfg = f"""[ req ]
default_bits = 2048
prompt = no
default_md = sha256
distinguished_name = dn
req_extensions = v3_req

[ dn ]
{dn_block}

[ v3_req ]
basicConstraints = CA:FALSE
keyUsage = digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth, clientAuth
subjectAltName = @alt_names

[ alt_names ]
{san_section}
"""
    cfg_path.write_text(cfg, encoding="utf-8")
    return cfg_path


def generate_key(output_path: Path, options: KeyOptions) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if options.algorithm.upper() == "EC":
        cmd = ["openssl", "ecparam", "-name", options.ec_curve, "-genkey", "-noout", "-out", str(output_path)]
        _run(cmd)
    else:
        cmd = ["openssl", "genrsa", "-out", str(output_path), str(options.rsa_bits)]
        _run(cmd)

    if options.key_password:
        encrypted = output_path.with_suffix(output_path.suffix + ".enc")
        with secret_file(options.key_password) as secret:
            _run([
                "openssl", "pkcs8", "-topk8",
                "-in", str(output_path),
                "-out", str(encrypted),
                "-passout", f"file:{secret}",
            ])
        encrypted.replace(output_path)

    output_path.chmod(0o600)
    return output_path


def generate_csr(
    output_dir: Path,
    subject: SubjectInfo,
    *,
    options: KeyOptions | None = None,
    subject_alt_names: Sequence[str] | None = None,
) -> GenerationResult:
    if not subject.common_name:
        raise InstallerError("informe ao menos o Common Name (CN) para gerar a CSR.")

    options = options or KeyOptions()
    sans = [name.strip() for name in (subject_alt_names or []) if name and name.strip()]

    output_dir.mkdir(parents=True, exist_ok=True)
    key_path = output_dir / f"{_safe_name(subject.common_name)}.key.pem"
    csr_path = output_dir / f"{_safe_name(subject.common_name)}.csr.pem"
    config_path = _write_openssl_config(output_dir, subject, sans)

    generate_key(key_path, options)

    cmd = [
        "openssl", "req", "-new",
        "-key", str(key_path),
        "-out", str(csr_path),
        "-config", str(config_path),
    ]
    if options.key_password:
        with secret_file(options.key_password) as secret:
            cmd.extend(["-passin", f"file:{secret}"])
            _run(cmd)
    else:
        _run(cmd)

    return GenerationResult(
        key_path=key_path,
        csr_path=csr_path,
        config_path=config_path,
        subject_alt_names=list(sans),
    )


def generate_self_signed(
    output_dir: Path,
    subject: SubjectInfo,
    *,
    options: KeyOptions | None = None,
    subject_alt_names: Sequence[str] | None = None,
    valid_days: int = 365,
) -> GenerationResult:
    if not subject.common_name:
        raise InstallerError("informe ao menos o Common Name (CN) para gerar o certificado.")
    if valid_days <= 0:
        raise InstallerError("a validade em dias precisa ser positiva.")

    options = options or KeyOptions()
    sans = [name.strip() for name in (subject_alt_names or []) if name and name.strip()]

    output_dir.mkdir(parents=True, exist_ok=True)
    base = _safe_name(subject.common_name)
    key_path = output_dir / f"{base}.key.pem"
    cert_path = output_dir / f"{base}.cert.pem"
    config_path = _write_openssl_config(output_dir, subject, sans)

    generate_key(key_path, options)

    cmd = [
        "openssl", "req", "-x509", "-new",
        "-key", str(key_path),
        "-sha256",
        "-days", str(valid_days),
        "-out", str(cert_path),
        "-config", str(config_path),
        "-extensions", "v3_req",
    ]
    if options.key_password:
        with secret_file(options.key_password) as secret:
            cmd.extend(["-passin", f"file:{secret}"])
            _run(cmd)
    else:
        _run(cmd)

    return GenerationResult(
        key_path=key_path,
        cert_path=cert_path,
        config_path=config_path,
        subject_alt_names=list(sans),
    )


def _safe_name(value: str) -> str:
    import re
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip("-")
    return safe or "certificado"
