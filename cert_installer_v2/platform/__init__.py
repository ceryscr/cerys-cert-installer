"""Abstracao de plataforma. Carrega o backend correto (Linux ou Windows)."""

from cert_installer_v2.platform.base import (
    PlatformBackend,
    TrustStoreInfo,
    detect_platform,
    get_backend,
)

__all__ = ["PlatformBackend", "TrustStoreInfo", "detect_platform", "get_backend"]
