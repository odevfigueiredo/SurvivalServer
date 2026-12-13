#!/usr/bin/env bash
# Prepara somente os arquivos alterados em um diretório novo.
set -euo pipefail
[[ $# == 2 ]] || { printf '%s\n' "Uso: $0 BASE_DESCARTÁVEL SAÍDA_NOVA" >&2; exit 2; }
here=$(cd -- "$(dirname -- "$0")" && pwd)
exec python3 "$here/../../prepare.py" 2 "$1" "$2"
