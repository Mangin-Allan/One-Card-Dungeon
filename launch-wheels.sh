#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
WHEEL_DIR="$SCRIPT_DIR/dist"
VENV_DIR="$SCRIPT_DIR/.venv"

case "$(uname -s)" in
    Linux*)
        VENV_SCRIPTS="$VENV_DIR/bin"
            VENV_PYTHON="$VENV_SCRIPTS/python"
        APP_COMMAND="$VENV_SCRIPTS/one-card-dungeon"
        ;;
    Darwin*)
        VENV_SCRIPTS="$VENV_DIR/bin"
            VENV_PYTHON="$VENV_SCRIPTS/python"
        APP_COMMAND="$VENV_SCRIPTS/one-card-dungeon"
        ;;
    MINGW*|MSYS*|CYGWIN*)
        VENV_SCRIPTS="$VENV_DIR/Scripts"
            VENV_PYTHON="$VENV_SCRIPTS/python.exe"
        APP_COMMAND="$VENV_SCRIPTS/one-card-dungeon.exe"
        ;;
    *)
        printf 'Système non pris en charge : %s\n' "$(uname -s)" >&2
        exit 1
        ;;
esac

if command -v python3 >/dev/null 2>&1; then
    PYTHON=python3
elif command -v python >/dev/null 2>&1; then
    PYTHON=python
else
    printf 'Python 3.11 ou supérieur est requis.\n' >&2
    exit 1
fi

shopt -s nullglob
WHEELS=("$WHEEL_DIR"/*.whl)
if ((${#WHEELS[@]} == 0)); then
    printf 'Aucune wheel trouvée dans %s\n' "$WHEEL_DIR" >&2
    exit 1
fi

"$PYTHON" -m venv "$VENV_DIR"
"$VENV_PYTHON" -m pip install --find-links="$WHEEL_DIR" "${WHEELS[@]}"
exec "$APP_COMMAND"