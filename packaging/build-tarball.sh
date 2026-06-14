#!/usr/bin/env bash
# Empacota o Cerys Cert Installer em um tar.gz universal.
# Saida: dist/cerys-cert-installer-<versao>.tar.gz
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SOURCE_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
DIST_DIR="$SOURCE_ROOT/dist"
VERSION="${CERYS_VERSION:-$(date +%Y.%m.%d)}"
NAME="cerys-cert-installer-$VERSION"

mkdir -p "$DIST_DIR"
STAGE="$(mktemp -d -t cerys-stage-XXXXXX)"
trap 'rm -rf "$STAGE"' EXIT

TARGET="$STAGE/$NAME"
mkdir -p "$TARGET"

cp -r \
  "$SOURCE_ROOT/cert_installer" \
  "$SOURCE_ROOT/cert_installer_v2" \
  "$SOURCE_ROOT/root_helper.sh" \
  "$SOURCE_ROOT/run.sh" \
  "$SOURCE_ROOT/run-v1.sh" \
  "$SOURCE_ROOT/run-v2.sh" \
  "$SOURCE_ROOT/run-v2.bat" \
  "$SOURCE_ROOT/config.json" \
  "$SOURCE_ROOT/requirements.txt" \
  "$SOURCE_ROOT/assets" \
  "$SOURCE_ROOT/README.md" \
  "$SOURCE_ROOT/PLANEJAMENTO.md" \
  "$SOURCE_ROOT/packaging" \
  "$TARGET/"

chmod +x \
  "$TARGET/run.sh" \
  "$TARGET/run-v1.sh" \
  "$TARGET/run-v2.sh" \
  "$TARGET/root_helper.sh" \
  "$TARGET/packaging/install.sh" \
  "$TARGET/packaging/build-tarball.sh" \
  "$TARGET/packaging/build-appimage.sh" \
  "$TARGET/packaging/AppRun" 2>/dev/null || true

find "$TARGET" -name '__pycache__' -type d -prune -exec rm -rf {} +
find "$TARGET" -name '*.pyc' -delete
find "$TARGET" -name '.venv*' -type d -prune -exec rm -rf {} + 2>/dev/null || true

cat > "$TARGET/INSTALL.txt" <<EOF
Cerys Cert Installer - $VERSION

Instalar:
  ./packaging/install.sh

Desinstalar:
  ./packaging/install.sh uninstall

Rodar sem instalar:
  ./run.sh

Funciona em:
  - Debian / Ubuntu / Mint / Pop!_OS / elementary OS
  - Fedora / RHEL / Rocky / AlmaLinux
  - openSUSE / SLE
  - Arch / Manjaro / EndeavourOS
EOF

ARCHIVE="$DIST_DIR/$NAME.tar.gz"
tar -czf "$ARCHIVE" -C "$STAGE" "$NAME"

printf 'OK: %s\n' "$ARCHIVE"
printf 'Tamanho: %s\n' "$(du -h "$ARCHIVE" | cut -f1)"
printf 'SHA256: %s\n' "$(sha256sum "$ARCHIVE" | cut -d' ' -f1)"
