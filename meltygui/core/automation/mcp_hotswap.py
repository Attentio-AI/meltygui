"""Hotswap a project source file into the running process.

Applies code edits to a live app without a restart (an agent's tool, a file
watcher such as cleanslate's font_cleanroom/live_rule.py). It reuses the
in-place hotswap rather than re-implementing it:

* ``_recompile_module`` (code/hotswap.py) compiles the new source and patches
  every function/class in the module **in place**: imported names, live
  instances and @gui views keep working because their ``__code__`` is
  overwritten rather than the objects being replaced (core/definition_hotswap.py).
* It registers a rollback with ``hotswap_guard``; ``hotswap_guard.handle_exception``
  reverts a swapped definition that raises at run time. No @gui error boundary
  calls it yet, so a runtime error is reported, not rolled back.
* ``is_editable_source`` is the fail-closed gate: only paths inside the project
  tree are ever compiled or written.
"""

import sys
from pathlib import Path


def _resolve_module(path):
    """Find the live module object loaded from `path` (resolved), or None."""
    target = Path(path).resolve()
    for mod in list(sys.modules.values()):
        f = getattr(mod, "__file__", None)
        if not f:
            continue
        try:
            if Path(f).resolve() == target:
                return mod
        except (OSError, ValueError):
            continue
    return None


def hotswap_file(path, source=None):
    """Recompile `path`'s module into the running process and return a status line.

    If `source` is None, the file's current on-disk contents are reloaded. If
    `source` is given, it is hotswapped first and persisted to disk only after a
    clean compile, so a syntax error never leaves broken code on disk.
    """
    # Imported lazily: a caller that only might hotswap does not load the code stack.
    from meltygui.code.hotswap import _recompile_module
    from meltygui.code.fileref import is_editable_source

    p = Path(path).resolve()
    if not is_editable_source(p):
        return f"refusing to hotswap source outside the project tree: {p}"
    if source is None and not p.exists():
        return f"no such file: {p}"

    module = _resolve_module(p)
    if module is None:
        return (f"no live module is loaded from {p} — nothing to hotswap. "
                f"(The file must already be imported in the running process.)")

    provided = source is not None
    if not provided:
        try:
            source = p.read_text(encoding="utf-8")
        except Exception as e:
            return f"could not read {p}: {e}"

    # Swap the live module from the in-memory source first; only touch disk on
    # success. _recompile_module RAISES on a syntax error (its compile() runs
    # before anything is touched) and RETURNS the exception on an exec-time
    # error, after putting the module's previous names back - handle both.
    try:
        err = _recompile_module(module, source, str(p))
    except Exception as e:
        err = e
    if err is not None:
        return (f"hotswap FAILED for {module.__name__} ({p.name}): "
                f"{type(err).__name__}: {err} — module names restored, disk unchanged")

    if provided:
        try:
            p.write_text(source, encoding="utf-8")
        except Exception as e:
            return (f"hotswapped {module.__name__} live, but FAILED to persist to disk: {e} "
                    f"— change will be lost on restart")

    # Refresh the line cache in BOTH paths - a from-disk reload means the file
    # was just changed by an external editor, so linecache may still hold the
    # pre-save content, and getsourcelines-based span resolution would splice
    # at wrong offsets.
    import linecache
    linecache.checkcache(str(p))

    # Wake the render loop so the new code runs on the next frame.
    try:
        from meltygui.core.windowing.glfw_utils import request_render
        request_render()
    except Exception:
        pass

    verb = "applied + saved to disk" if provided else "reloaded from disk"
    return (f"hotswapped {module.__name__} ({p.name}) — {verb}. "
            f"Every function/class in the file was patched in place, keeping "
            f"its identity and live instances.")
