"""Which source is the project's: editable roots, project roots, and `Address`, a span of a file.

    add_editable_root(file)             # the project holding `file` is editable source (app.py, per app)
    is_editable_source(path)            # inside a registered project tree, not a library
    project_root_of(file)               # the nearest folder with a project marker (`_PROJECT_MARKERS`)
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path


# ╔══════════════════════════════════════════════════════════════════════════════╗
# ║  Library write guard                                                         ║
# ╚══════════════════════════════════════════════════════════════════════════════╝
# The editor resolves a class/function/module to its source FILE and edits a line
# span in place. Nothing stops `type(value)` from being a class that lives in a
# third-party package - and a wrong resolve once silently deleted a field from
# libcst's own whitespace.py, breaking the parser. We are an editor for THIS
# project's code, never for installed libraries, so every resolve/write checks
# this gate. Returning False makes resolve_address return None (editor displays
# "can't resolve") and makes the save functions skip the write - fail closed.

# Project root: this file is .../src/lsd/gl_gui/view/core_conversion/address.py
# → parents[5] is the repo root (the dir that contains `src/`).
from meltygui.core.runtime.paths import PACKAGE_ROOT
_PROJECT_ROOT = PACKAGE_ROOT.parent

# Every tree whose code the editor may resolve, edit and hotswap: this
# checkout itself and each meltygui APP's own project (registered by
# app.glfw_window for the window function's file, and by app.boot for
# the main module - an app outside this repo is otherwise "library source"
# to every view codec, so its `@glfw_window(tint=...)` never loads as an
# input source and a header tint property falls through to the draw_state,
# 09-12). Resolved paths, first registration defines the order.
_EDITABLE_ROOTS = ([_PROJECT_ROOT] if (_PROJECT_ROOT / ".git").exists()
                   and not {"site-packages", "dist-packages"} & set(_PROJECT_ROOT.parts) else [])


def editable_roots():
    """The registered project roots (resolved Paths), the checkout first."""
    return tuple(_EDITABLE_ROOTS)


def add_editable_root(path) -> Path | None:
    """Register a project tree as editable source — the directory `path`,
    or the PROJECT ROOT of a file `path` (see project_root_of). Idempotent;
    a library install (site-packages, a venv) is never registered. Returns
    the root registered, or None when refused."""
    from meltygui.model.file_location_model import is_remote
    if is_remote(path):
        return None
    try:
        p = Path(path).expanduser().resolve()
    except (OSError, ValueError):
        return None
    root = p if p.is_dir() else project_root_of(p)
    if root is None or _LIBRARY_PARTS & set(root.parts):
        return None
    if root not in _EDITABLE_ROOTS:
        _EDITABLE_ROOTS.append(root)
        _EDITABLE_SOURCE_CACHE.clear()
    return root


# Files that mark a project's root when walking up from one of its sources.
_PROJECT_MARKERS = (".git", "pyproject.toml", "setup.py", "setup.cfg")


def project_root_of(file) -> Path | None:
    """The nearest ancestor of `file` carrying a project marker
    (_PROJECT_MARKERS), else the file's own directory; None when the file
    has no directory."""
    try:
        p = Path(file).resolve()
    except (OSError, ValueError):
        return None
    start = p.parent if not p.is_dir() else p
    for d in (start, *start.parents):
        if any((d / m).exists() for m in _PROJECT_MARKERS):
            return d
    return start


# str(source_file) -> bool. Whether a path is project source never changes
# within a session, but resolve() walks every path component with an
# lstat+readlink - ~30 GIO round-trips - and this gate runs per FRAME per code
# view (resolve_address). Under a CPU-bound background thread each round-trip
# waits up to a poll interval, so the uncached gate alone stretched frames by
# hundreds of ms (all-thread sampling 2026-07-31: ~half the render thread's
# slow samples were in realpath under this call). Bounded and cleared on hotswap.
_EDITABLE_SOURCE_CACHE = {}


def is_editable_source(source_file) -> bool:
    """True only for source inside a registered project tree (editable_roots:
    this checkout and every meltygui app's own project). Library code
    (site-packages / dist-packages / the venv / the stdlib) is read-only to
    the editor, so we never resolve or write to it."""
    key = str(source_file)
    got = _EDITABLE_SOURCE_CACHE.get(key)
    if got is not None:
        return got
    try:
        p = Path(source_file).resolve()
    except (OSError, ValueError):
        return False
    ok = True
    if _ios_bundle_source(p) or {"site-packages", "dist-packages"} & set(p.parts):
        ok = False
    else:
        ok = any(p.is_relative_to(root) for root in _EDITABLE_ROOTS)
    if len(_EDITABLE_SOURCE_CACHE) > 4096:
        _EDITABLE_SOURCE_CACHE.clear()
    _EDITABLE_SOURCE_CACHE[key] = ok
    return ok


_LIBRARY_PARTS = frozenset({"site-packages", "dist-packages", "venv", ".venv",
                            "node_modules"})


def _ios_bundle_source(path: Path) -> bool:
    # Signed iOS bundles can report writable POSIX modes/access(), while the
    # sandbox rejects writes. This includes app source registered as a project.
    return sys.platform == "ios" and any(part.endswith(".app") for part in path.parts)


@dataclass
class FileMeta:

    mtime: float
    size: int

    def __eq__(self, other):
        if not isinstance(other, FileMeta):
            return NotImplemented

        return self.mtime == other.mtime and self.size == other.size

class Address:

    # An Address is identified by its LOCATION - (path, start, end) - not its
    # contents. Construction must stay cheap (it runs during resolve_address); hashing
    # the file (a full read + md5 on every construct) was both slow and the wrong
    # identity: two copies of the same span ARE the same address regardless of what
    # the span currently holds. Null defaults so __hash__/__eq__ work on a `self`
    # a live-view stack window captured pre-__init__.
    start = None
    end = None

    def __init__(self, path, start=None, end=None, source=None, watcher_ds=None):
        from meltygui.model.file_location_model import file_path
        self.path = file_path(path).resolve()
        self.start = start
        self.end = end
        self.source = source
        self._watcher_ds = watcher_ds

    def get_meta(self) -> FileMeta:
        s = self.path.stat()
        return FileMeta(mtime=s.st_mtime, size=s.st_size)

    def __eq__(self, other):
        if not isinstance(other, Address):
            return NotImplemented
        return (self.path == other.path
                and self.start == other.start
                and self.end == other.end)

    def __hash__(self):
        return hash((self.path, self.start, self.end))
