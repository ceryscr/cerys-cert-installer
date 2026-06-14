#!/usr/bin/env bash
# Launcher do Cerys Cert Installer v2 (PySide6).
# Mesma estrutura de elevacao do run.sh original, mas chama o app v2 (Qt).
#
# Na abertura garante o MINIMO de dependencias de runtime (PySide6 + ferramentas
# NSS + openssl + ca-certificates) instalando pelo gerenciador da distro quando
# faltar. Para o conjunto completo (smartcard/PKCS#11, etc.) use
# ./packaging/install.sh.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HELPER="$SCRIPT_DIR/root_helper.sh"

need_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    printf 'Dependencia ausente: %s\n' "$1" >&2
    exit 1
  fi
}

python_has_pyside6() {
  python3 - <<'PY' >/dev/null 2>&1
import PySide6.QtWidgets  # noqa
PY
}

# Conjunto minimo de pacotes de runtime, por gerenciador de pacotes.
# apt: python3-pyside6.qtwidgets puxa qtcore/qtgui como dependencia.
detect_runtime_packages() {
  if command -v apt-get >/dev/null 2>&1; then
    printf 'python3-pyside6.qtwidgets libnss3-tools openssl ca-certificates'
    return 0
  fi
  if command -v dnf >/dev/null 2>&1; then
    printf 'python3-pyside6 nss-tools openssl ca-certificates'
    return 0
  fi
  if command -v zypper >/dev/null 2>&1; then
    printf 'python3-pyside6 mozilla-nss-tools openssl ca-certificates'
    return 0
  fi
  if command -v pacman >/dev/null 2>&1; then
    printf 'pyside6 nss openssl ca-certificates'
    return 0
  fi
  printf 'python3-pyside6'
  return 1
}

# 0 se o minimo esperado ja esta presente (nada a instalar).
runtime_deps_ok() {
  python_has_pyside6 || return 1
  command -v certutil >/dev/null 2>&1 || return 1
  command -v pk12util >/dev/null 2>&1 || return 1
  command -v openssl  >/dev/null 2>&1 || return 1
  # trust store: basta um dos atualizadores conhecidos existir.
  command -v update-ca-certificates >/dev/null 2>&1 \
    || command -v update-ca-trust    >/dev/null 2>&1 \
    || command -v trust              >/dev/null 2>&1 \
    || return 1
  return 0
}

# Instala o minimo de dependencias ja elevado. Recebe a lista de pacotes em $@.
# Tenta o gerenciador da distro e, se o PySide6 ainda faltar, cai para pip.
ensure_runtime_deps_as_root() {
  if runtime_deps_ok; then
    return 0
  fi
  printf 'Instalando dependencias minimas: %s\n' "$*"
  "$SCRIPT_DIR/root_helper.sh" install-apt-packages "$@" \
    || printf 'Instalacao de pacotes terminou com avisos; verificando assim mesmo...\n' >&2
  if python_has_pyside6; then
    return 0
  fi
  # Fallback so para o PySide6 (Debian 13+ exige --break-system-packages).
  python3 -m pip install --break-system-packages --upgrade "PySide6>=6.6" 2>/dev/null \
    || python3 -m pip install --user --upgrade "PySide6>=6.6" 2>/dev/null \
    || true
  python_has_pyside6
}

find_xauthority() {
  local candidate
  for candidate in \
    "${XAUTHORITY:-}" \
    "$HOME/.Xauthority" \
    "/run/user/${UID}/gdm/Xauthority" \
    "/run/user/${UID}/lightdm/xauthority" \
    "/run/user/${UID}/sddm/xauthority" \
    "/var/run/lightdm/${USER}/xauthority"; do
    if [[ -n "$candidate" && -r "$candidate" ]]; then
      printf '%s' "$candidate"
      return 0
    fi
  done
  return 1
}

GRANTED_XHOST=0
grant_root_x_access() {
  if [[ -z "${DISPLAY:-}" ]] || ! command -v xhost >/dev/null 2>&1; then
    return
  fi
  if xhost +SI:localuser:root >/dev/null 2>&1; then
    GRANTED_XHOST=1
  fi
}
revoke_root_x_access() {
  if [[ "$GRANTED_XHOST" == "1" ]] && command -v xhost >/dev/null 2>&1; then
    xhost -SI:localuser:root >/dev/null 2>&1 || true
    GRANTED_XHOST=0
  fi
}

