#!/usr/bin/env bash
set -euo pipefail

# Garante que os utilitarios de sistema em sbin (update-ca-certificates,
# update-ca-trust, etc.) sejam encontrados mesmo quando o helper e chamado de um
# shell cujo PATH nao inclui /usr/sbin e /sbin (comum em `su` sem login).
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin${PATH:+:$PATH}"

log() {
  printf '[root] %s\n' "$*"
}

fail() {
  printf '[root] erro: %s\n' "$*" >&2
  exit 1
}

require_root() {
  if [[ "${EUID:-$(id -u)}" -ne 0 ]]; then
    fail "este helper precisa ser executado como root"
  fi
}

sanitize_name() {
  local raw="${1:-cerys-cert}"
  local sanitized
  sanitized="$(printf '%s' "$raw" | tr -cs 'A-Za-z0-9._-' '-')"
  sanitized="${sanitized##-}"
  sanitized="${sanitized%%-}"
  if [[ -z "$sanitized" ]]; then
    sanitized="cerys-cert"
  fi
  printf '%s' "$sanitized"
}

detect_package_manager() {
  if command -v apt-get >/dev/null 2>&1; then
    printf 'apt'
    return 0
  fi
  if command -v dnf >/dev/null 2>&1; then
    printf 'dnf'
    return 0
  fi
  if command -v zypper >/dev/null 2>&1; then
    printf 'zypper'
    return 0
  fi
  if command -v pacman >/dev/null 2>&1; then
    printf 'pacman'
    return 0
  fi
  printf 'unknown'
  return 1
}

detect_trust_store_layout() {
  if [[ -d /usr/local/share/ca-certificates ]] && command -v update-ca-certificates >/dev/null 2>&1; then
    printf 'debian'
    return 0
  fi
  if command -v update-ca-trust >/dev/null 2>&1; then
    printf 'fedora'
    return 0
  fi
  if [[ -d /etc/pki/trust/anchors ]] && command -v update-ca-certificates >/dev/null 2>&1; then
    printf 'suse'
    return 0
  fi
  if command -v trust >/dev/null 2>&1; then
    printf 'arch'
    return 0
  fi
  printf 'unknown'
  return 1
}

install_apt_packages() {
  require_root
  if [[ $# -eq 0 ]]; then
    fail "nenhum pacote informado para instalacao"
  fi

  local manager
  manager="$(detect_package_manager)" || fail "nenhum gerenciador de pacotes suportado encontrado"

  log "gerenciador detectado: $manager"
  log "instalando pacotes: $*"

  case "$manager" in
    apt)
      export DEBIAN_FRONTEND=noninteractive
      apt-get update || log "apt-get update terminou com avisos (seguindo mesmo assim)"
      apt-get install -y "$@"
      ;;
    dnf)
      dnf install -y "$@"
      ;;
    zypper)
      zypper --non-interactive refresh || log "zypper refresh terminou com avisos (seguindo mesmo assim)"
      zypper --non-interactive install "$@"
      ;;
    pacman)
      pacman -Sy --noconfirm
      pacman -S --noconfirm --needed "$@"
      ;;
    *)
      fail "gerenciador de pacotes desconhecido. Instale manualmente: $*"
      ;;
  esac

  log "pacotes instalados ou ja presentes"
}

_install_debian_layout() {
  local prefix="$1"
  shift
  local index=1
  local source dest
  for source in "$@"; do
    [[ -f "$source" ]] || fail "arquivo de certificado nao encontrado: $source"
    dest="/usr/local/share/ca-certificates/${prefix}-${index}.crt"
    install -m 0644 "$source" "$dest"
    log "copiado: $dest"
    index=$((index + 1))
  done
  log "atualizando trust store (update-ca-certificates)"
  update-ca-certificates
}

_install_fedora_layout() {
  local prefix="$1"
  shift
  local index=1
  local source dest
  mkdir -p /etc/pki/ca-trust/source/anchors
  for source in "$@"; do
    [[ -f "$source" ]] || fail "arquivo de certificado nao encontrado: $source"
    dest="/etc/pki/ca-trust/source/anchors/${prefix}-${index}.pem"
    install -m 0644 "$source" "$dest"
    log "copiado: $dest"
    index=$((index + 1))
  done
  log "atualizando trust store (update-ca-trust extract)"
  update-ca-trust extract
}

