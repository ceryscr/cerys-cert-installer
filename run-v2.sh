#!/usr/bin/env bash
# Launcher do Cerys Cert Installer v2 (PySide6).
# Mesma estrutura de elevacao do run.sh original, mas chama o app v2.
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
import PySide6  # noqa
PY
}

ensure_pyside6() {
  if python_has_pyside6; then
    return 0
  fi
  printf 'PySide6 nao encontrado. Tentando instalar via pip --user...\n'
  if ! command -v pip3 >/dev/null 2>&1 && ! python3 -m pip --version >/dev/null 2>&1; then
    printf 'pip nao encontrado. Instale python3-pip e tente de novo.\n' >&2
    return 1
  fi
  python3 -m pip install --user --upgrade "PySide6>=6.6" || return 1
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

launch_app_as_root() {
  local target_home="$HOME"
  local target_user="${USER:-$(id -un)}"

  ensure_pyside6 || {
    printf 'Nao consegui garantir PySide6. Instale manualmente:\n  python3 -m pip install --user PySide6\n' >&2
    exit 1
  }

  if [[ "${EUID:-$(id -u)}" -eq 0 ]]; then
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
      "PYTHONPATH=$SCRIPT_DIR" \
      "DISPLAY=${DISPLAY:-}" \
      "XAUTHORITY=${xauth_path}" \
      "XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-}" \
      "LANG=${LANG:-C.UTF-8}" \
      "LC_ALL=${LC_ALL:-}" \
      "QT_QPA_PLATFORM=${QT_QPA_PLATFORM:-xcb}" \
      /bin/bash -lc '
        set -euo pipefail
        cd "$SCRIPT_DIR"
        exec python3 -m cert_installer_v2.app
      '
    return
  fi

  if command -v sudo >/dev/null 2>&1; then
    sudo --preserve-env=DISPLAY,XDG_RUNTIME_DIR,LANG,LC_ALL,QT_QPA_PLATFORM env \
      "SCRIPT_DIR=$SCRIPT_DIR" \
      "CERYS_TARGET_HOME=$target_home" \
      "CERYS_TARGET_USER=$target_user" \
      "PYTHONPATH=$SCRIPT_DIR" \
      "XAUTHORITY=${xauth_path}" \
      /bin/bash -lc '
        set -euo pipefail
        cd "$SCRIPT_DIR"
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
