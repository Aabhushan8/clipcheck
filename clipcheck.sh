#!/usr/bin/env bash
# ClipCheck launcher — run from any directory:  ./clipcheck.sh check --video ...
# Uses the product's own .venv when install.sh has been run, else system python3.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [ -x "$HERE/.venv/bin/python" ]; then
  PY="$HERE/.venv/bin/python"
else
  PY="python3"
fi
export PYTHONPATH="$HERE${PYTHONPATH:+:$PYTHONPATH}"
exec "$PY" -m clipcheck "$@"
