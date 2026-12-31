#!/bin/sh
set -eu
cd "$(dirname "$0")/.."

python=${PYTHON:-.venv/bin/python}
if ! command -v "$python" >/dev/null 2>&1; then
  echo "Python environment missing. Run make setup from the repository root." >&2
  exit 1
fi
exec "$python" scripts/demo.py "$@"
