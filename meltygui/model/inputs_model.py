"""`Inputs`: the arguments of a call as a dict that is read and written like one.

    inputs = of(calls)                  # {parameter: value} of the innermost call an app wrote
    inputs['level']                     # 58.0: what the view was called with
    inputs['level'] = 61.0              # written into the code that determines it (core/styling/input_trace.py)
    inputs['boost(Mix.gain)']           # of a computed argument: an Inputs of what it is computed from
    inputs['channels()']                # the call around it: an Inputs of its own, read when it is opened
    inputs['input_value']['gain']       # an argument that is a dict or a list an object holds: an Inputs of its items
    draw_any(inputs)                    # rows of keys and values, edited in place

It is a dict (`draw_collection` reads it at C speed) that fills itself when it is first looked at:
until then `len` answers the number of arguments written, which costs nothing, so a branch nobody
opens is never traced. `origins[key]` is where each value comes from (`Origin`: `label`, `site()`).
A value that cannot be written (its source was not found) ignores a write.

`renew` shows another reading of the same call in the same object, so the view that draws it keeps
its rows, its open branches and a drag in progress.
"""
from functools import partial

from meltygui.core.styling.input_trace import MISSING, Derived, Field, aside, journal


class Inputs(dict):
    __slots__ = ('fill', 'guess', 'origins', 'after', 'notes', 'ready')

    def __init__(self, fill, guess=0, after=None, notes=None):
        dict.__init__(self)
        self.fill = fill            # () -> {key: Origin or Inputs}: called when the dict is first looked at
        self.guess = guess          # how many keys it has, before that
        self.after = after          # (origin) called after a write
        self.notes = notes          # a list that takes (origin, the value it had) of each place written, or None
        self.origins = {}
        self.ready = False

    def read(self):
        if self.ready:
            return
        self.ready = True
        kept = dict(dict.items(self))
        dict.clear(self)
        self.origins = {}
        with aside():
            found = self.fill()
        for key, item in found.items():
            if isinstance(item, Inputs):
                old = kept.get(key)
                if isinstance(old, Inputs):
                    item = old.renew(item.fill, item.guess)
                item.after, item.notes = self.after, self.notes
            else:
                origin = self.origins[key] = item
                with aside():
                    item = origin.read()
                if item is MISSING:
                    item = None
                elif item and type(item) in (dict, list) and isinstance(origin, Field):
                    # Its items are written where the code spells them, not only into the live object.
                    old = kept.get(key)
                    fill = partial(items, origin, item)
                    item = old.renew(fill, len(item)) if isinstance(old, Inputs) else Inputs(fill, len(item))
                    item.after, item.notes = self.after, self.notes
            dict.__setitem__(self, key, item)

    def renew(self, fill, guess=0):
        """Read again, from `fill`: the same object with the values as they are now."""
        self.fill, self.guess = fill, guess
        if self.ready:
            self.ready = False
            self.read()
        return self

    def where(self, key):
        """(path, line) of the code a write to `key` changes; None when it changes none."""
        self.read()
        origin = self.origins.get(key)
        with aside():
            return origin.site() if origin is not None else None

    def __len__(self):
        return dict.__len__(self) if self.ready else self.guess

    def __iter__(self):
        self.read()
        return dict.__iter__(self)

    def __contains__(self, key):
        self.read()
        return dict.__contains__(self, key)

    def __getitem__(self, key):
        self.read()
        return dict.__getitem__(self, key)

    def get(self, key, default=None):
        self.read()
        return dict.get(self, key, default)

    def keys(self):
        self.read()
        return dict.keys(self)

    def values(self):
        self.read()
        return dict.values(self)

    def items(self):
        self.read()
        return dict.items(self)

    def __setitem__(self, key, value):
        self.read()
        origin = self.origins.get(key)
        with aside(), journal(self.notes):
            if origin is None or not origin.write(value):
                return
        dict.__setitem__(self, key, value)
        if self.after is not None:
            self.after(origin)

    def __repr__(self):
        return f'Inputs({dict.__repr__(self) if self.ready else f"{self.guess} unread"})'


def items(origin, held):
    """{key: Field} of the items of `held`, the dict or list that `origin` holds."""
    return {key: Field(held, key, True, origin) for key in (held if type(held) is dict else range(len(held)))}


def arguments(call):
    """{key: Origin or Inputs} of one call: each argument, and after a computed one what it is computed from."""
    found = {}
    for parameter, origin in call.origins.items():
        found[parameter] = origin
        if isinstance(origin, Derived):
            sources = origin.inputs()
            if sources:
                found[origin.label] = Inputs(origin.inputs, len(sources))
    return found


def of(calls):
    """The Inputs of `calls` (innermost first, input_trace.calls): the arguments of the first call
    an app wrote, then each call around it under its name, `channels()`. None when there is no call."""
    shown = next((at for at, call in enumerate(calls) if not call.library), 0)
    calls = [call for at, call in enumerate(calls[shown:]) if not at or call.names]     # (a call that passes nothing is no branch)
    if not calls:
        return None

    def count(at):
        return len(calls[at].names) + (at + 1 < len(calls))

    def fill(at=0):
        found = arguments(calls[at])
        if at + 1 < len(calls):
            outer = calls[at + 1]
            label, twin = f'{outer.title}()', 2
            while label in found:
                label, twin = f'{outer.title}()#{twin}', twin + 1
            found[label] = Inputs(lambda: fill(at + 1), count(at + 1))
        return found

    return Inputs(fill, count(0))
