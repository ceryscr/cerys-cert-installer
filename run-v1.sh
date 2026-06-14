#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HELPER="$SCRIPT_DIR/root_helper.sh"

need_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    printf 'Dependencia ausente: %s\n' "$1" >&2
    exit 1
  fi
}

python_has_tk() {
  python3 - <<'PY' >/dev/null 2>&1
import tkinter
PY
}

detect_tk_package() {
  if command -v apt-get >/dev/null 2>&1; then
    printf 'python3-tk'
    return 0
  fi
  if command -v dnf >/dev/null 2>&1; then
    printf 'python3-tkinter'
    return 0
  fi
  if command -v zypper >/dev/null 2>&1; then
    printf 'python3-tk'
    return 0
  fi
  if command -v pacman >/dev/null 2>&1; then
    printf 'tk'
    return 0
  fi
  printf 'python3-tk'
  return 1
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
  local need_tk=0

  if ! python_has_tk; then
    need_tk=1
  fi

  local tk_package
  tk_package="$(detect_tk_package)"

  if [[ "${EUID:-$(id -u)}" -eq 0 ]]; then
    if [[ "$need_tk" == "1" ]]; then
      "$HELPER" install-apt-packages "$tk_package"
    fi
    export CERYS_TARGET_HOME="$target_home"
    export CERYS_TARGET_USER="$target_user"
    export PYTHONPATH="$SCRIPT_DIR"
    cd "$SCRIPT_DIR"
    exec python3 -m cert_installer.app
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
      "CERYS_NEED_TK=$need_tk" \
      "CERYS_TK_PACKAGE=$tk_package" \
      "DISPLAY=${DISPLAY:-}" \
      "XAUTHORITY=${xauth_path}" \
      "XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-}" \
      "LANG=${LANG:-C.UTF-8}" \
      "LC_ALL=${LC_ALL:-}" \
      /bin/bash -lc '
        set -euo pipefail
        cd "$SCRIPT_DIR"
        if [[ "${CERYS_NEED_TK:-0}" == "1" ]]; then
          ./root_helper.sh install-apt-packages "${CERYS_TK_PACKAGE:-python3-tk}"
        fi
        export PYTHONPATH="$SCRIPT_DIR"
        exec python3 -m cert_installer.app
      '
    return
  fi

  if command -v sudo >/dev/null 2>&1; then
    sudo --preserve-env=DISPLAY,XDG_RUNTIME_DIR,LANG,LC_ALL env \
      "SCRIPT_DIR=$SCRIPT_DIR" \
      "CERYS_TARGET_HOME=$target_home" \
      "CERYS_TARGET_USER=$target_user" \
      "CERYS_NEED_TK=$need_tk" \
      "CERYS_TK_PACKAGE=$tk_package" \
      "XAUTHORITY=${xauth_path}" \
      /bin/bash -lc '
        set -euo pipefail
        cd "$SCRIPT_DIR"
        if [[ "${CERYS_NEED_TK:-0}" == "1" ]]; then
          ./root_helper.sh install-apt-packages "${CERYS_TK_PACKAGE:-python3-tk}"
        fi
        export PYTHONPATH="$SCRIPT_DIR"
        exec python3 -m cert_installer.app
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
