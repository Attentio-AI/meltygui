"""Local styles (experiment R3): ordered layers folded into one rule, with nothing but what a draw reports.

    with style(radius=2):                                     # layer 1
        with style(radius=lambda parent, delta: parent + delta):  # layer 2 reads layer 1's results
            card()

The binding asks one rule per property for every fill, outline and margin it meets, with the
value of the thing it sits in as drawn (`parent`), its own written offset from that (`delta`),
how many such things enclose it (`depth`) and its written value. `fold` answers by walking the
layers outer first:

    number      value at entry + number            (0 is the identity)
    rule        rule(parent, delta)                parent: the enclosing thing's result in this layer,
                                                   delta: this value less that one's, both at entry
    None        answered by a rule: not in this layer
    [a, b, c]   a here, b one thing further in, the last one from there on

A margin reads as its share of the gap beside it: half the spacing to the neighbour (`share`).
The binding is given the change, and moves the cursor by it once.

Levers: MODE (the environment's MELTY_STYLE: `local`; `local-v1` for this resolver over the
binding as it was; `stock` for the resolver this replaces), `share` (what a side reads as),
MARGIN_KINDS (who takes a margin).
Left out on purpose: source analysis, an inverse solver, a second run of a body, grouping of fills.
"""
import os
import sys
import weakref

# `local`, `local-v1`: this file resolves nested scopes. `stock`: relative_style.py does, as before the
# experiment. The binding reads the same variable (relative_style.h: style_local).
MODE = os.environ.get('MELTY_STYLE', 'local')
LOCAL = MODE != 'stock'
# What takes a margin: a view or an ImGui item. A fill, a group of fills and a line take none here.
MARGIN_KINDS = ('view',)
# (name, layers) -> the one rule for them, so the same scopes give the same rule run after run.
FOLDS = weakref.WeakValueDictionary()
# How often a fold was asked, per property: the cost of a layer is this many Python calls.
ASKED = {}


class Stops(tuple):
    """The stops of a list, and the place they start at (`level`: a number, or a rule of the
    place around a thing that answers the place one thing further in)."""

    def __new__(cls, values, level=0.0):
        made = super().__new__(cls, values)
        made.level = level if callable(level) else float(level or 0.0)
        return made

    def __hash__(self):
        return hash((tuple(self), self.level))

    def __eq__(self, other):
        return other.__class__ is Stops and tuple.__eq__(self, other) and self.level == other.level


def layers(value):
    """The layers a row holds for one property: a fold's own, or the value as one layer."""
    return getattr(value, '_layers', None) or (value,)


def plain(value):
    """A layer that is a signed offset (a number, a tuple of them, the rule of one), or None."""
    if callable(value):
        return getattr(value, '_offset', None)
    return None if value.__class__ is Stops else value


def layer(name, outer, inner, kept):
    """The value of `name` for a scope inside another: both layers, outer first. Offsets next to
    each other are one offset, so a body of plain numbers costs what it did."""
    if outer is None or inner is None:
        return inner if outer is None else outer
    merged = []
    for entry in layers(outer) + layers(inner):
        a, b = plain(merged[-1]) if merged else None, plain(entry)
        if a is not None and b is not None:
            merged[-1] = tuple(x + y for x, y in zip(a, b)) if isinstance(a, tuple) else a + b
        else:
            merged.append(entry)
    return alone(name, merged[0], kept) if len(merged) == 1 else fold(name, tuple(merged), kept)


def alone(name, value, kept):
    """One layer as the binding takes it: an offset as before, a margin or a list through `fold`."""
    if name == 'margin' or value.__class__ is Stops:
        return fold(name, (value,), kept)
    return value if callable(value) or name == 'outline' else kept.shift(value)


def fold(name, entries, kept):
    key = (name, entries)
    try:
        made = FOLDS.get(key)
    except TypeError:
        key = made = None
    if made is None:
        made = (margins if name == 'margin' else shapes)(name, entries, kept)
        made._layers = entries
        if name == 'margin':
            made._margin_stops = True       # the binding counts the things that took one, for the lists
        if key is not None:
            FOLDS[key] = made
    return made


def _key(value):
    return round(value, 3) if isinstance(value, (int, float)) else tuple(round(c, 3) for c in value)


