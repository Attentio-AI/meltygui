#!/bin/sh
# Run an example with XDG state kept inside this worktree.
cd /home/lukas/Desktop/meltygui-runs-tree-ash-trace
S=$PWD/.state
exec env XDG_CONFIG_HOME=$S/config XDG_CACHE_HOME=$S/cache XDG_DATA_HOME=$S/data XDG_STATE_HOME=$S/state .venv/bin/python "$@"
