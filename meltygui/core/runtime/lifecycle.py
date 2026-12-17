"""Session-lifetime check for long-running threads.

`module_is_live(globals())` is the exit test for a daemon loop: it is True
while the caller's module dict is the one registered under its name. A
hotswap re-execs into the same dict, so the check survives it; a fresh import
binds a new module object, so a loop started by the old one sees False on its
next iteration and returns instead of pinning the old module's graph.
"""
import sys


def module_is_live(module_globals):
    mod = sys.modules.get(module_globals.get("__name__"))
    return mod is not None and getattr(mod, "__dict__", None) is module_globals
