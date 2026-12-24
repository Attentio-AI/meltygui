"""Observe returns only for explicitly pinned code on this surface."""
import sys

from meltygui.core.rendering.gui_prototype import _window
from meltygui.model.error_model import snapshot

_monitor = getattr(sys, 'monitoring', None)
_tool = None
_counts = {}


def _returned(code, offset, result):
    window = _window.get()
    if window is None:
        return
    cache = window.cache
    owner = cache.current if cache.stack else 0
    for pin in cache.error_pins.values():
        if pin.owner == owner and pin.code is code:
            pin.update(sys._getframe(1).f_locals)


def _watch(code):
    global _tool
    if not _monitor or code is None:
        return False
    if _tool is None:
        # Leave debugger, coverage, profiler and optimizer IDs alone.
        for slot in (3, 4):
            try:
                _monitor.use_tool_id(slot, 'meltygui.error_pin')
            except ValueError:
                continue
            _tool = slot
            _monitor.register_callback(slot, _monitor.events.PY_RETURN, _returned)
            break
        else:
            return False
    if id(code) not in _counts:
        _monitor.set_local_events(_tool, code, _monitor.events.PY_RETURN)
    _counts[id(code)] = _counts.get(id(code), 0) + 1
    return True


class Pin:
    def __init__(self, frame, variable, owner):
        self.owner = owner
        self.before = {variable: frame.locals[variable]} if variable else frame.locals
        self.after = None
        self.code = frame._code if _watch(frame._code) else None
        self.label = f'{frame.name}  {variable or "All locals"}'

    def update(self, values):
        current = snapshot((k, values[k]) for k in self.before if k in values)
        if current != self.after:
            self.after = current

    def close(self):
        global _tool
        if self.code is None:
            return
        code, self.code = self.code, None
        _counts[id(code)] -= 1
        if not _counts[id(code)]:
            del _counts[id(code)]
            _monitor.set_local_events(_tool, code, 0)
        if not _counts:
            _monitor.register_callback(_tool, _monitor.events.PY_RETURN, None)
            _monitor.free_tool_id(_tool)
            _tool = None
