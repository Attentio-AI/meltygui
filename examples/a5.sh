#!/bin/bash
set -eu
base=$(cd "$(dirname "$0")/.." && pwd)
out=/home/lukas/Desktop/melty-wave1-results/A5/${A5_RUN:-live}
python=$base/.venv/bin/python
if [ "${A5_STOCK:-0}" = 1 ]; then
    python=$base/.stock/.venv/bin/python
    out=$out-stock
fi
mkdir -p "$out"
cd "$out"
export XDG_CONFIG_HOME=$out/config XDG_STATE_HOME=$out/state XDG_CACHE_HOME=$out/cache XDG_DATA_HOME=$out/data
export PYTHONDONTWRITEBYTECODE=1 A5_OUT=$out
if [ "$#" = 0 ]; then
    cp "$base/examples/a5.py" .
    if [ ! -f a5_look.py ]; then cp "$base/examples/a5_look.py" .; fi
    set -- "$out/a5.py"
fi
exec "$python" "$@"
