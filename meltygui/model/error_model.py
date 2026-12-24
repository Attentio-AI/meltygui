"""An exception's locations and small values, detached from the execution that raised it."""
import sys
import traceback
from dataclasses import dataclass, field
from itertools import islice
from types import CodeType


def _snapshot(value, budget, depth=0):
    """Read only built-in storage. No object repr, properties, device reads or retained frame references."""
    kind = type(value)
    if kind is str:
        return value if len(value) <= 512 else value[:512] + '…'
    if kind is int and value.bit_length() > 1024:
        return f'<int, {value.bit_length()} bits>'
    if value is None or kind is bool or kind is int or kind is float:
        return value
    if kind is not dict and kind is not tuple and kind is not list:
        torch = sys.modules.get('torch')
        if torch and kind is vars(torch).get('Tensor'):
            return {'shape': list(value.shape), 'dtype': str(value.dtype), 'device': str(value.device)}
        return f'<{type.__getattribute__(kind, "__name__")}>'
    if depth == 3 or budget[0] <= 0:
        return f'<{kind.__name__}, {len(value)} items>'
    count = min(len(value), 32, budget[0])
    budget[0] -= count
    if kind is dict:
        result = {}
        for i, (key, item) in enumerate(islice(value.items(), count)):
            if type(key) is not str and type(key) is not int:
                key = f'<key {i}>'
            result[_snapshot(key, budget)] = _snapshot(item, budget, depth + 1)
        if count < len(value):
            result['…'] = f'{len(value) - count} more'
        return result
    result = [_snapshot(item, budget, depth + 1) for item in value[:count]]
    if count < len(value):
        result.append(f'… {len(value) - count} more')
    return kind(result)


def snapshot(items):
    """One budget per call. A value changing during capture must not hide the original error."""
    values = {}
    budget = [128]
    for key, value in islice(items, 64):
        if type(key) is str and not key.startswith('__'):
            try:
                values[key] = _snapshot(value, budget)
            except Exception:  # noqa: BLE001 - diagnostics cannot replace the error being reported.
                values[key] = '<unavailable>'
    return values


@dataclass
class Frame:
    """A Python call at failure. Line numbers start at one, columns are UTF-8 byte offsets."""
    name: str
    path: str
    line: int
    locals: dict
    column: int = 0
    end_column: int | None = None
    _code: CodeType | None = field(default=None, repr=False)


class Failure:
    """Capture a caught exception for draw_error. Frames run from caller to failing call."""

    def __init__(self, error: BaseException, name: str = ''):
        self.name = name
        self._trace = traceback.TracebackException.from_exception(error, limit=-32, lookup_lines=False)
        self.message = ''.join(self._trace.format_exception_only()).strip()
        self.summary = f'{name}  {self.message}' if name else self.message
        frames = []
        tb = error.__traceback__
        while tb:
            frames.append(tb.tb_frame)
            tb = tb.tb_next
        calls = []
        for frame, site in zip(frames[-32:], self._trace.stack):
            values = snapshot(frame.f_locals.items())
            calls.append(Frame(site.name, site.filename, site.lineno, values, site.colno or 0,
                               site.end_colno if site.end_lineno == site.lineno else None, frame.f_code))

        self.frames = tuple(calls)
        self.tabs = {}
        for i, call in enumerate(self.frames):
            label = call.name
            if label in self.tabs:
                label = f'{label} ({i + 1})'
            self.tabs[label] = i

    @property
    def traceback(self):
        """The printable traceback, including chained exceptions and no local values."""
        return ''.join(self._trace.format())
