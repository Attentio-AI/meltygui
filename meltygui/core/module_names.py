"""Translate identifiers in older saved sessions to the canonical package."""
import json
import pickle
from pathlib import Path

_MODULES = json.loads(Path(__file__).with_name('module_map.json').read_text())


def canonical_name(name):
    parts = name.split('.')
    for boundary in range(len(parts), 0, -1):
        prefix = '.'.join(parts[:boundary])
        if prefix in _MODULES:
            return '.'.join([_MODULES[prefix], *parts[boundary:]])
    return name


def register_names(names):
    """Let application packages migrate their own persisted identifiers."""
    _MODULES.update(names)


class SavedUnpickler(pickle.Unpickler):
    """Apply saved class renames to plain @save pickles without session placeholders."""

    def find_class(self, module, name):
        target = _MODULES.get(f'{module}.{name}')
        if target is not None:
            module, name = target.rsplit('.', 1)
        return super().find_class(module, name)