_install_suse_layout() {
  local prefix="$1"
  shift
  local index=1
  local source dest
  mkdir -p /etc/pki/trust/anchors
  for source in "$@"; do
    [[ -f "$source" ]] || fail "arquivo de certificado nao encontrado: $source"
    dest="/etc/pki/trust/anchors/${prefix}-${index}.pem"
    install -m 0644 "$source" "$dest"
    log "copiado: $dest"
    index=$((index + 1))
  done
  log "atualizando trust store (update-ca-certificates)"
  update-ca-certificates
}

_install_arch_layout() {
  local prefix="$1"
  shift
  local index=1
  local source dest
  mkdir -p /etc/ca-certificates/trust-source/anchors
  for source in "$@"; do
    [[ -f "$source" ]] || fail "arquivo de certificado nao encontrado: $source"
    dest="/etc/ca-certificates/trust-source/anchors/${prefix}-${index}.crt"
    install -m 0644 "$source" "$dest"
    log "copiado: $dest"
    index=$((index + 1))
  done
  log "atualizando trust store (trust extract-compat)"
  trust extract-compat
}

install_system_certs() {
  require_root

  local prefix="${1:-cerys-custom-ca}"
  shift || true

  if [[ $# -eq 0 ]]; then
    fail "nenhum certificado foi informado para o trust store"
  fi

  local safe_prefix
  safe_prefix="$(sanitize_name "$prefix")"

  local layout
  layout="$(detect_trust_store_layout)" || fail "nao consegui detectar o trust store do sistema"

  log "layout detectado: $layout"

  case "$layout" in
    debian) _install_debian_layout "$safe_prefix" "$@" ;;
    fedora) _install_fedora_layout "$safe_prefix" "$@" ;;
    suse)   _install_suse_layout   "$safe_prefix" "$@" ;;
    arch)   _install_arch_layout   "$safe_prefix" "$@" ;;
    *) fail "layout de trust store desconhecido" ;;
  esac

  log "trust store atualizado"
}

remove_system_certs() {
  require_root

  if [[ $# -eq 0 ]]; then
    fail "nenhum certificado foi informado para remocao"
  fi

  local layout
  layout="$(detect_trust_store_layout)" || fail "nao consegui detectar o trust store do sistema"

  local allowed_bases=()
  case "$layout" in
    debian) allowed_bases=("/usr/local/share/ca-certificates") ;;
    fedora) allowed_bases=("/etc/pki/ca-trust/source/anchors") ;;
    suse)   allowed_bases=("/etc/pki/trust/anchors") ;;
    arch)   allowed_bases=("/etc/ca-certificates/trust-source/anchors") ;;
    *) fail "layout de trust store desconhecido" ;;
  esac

  local source resolved base ok
  for source in "$@"; do
    resolved="$(readlink -f -- "$source")"
    [[ -n "$resolved" ]] || fail "nao consegui resolver o caminho: $source"
    ok=0
    for base in "${allowed_bases[@]}"; do
      if [[ "$resolved" == "$base/"* ]]; then
        ok=1
        break
      fi
    done
    [[ "$ok" == "1" ]] || fail "caminho fora do trust store local permitido: $resolved"
    case "$resolved" in
      *.crt|*.pem) ;;
      *) fail "extensao nao permitida (esperado .crt ou .pem): $resolved" ;;
    esac
    rm -f -- "$resolved"
    log "removido: $resolved"
  done

  case "$layout" in
    debian) update-ca-certificates ;;
    fedora) update-ca-trust extract ;;
    suse)   update-ca-certificates ;;
    arch)   trust extract-compat ;;
  esac

  log "trust store atualizado"
}

list_trust_store_dirs() {
  case "$(detect_trust_store_layout 2>/dev/null || echo unknown)" in
    debian) printf '%s\n' "/usr/local/share/ca-certificates" ;;
    fedora) printf '%s\n' "/etc/pki/ca-trust/source/anchors" ;;
    suse)   printf '%s\n' "/etc/pki/trust/anchors" ;;
    arch)   printf '%s\n' "/etc/ca-certificates/trust-source/anchors" ;;
    *) printf '\n' ;;
  esac
}

main() {
  local action="${1:-}"
  shift || true

  case "$action" in
    install-apt-packages)
      install_apt_packages "$@"
      ;;
    install-system-certs)
      install_system_certs "$@"
      ;;
    remove-system-certs)
      remove_system_certs "$@"
      ;;
    detect-package-manager)
      detect_package_manager
      ;;
    detect-trust-store-layout)
      detect_trust_store_layout
      ;;
    list-trust-store-dirs)
      list_trust_store_dirs
      ;;
    *)
      fail "acao desconhecida: ${action:-<vazia>}"
      ;;
  esac
}

main "$@"
