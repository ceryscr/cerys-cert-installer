#!/usr/bin/env bash
# Launcher padrao do Cerys Cert Installer.
#
# A partir de agora o app padrao e a v2 (interface Qt/PySide6): seletor de
# arquivo nativo do sistema + arrastar-e-soltar o certificado direto na janela.
#
# A versao antiga em Tk continua disponivel em ./run-v1.sh, caso precise.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec "$SCRIPT_DIR/run-v2.sh" "$@"
