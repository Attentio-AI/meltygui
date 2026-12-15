#!/bin/bash
set -eu
root="$(cd "$(dirname "$0")/../.." && pwd)"
export A2_OUT="${A2_OUT:-/home/lukas/Desktop/melty-wave1-results/A2/live}"
export HOME="$A2_OUT/home" XDG_CACHE_HOME="$A2_OUT/cache" XDG_CONFIG_HOME="$A2_OUT/config" XDG_STATE_HOME="$A2_OUT/state" PYTHONDONTWRITEBYTECODE=1
mkdir -p "$HOME" "$XDG_CACHE_HOME" "$XDG_CONFIG_HOME" "$XDG_STATE_HOME"
cd "$A2_OUT"
exec "$root/.venv/bin/python" -u "$root/examples/a2/app.py" "$@"
