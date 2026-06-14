#!/usr/bin/env bash
# Constroi um AppImage do Cerys Cert Installer.
#
# Requer:
#   - python3 + tkinter no sistema (para validar antes do bundle)
#   - acesso a internet (baixa appimagetool se nao estiver presente)
#
# O AppImage NAO bundla Python por padrao (depende de python3 + tkinter no host).
# Para um AppImage realmente self-contained com Python embutido, use
# python-appimage ou linuxdeploy-plugin-conda. Esse script entrega o caso comum:
# Python ja existe na distro; o AppImage carrega o app, depende dos binarios
# de NSS/OpenSSL do host e dispensa instalacao no PATH.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SOURCE_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
DIST_DIR="$SOURCE_ROOT/dist"
VERSION="${CERYS_VERSION:-$(date +%Y.%m.%d)}"
ARCH="${ARCH:-$(uname -m)}"

color() { printf '\033[%sm%s\033[0m' "$1" "$2"; }
info()  { printf '%s %s\n' "$(color "1;36" "[info]")" "$*"; }
ok()    { printf '%s %s\n' "$(color "1;32" "[ ok ]")" "$*"; }
fail()  { printf '%s %s\n' "$(color "1;31" "[fail]")" "$*" >&2; exit 1; }

require_cmd() {
  command -v "$1" >/dev/null 2>&1 || fail "comando ausente: $1"
}

require_cmd python3
require_cmd curl

APPIMAGETOOL="${APPIMAGETOOL:-}"
if [[ -z "$APPIMAGETOOL" ]] || [[ ! -x "$APPIMAGETOOL" ]]; then
  TOOLS_DIR="$SOURCE_ROOT/.cache"
  mkdir -p "$TOOLS_DIR"
  APPIMAGETOOL="$TOOLS_DIR/appimagetool-$ARCH.AppImage"
  if [[ ! -x "$APPIMAGETOOL" ]]; then
    info "Baixando appimagetool para $ARCH..."
    curl -L -o "$APPIMAGETOOL" \
      "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-${ARCH}.AppImage"
    chmod +x "$APPIMAGETOOL"
  fi
fi

STAGE="$(mktemp -d -t cerys-appimage-XXXXXX)"
trap 'rm -rf "$STAGE"' EXIT

APPDIR="$STAGE/Cerys-CertInstaller.AppDir"
LIB_DIR="$APPDIR/usr/lib/cerys-cert-installer"
APP_BIN_DIR="$APPDIR/usr/bin"

info "Montando AppDir em $APPDIR"
mkdir -p "$LIB_DIR" "$APP_BIN_DIR"
cp -r \
  "$SOURCE_ROOT/cert_installer" \
  "$SOURCE_ROOT/cert_installer_v2" \
  "$SOURCE_ROOT/root_helper.sh" \
  "$SOURCE_ROOT/run.sh" \
  "$SOURCE_ROOT/run-v1.sh" \
  "$SOURCE_ROOT/run-v2.sh" \
  "$SOURCE_ROOT/config.json" \
  "$SOURCE_ROOT/requirements.txt" \
  "$SOURCE_ROOT/assets" \
  "$SOURCE_ROOT/README.md" \
  "$LIB_DIR/"

chmod +x "$LIB_DIR/run.sh" "$LIB_DIR/run-v1.sh" "$LIB_DIR/run-v2.sh" "$LIB_DIR/root_helper.sh"
find "$LIB_DIR" -name '__pycache__' -type d -prune -exec rm -rf {} +

cp "$SCRIPT_DIR/AppRun" "$APPDIR/AppRun"
chmod +x "$APPDIR/AppRun"
cp "$SCRIPT_DIR/cerys-cert-installer.desktop" "$APPDIR/cerys-cert-installer.desktop"
cp "$SCRIPT_DIR/cerys-cert-installer.svg" "$APPDIR/cerys-cert-installer.svg"
mkdir -p "$APPDIR/usr/share/applications" "$APPDIR/usr/share/icons/hicolor/scalable/apps"
cp "$SCRIPT_DIR/cerys-cert-installer.desktop" "$APPDIR/usr/share/applications/cerys-cert-installer.desktop"
cp "$SCRIPT_DIR/cerys-cert-installer.svg" "$APPDIR/usr/share/icons/hicolor/scalable/apps/cerys-cert-installer.svg"

mkdir -p "$DIST_DIR"
OUTPUT="$DIST_DIR/Cerys-CertInstaller-$VERSION-$ARCH.AppImage"

info "Gerando AppImage..."
ARCH="$ARCH" "$APPIMAGETOOL" --no-appstream "$APPDIR" "$OUTPUT"

ok "AppImage: $OUTPUT"
printf 'Tamanho: %s\n' "$(du -h "$OUTPUT" | cut -f1)"
printf 'SHA256: %s\n' "$(sha256sum "$OUTPUT" | cut -d' ' -f1)"
