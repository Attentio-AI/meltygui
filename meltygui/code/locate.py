"""Where running code lives: the modules a file is loaded as, the function a line is in, and the
file's text as the editor has it.

    fn = enclosing_function(filename, lineno)   # the live function whose def is nearest above the line
    module = module_for_file(path)              # the live module loaded from the file, or None
    text, version = current(path)               # an open `File`'s text, else the disk's

Levers: `MTIME_TTL` (how long a file's mtime is trusted before it is read again).
"""
import inspect
import os
import sys
import time
import types
from pathlib import Path

MTIME_TTL = 0.25

_functions = {}     # (path, line, mtime) -> function or None
_paths = {}         # str(path) -> resolved Path
_mtimes = {}        # str(path) -> (mtime, monotonic time read)


def resolved(path):
    """`Path(path).resolve()`, kept for the session."""
    found = _paths.get(path)
    if found is None:
        if len(_paths) > 4096:
            _paths.clear()
        found = _paths[path] = Path(path).resolve()
    return found


def modules_for_file(path):
    """Every live module whose `__file__` is `path` (resolved), the most populated first: a file
    imported under two names can leave one of them a stub."""
    name = path.name
    found = []
    for module in list(sys.modules.values()):
        file = getattr(module, '__file__', None)
        if not file or os.path.basename(file) != name:
            continue
        try:
            if Path(file).resolve() == path:
                found.append(module)
        except (OSError, ValueError):
            continue
    found.sort(key=lambda module: len(vars(module)), reverse=True)
    return found


def module_for_file(path):
    modules = modules_for_file(Path(path).resolve())
    return modules[0] if modules else None


def _mtime(path):
    now = time.monotonic()
    held = _mtimes.get(str(path))
    if held is not None and now - held[1] < MTIME_TTL:
        return held[0]
    try:
        mtime = path.stat().st_mtime
    except OSError:
        mtime = None
    if len(_mtimes) > 4096:
        _mtimes.clear()
    _mtimes[str(path)] = (mtime, now)
    return mtime


def enclosing_function(filename, lineno):
    """The live function whose `def` is the nearest at or above (filename, lineno), through the
    module's functions and the classes defined in it. None for a closure or a nested def. A
    function that publishes for a run from another process (`__fnrun_exec__`) wins a tie."""
    try:
        target = resolved(str(filename))
    except (OSError, ValueError):
        return None
    key = (str(target), lineno, _mtime(target))
    if key in _functions:
        return _functions[key]
    modules = modules_for_file(target)
    best = [None, -1]

    def consider(fn):
        inner = inspect.unwrap(fn)
        code = getattr(inner, '__code__', None)
        if code is None:
            return
        try:
            same = resolved(code.co_filename) == target
        except (OSError, ValueError):
            same = code.co_filename == str(target)
        first = code.co_firstlineno
        if same and first <= lineno and (first > best[1] or (
                first == best[1] and getattr(inner, '__fnrun_exec__', False)
                and not getattr(best[0], '__fnrun_exec__', False))):
            best[:] = inner, first

    names = {getattr(module, '__name__', None) for module in modules}
    seen = set()

    def walk(scope):
        # Only into classes defined in the file's modules: an imported class can refer to itself.
        if id(scope) in seen:
            return
        seen.add(id(scope))
        for value in list(vars(scope).values()):
            if isinstance(value, types.FunctionType):
                consider(value)
            elif isinstance(value, (staticmethod, classmethod)) and isinstance(value.__func__, types.FunctionType):
                consider(value.__func__)
            elif isinstance(value, type) and getattr(value, '__module__', None) in names:
                walk(value)

    for module in modules:
        walk(module)
    _functions[key] = best[0]
    return best[0]


def forget(path):
    """Drop what `enclosing_function` remembers of the file at `path`."""
    path = str(path)
    for key in [key for key in _functions if key[0] == path]:
        del _functions[key]


def current(path):
    """(text, version) of the file at `path` as the editor has it: an open `File`'s text, which
    is written behind, else the disk's. `version` changes when either does; (None, None) when the
    file cannot be read."""
    real = os.path.realpath(path)
    try:
        mtime = os.stat(real).st_mtime
    except OSError:
        mtime = None
    from meltygui.model.source_file_model import FILES
    held = FILES.get(real)
    if held is not None:
        return held.text, (mtime, held.head)
    try:
        with open(real, encoding='utf-8') as file:
            return file.read(), (mtime, None)
    except (OSError, UnicodeDecodeError):
        return None, (None, None)
