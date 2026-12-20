#!/bin/sh
# Private XDG state for local demo runs.
W=/home/lukas/Desktop/meltygui-runs-tree-ash-picker
cd "$W" && XDG_STATE_HOME=$W/.scratch/state XDG_CACHE_HOME=$W/.scratch/cache XDG_DATA_HOME=$W/.scratch/data XDG_CONFIG_HOME=$W/.scratch/config exec .venv/bin/python "$@"
