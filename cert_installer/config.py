from __future__ import annotations

import dataclasses
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class BrandConfig:
    name: str = "Cerys"
    tagline: str = "certificate installer"
    site_url: str = "https://www.cerys.com.br/"
    site_label: str = "cerys.com.br"
    app_title: str = "Cerys Cert Installer"
    hero_title: str = "Instalador local de certificado PFX"
    hero_subtitle: str = (
        "Feito para Mint, Debian e Ubuntu. Sobe dependencias, importa no NSS, "
        "gerencia certificados instalados e opcionalmente confia a cadeia no sistema."
    )
    powered_by: str = ""


@dataclass(slots=True)
class BannerConfig:
    image_path: str = "assets/banner.png"
    alt_text: str = "Novos certificados"
    cta_text: str = "Comprar certificado"
    cta_url: str = "https://www.cerys.com.br/"
    placeholder_title: str = "Novos certificados"
    placeholder_subtitle: str = "e-CPF, e-CNPJ, NF-e"
    placeholder_footer: str = "cerys.com.br"


@dataclass(slots=True)
class ThemeConfig:
    default: str = "dark"
    primary_color: str = "#14B8A6"


@dataclass(slots=True)
class AppConfig:
    brand: BrandConfig = field(default_factory=BrandConfig)
    banner: BannerConfig = field(default_factory=BannerConfig)
    theme: ThemeConfig = field(default_factory=ThemeConfig)
    config_path: Path | None = None
    project_root: Path = field(default_factory=Path.cwd)

    def resolve_asset(self, relative: str) -> Path:
        if not relative:
            return Path()
        path = Path(relative).expanduser()
        if path.is_absolute():
            return path
        return self.project_root / path


def _merge(default_obj: Any, overrides: dict[str, Any] | None, cls: type) -> Any:
    if not overrides:
        return default_obj
    base = dataclasses.asdict(default_obj)
    valid_keys = {f.name for f in dataclasses.fields(cls)}
    for key, value in overrides.items():
        if key in valid_keys and value is not None:
            base[key] = value
    return cls(**base)


def load_config(project_root: Path) -> AppConfig:
    env_override = os.environ.get("CERYS_CONFIG")
    config_path = Path(env_override).expanduser() if env_override else project_root / "config.json"

    data: dict[str, Any] = {}
    if config_path.exists():
        try:
            data = json.loads(config_path.read_text(encoding="utf-8")) or {}
        except (OSError, json.JSONDecodeError):
            data = {}

    brand = _merge(BrandConfig(), data.get("brand"), BrandConfig)
    banner = _merge(BannerConfig(), data.get("banner"), BannerConfig)
    theme = _merge(ThemeConfig(), data.get("theme"), ThemeConfig)

    return AppConfig(
        brand=brand,
        banner=banner,
        theme=theme,
        config_path=config_path if config_path.exists() else None,
        project_root=project_root,
    )


def preference_path(project_root: Path) -> Path:
    target_home = os.environ.get("CERYS_TARGET_HOME")
    base = Path(target_home).expanduser() if target_home else Path.home()
    return base / ".config" / "cerys-cert-installer" / "preferences.json"


def load_preferences(project_root: Path) -> dict[str, Any]:
    path = preference_path(project_root)
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8")) or {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_preferences(project_root: Path, preferences: dict[str, Any]) -> None:
    path = preference_path(project_root)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(preferences, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