# Quando o app ja roda como root (ex.: iniciado de um shell root), $USER/$HOME
# podem apontar para root, e nao para o usuario do desktop cujo navegador deve
# receber o certificado. Aqui descobrimos o usuario de login real para instalar
# no NSS/Firefox/HOME certo (evita "mkdir: cannot create directory '/root'").
detect_login_user() {
  local u=""
  if [[ -n "${SUDO_USER:-}" && "${SUDO_USER}" != "root" ]]; then
    u="$SUDO_USER"
  fi
  if [[ -z "$u" && -n "${PKEXEC_UID:-}" ]]; then
    u="$(getent passwd "$PKEXEC_UID" 2>/dev/null | cut -d: -f1)"
  fi
  if [[ -z "$u" ]]; then
    u="$(logname 2>/dev/null || true)"
  fi
  if [[ -z "$u" || "$u" == "root" ]]; then
    # Dono do arquivo XAUTHORITY / da sessao grafica ativa.
    local xa; xa="$(find_xauthority 2>/dev/null || true)"
    [[ -n "$xa" ]] && u="$(stat -c '%U' "$xa" 2>/dev/null || true)"
  fi
  if [[ -z "$u" ]]; then
    u="${USER:-root}"
  fi
  printf '%s' "$u"
}

# HOME do usuario alvo, lido do passwd (consistente com o usuario resolvido).
home_of_user() {
  local h; h="$(getent passwd "$1" 2>/dev/null | cut -d: -f6)"
  [[ -z "$h" ]] && h="${HOME:-/root}"
  printf '%s' "$h"
}

launch_app_as_root() {
  local target_home target_user
  if [[ "${EUID:-$(id -u)}" -eq 0 ]]; then
    target_user="$(detect_login_user)"
    target_home="$(home_of_user "$target_user")"
  else
    target_user="${USER:-$(id -un)}"
    target_home="$HOME"
  fi
  local need_deps=0

  if ! runtime_deps_ok; then
    need_deps=1
  fi

  local runtime_packages
  runtime_packages="$(detect_runtime_packages)"

  if [[ "${EUID:-$(id -u)}" -eq 0 ]]; then
    if [[ "$need_deps" == "1" ]]; then
      ensure_runtime_deps_as_root $runtime_packages || {
        printf 'Nao consegui garantir as dependencias minimas. Instale manualmente: %s\n' "$runtime_packages" >&2
        exit 1
      }
    fi
    export CERYS_TARGET_HOME="$target_home"
    export CERYS_TARGET_USER="$target_user"
    export PYTHONPATH="$SCRIPT_DIR"
    cd "$SCRIPT_DIR"
    exec python3 -m cert_installer_v2.app
  fi

  local xauth_path
  xauth_path="$(find_xauthority 2>/dev/null || true)"

  grant_root_x_access
  trap revoke_root_x_access EXIT INT TERM

  if command -v pkexec >/dev/null 2>&1; then
    pkexec env \
      "SCRIPT_DIR=$SCRIPT_DIR" \
      "CERYS_TARGET_HOME=$target_home" \
      "CERYS_TARGET_USER=$target_user" \
      "CERYS_NEED_DEPS=$need_deps" \
      "CERYS_RUNTIME_PACKAGES=$runtime_packages" \
      "DISPLAY=${DISPLAY:-}" \
      "XAUTHORITY=${xauth_path}" \
      "XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-}" \
      "LANG=${LANG:-C.UTF-8}" \
      "LC_ALL=${LC_ALL:-}" \
      "QT_QPA_PLATFORM=${QT_QPA_PLATFORM:-xcb}" \
      /bin/bash -lc '
        set -euo pipefail
        cd "$SCRIPT_DIR"
        if [[ "${CERYS_NEED_DEPS:-0}" == "1" ]]; then
          ./root_helper.sh install-apt-packages ${CERYS_RUNTIME_PACKAGES} || true
          if ! python3 -c "import PySide6.QtWidgets" 2>/dev/null; then
            python3 -m pip install --break-system-packages --upgrade "PySide6>=6.6" 2>/dev/null || true
          fi
        fi
        export PYTHONPATH="$SCRIPT_DIR"
        exec python3 -m cert_installer_v2.app
      '
    return
  fi

  if command -v sudo >/dev/null 2>&1; then
    sudo --preserve-env=DISPLAY,XDG_RUNTIME_DIR,LANG,LC_ALL,QT_QPA_PLATFORM env \
      "SCRIPT_DIR=$SCRIPT_DIR" \
      "CERYS_TARGET_HOME=$target_home" \
      "CERYS_TARGET_USER=$target_user" \
      "CERYS_NEED_DEPS=$need_deps" \
      "CERYS_RUNTIME_PACKAGES=$runtime_packages" \
      "XAUTHORITY=${xauth_path}" \
      /bin/bash -lc '
        set -euo pipefail
        cd "$SCRIPT_DIR"
        if [[ "${CERYS_NEED_DEPS:-0}" == "1" ]]; then
          ./root_helper.sh install-apt-packages ${CERYS_RUNTIME_PACKAGES} || true
          if ! python3 -c "import PySide6.QtWidgets" 2>/dev/null; then
            python3 -m pip install --break-system-packages --upgrade "PySide6>=6.6" 2>/dev/null || true
          fi
        fi
        export PYTHONPATH="$SCRIPT_DIR"
        exec python3 -m cert_installer_v2.app
      '
    return
  fi

  printf 'Nao encontrei pkexec nem sudo para elevar privilegios.\n' >&2
  exit 1
}

main() {
  need_cmd python3
  launch_app_as_root
}

main "$@"
