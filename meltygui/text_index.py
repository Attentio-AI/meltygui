"""The text files of a project, as the roster and the import graph walk them.

Levers: `_TEXT_EXTS` for what counts as a text file, `_SKIP_DIRS` for the
folders never descended into (folders starting with '.' are skipped too).
"""
import os

_TEXT_EXTS = {
    ".py", ".pyi", ".md", ".txt", ".rst", ".ini", ".cfg", ".toml", ".json",
    ".yaml", ".yml", ".sh", ".glsl", ".frag", ".vert", ".comp", ".c", ".h",
    ".cpp", ".hpp", ".cu", ".cuh", ".js", ".ts", ".css", ".html", ".xml",
}
# Build trees can contain whole dependency copies (e.g. an iOS Python bundle).
# Do not discover them as project source; explicit file/import lookups still work.
_SKIP_DIRS = {"__pycache__", ".git", ".hg", ".idea", ".vscode", "node_modules",
              ".venv", "venv", ".mypy_cache", ".pytest_cache", "build", "dist"}


def _walk_rel_files(root: str) -> list:
    """The text files under `root`, as sorted paths relative to it."""
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames
                       if d not in _SKIP_DIRS and not d.startswith(".")]
        for fn in filenames:
            if os.path.splitext(fn)[1].lower() in _TEXT_EXTS:
                out.append(os.path.relpath(os.path.join(dirpath, fn), root))
    out.sort()
    return out
