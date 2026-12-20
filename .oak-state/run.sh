#!/bin/sh
# Launches a demo with session, config and cache kept inside this worktree.
cd /home/lukas/Desktop/meltygui-runs-tree-oak-trace
export XDG_CONFIG_HOME=$PWD/.oak-state/config XDG_STATE_HOME=$PWD/.oak-state/state XDG_DATA_HOME=$PWD/.oak-state/data XDG_CACHE_HOME=$PWD/.oak-state/cache
exec .venv/bin/python "$@"