def _like(value, answer, colour):
    """A rule's answer as a value of the same kind: a number for every corner or for RGB over
    solid alpha, a tuple with None where a part stays, None for all of it."""
    if answer is None:
        return value
    if isinstance(value, (int, float)):
        return float(answer)
    if isinstance(answer, (int, float)):
        answer = (answer, answer, answer, 1.0) if colour else (answer,) * 4
    elif isinstance(answer, (tuple, list)):
        if colour and len(answer) == 3:
            answer = (*answer, 1.0)
        if None in answer:
            answer = tuple(old if new is None else new for old, new in zip(value, answer))
    else:
        return answer
    return value * 0 + answer


def _step(entry, parent, delta, value, depth, colour, given, kept):
    """One layer for one thing. (None, value): it is not in this layer."""
    if entry.__class__ is Stops:
        at = entry.level
        if callable(at):
            at, names = 0.0, kept.arguments(entry.level)
            for _ in range(int(depth)):
                at = entry.level(*[at if name == 'parent' else 0.0 for name in names])
        else:
            at += depth
        at = min(len(entry) - 1, max(0.0, at))
        low = _step(entry[int(at)], parent, delta, value, depth, colour, given, kept)
        if at == int(at) or low[0] is None:
            return low
        high = _step(entry[int(at) + 1], parent, delta, value, depth, colour, given, kept)
        return low if high[0] is None else (True, low[1] + (high[1] - low[1]) * (at - int(at)))
    if not callable(entry):
        return True, value + entry
    offset = getattr(entry, '_offset', None)
    if offset is not None:
        return True, value + offset
    names = kept.arguments(entry)
    given = dict(given, parent=parent, delta=delta, _written=value)
    answer = entry(*[given[name] for name in names])
    return (None, value) if answer is None else (True, _like(value, answer, colour))


def shapes(name, entries, kept):
    """The rule of a background, a radius or an outline under `entries`."""
    colour = name == 'background'
    seen = {}       # (depth, written, drawn) of a thing -> its (entry value, result) per layer, for what it encloses

    def rule(parent, delta, depth, _written):
        ASKED[name] = ASKED.get(name, 0) + 1
        above = seen.get((depth - 1, _key(_written - delta), _key(parent))) if depth else None
        value, walked = _written, []
        for at, entry in enumerate(entries):
            if above is not None:
                below, around = above[at]
            else:
                # The thing below is another view's, known only as written and as drawn: its
                # change is taken as the first layer's.
                below, around = (_written - delta if at == 0 else parent), parent
            result = _step(entry, around, value - below, value, depth, colour, {'depth': depth}, kept)[1]
            walked.append((value, result))
            value = result
        if len(seen) > 4096:
            seen.clear()
        seen[(depth, _key(_written), _key(value))] = walked
        return value

    return rule


def share():
    """What each side of a thing reads as before any layer: half the spacing to its neighbour.
    Lever: this is ImGui's item spacing as the rule is asked, the same for every thing."""
    binding = sys.modules.get('meltygui_imgui')
    try:
        x, y = binding.get_style().item_spacing
    except Exception:
        x = y = 0.0
    return (x / 2, y / 2, x / 2, y / 2)


def margins(name, entries, kept):
    """The rule of a margin under `entries`. It answers the change of each side, which the binding
    adds to the spacing where the thing is laid out: no side changed is no cursor moved."""
    seen = {}       # (depth, change) of a thing -> its (entry value, result) per layer

    def rule(parent, delta, depth, kind):
        ASKED[name] = ASKED.get(name, 0) + 1
        if kind not in MARGIN_KINDS:
            return None
        half = share()
        above = seen.get((depth - 1, _key(parent))) if depth else None
        value, walked, taken = parent * 0 + half, [], False
        start = value
        for at, entry in enumerate(entries):
            if above is not None:
                below, around = above[at]
            else:
                below, around = (start if at == 0 else parent + half), parent + half
            took, result = _step(entry, around, value - below, value, depth, False, {'depth': depth, 'kind': kind}, kept)
            taken = taken or took is not None
            walked.append((value, result))
            value = result
        if not taken:
            return None
        change = value - half
        if len(seen) > 4096:
            seen.clear()
        seen[(depth, _key(change))] = walked
        return change

    return rule
