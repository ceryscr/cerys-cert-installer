#!/usr/bin/env bash
# Instalador universal do Cerys Cert Installer
# Funciona em distros Debian-like (apt), Fedora-like (dnf), SUSE (zypper) e Arch (pacman)
set -euo pipefail

PREFIX="${PREFIX:-$HOME/.local/share/cerys-cert-installer}"
BIN_DIR="${BIN_DIR:-$HOME/.local/bin}"
DESKTOP_DIR="${DESKTOP_DIR:-$HOME/.local/share/applications}"
ICON_DIR="${ICON_DIR:-$HOME/.local/share/icons/hicolor/scalable/apps}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SOURCE_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

color() {
  local code="$1"; shift
  printf '\033[%sm%s\033[0m' "$code" "$*"
}

info()  { printf '%s %s\n' "$(color "1;36" "[info]")"  "$*"; }
ok()    { printf '%s %s\n' "$(color "1;32" "[ ok ]")" "$*"; }
warn()  { printf '%s %s\n' "$(color "1;33" "[warn]")"  "$*"; }
fail()  { printf '%s %s\n' "$(color "1;31" "[fail]")" "$*" >&2; exit 1; }

detect_pm() {
  if command -v apt-get >/dev/null 2>&1; then
    printf 'apt'; return 0
  fi
  if command -v dnf >/dev/null 2>&1; then
    printf 'dnf'; return 0
  fi
  if command -v zypper >/dev/null 2>&1; then
    printf 'zypper'; return 0
  fi
  if command -v pacman >/dev/null 2>&1; then
    printf 'pacman'; return 0
  fi
  printf 'unknown'
  return 1
}

ELEVATE=""
elevate_cmd() {
  if [[ "${EUID:-$(id -u)}" -eq 0 ]]; then
    printf ''
  elif command -v sudo >/dev/null 2>&1; then
    printf 'sudo'
  elif command -v pkexec >/dev/null 2>&1; then
    printf 'pkexec'
  else
    printf ''
  fi
}

install_deps() {
  local pm
  pm="$(detect_pm)" || fail "Nenhum gerenciador de pacotes suportado encontrado."

  local packages
  case "$pm" in
    apt)
      packages="python3 python3-tk python3-pyside6.qtwidgets libnss3-tools openssl ca-certificates opensc p11-kit"
      ;;
    dnf)
      packages="python3 python3-tkinter python3-pyside6 nss-tools openssl ca-certificates opensc p11-kit p11-kit-trust"
      ;;
    zypper)
      packages="python3 python3-tk python3-pyside6 mozilla-nss-tools openssl ca-certificates opensc p11-kit"
      ;;
    pacman)
      packages="python tk pyside6 nss openssl ca-certificates opensc p11-kit"
      ;;
    *)
      warn "Gerenciador desconhecido. Instale manualmente: python3 + PySide6 (app v2) + tkinter (app v1) + nss-tools + openssl + ca-certificates."
      return 0
      ;;
  esac

  info "Detectado: $pm"
  info "Pacotes alvo: $packages"

  ELEVATE="$(elevate_cmd)"
  if [[ -z "$ELEVATE" && "${EUID:-$(id -u)}" -ne 0 ]]; then
    warn "Sem sudo/pkexec. Pule a instalacao de dependencias se preferir."
    read -r -p "Tentar instalar dependencias mesmo assim? [s/N] " resp
    case "$resp" in [sSyY]*) ;; *) info "Pulando dependencias."; return 0 ;; esac
  fi

  case "$pm" in
    apt)
      $ELEVATE apt-get update || warn "apt-get update teve avisos."
      $ELEVATE apt-get install -y $packages
      ;;
    dnf)
      $ELEVATE dnf install -y $packages
      ;;
    zypper)
      $ELEVATE zypper --non-interactive refresh || warn "zypper refresh teve avisos."
      $ELEVATE zypper --non-interactive install $packages
      ;;
    pacman)
      $ELEVATE pacman -Sy --noconfirm
      $ELEVATE pacman -S --noconfirm --needed $packages
      ;;
  esac
  ok "Dependencias instaladas."
}

copy_files() {
  info "Copiando arquivos para $PREFIX"
  mkdir -p "$PREFIX"

  local required=(
    "$SOURCE_ROOT/cert_installer_v2"
    "$SOURCE_ROOT/root_helper.sh"
    "$SOURCE_ROOT/run.sh"
    "$SOURCE_ROOT/run-v2.sh"
    "$SOURCE_ROOT/config.json"
  )
  local optional=(
    "$SOURCE_ROOT/cert_installer"
    "$SOURCE_ROOT/run-v1.sh"
    "$SOURCE_ROOT/requirements.txt"
    "$SOURCE_ROOT/assets"
    "$SOURCE_ROOT/README.md"
  )

  for item in "${required[@]}"; do
    [[ -e "$item" ]] || fail "arquivo obrigatorio ausente: $item"
    cp -r "$item" "$PREFIX/"
  done
  for item in "${optional[@]}"; do
    [[ -e "$item" ]] && cp -r "$item" "$PREFIX/" || true
  done

  chmod +x "$PREFIX/run.sh" "$PREFIX/run-v2.sh" "$PREFIX/root_helper.sh"
  [[ -f "$PREFIX/run-v1.sh" ]] && chmod +x "$PREFIX/run-v1.sh"
  find "$PREFIX" -type d -name '__pycache__' -prune -exec rm -rf {} + 2>/dev/null || true
  ok "Arquivos copiados."
}

install_launcher() {
  mkdir -p "$BIN_DIR"
  local launcher="$BIN_DIR/cerys-cert-installer"
  cat > "$launcher" <<'LAUNCHER'
#!/usr/bin/env bash
exec "PREFIX_PLACEHOLDER/run.sh" "$@"
LAUNCHER
  sed -i "s|PREFIX_PLACEHOLDER|$PREFIX|g" "$launcher"
  chmod +x "$launcher"
  ok "Launcher: $launcher"

  mkdir -p "$DESKTOP_DIR" "$ICON_DIR"
  cp "$SCRIPT_DIR/cerys-cert-installer.svg" "$ICON_DIR/cerys-cert-installer.svg"
  cp "$SCRIPT_DIR/cerys-cert-installer.desktop" "$DESKTOP_DIR/cerys-cert-installer.desktop"
  ok "Desktop entry: $DESKTOP_DIR/cerys-cert-installer.desktop"

  if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true
  fi

  if [[ ":$PATH:" != *":$BIN_DIR:"* ]]; then
    warn "$BIN_DIR nao esta no PATH. Adicione 'export PATH=\"$BIN_DIR:\$PATH\"' no seu shell rc."
  fi
}

uninstall() {
  info "Removendo $PREFIX e atalhos..."
  rm -rf "$PREFIX"
  rm -f "$BIN_DIR/cerys-cert-installer"
  rm -f "$DESKTOP_DIR/cerys-cert-installer.desktop"
  rm -f "$ICON_DIR/cerys-cert-installer.svg"
  ok "Desinstalado."
}

main() {
  local action="${1:-install}"
  case "$action" in
    install)
      info "Instalando Cerys Cert Installer..."
      install_deps
      copy_files
      install_launcher
      ok "Pronto. Rode: cerys-cert-installer"
      ;;
    uninstall|remove)
      uninstall
      ;;
    *)
      printf 'uso: %s [install|uninstall]\n' "$0"
      exit 1
      ;;
  esac
}

main "$@"
