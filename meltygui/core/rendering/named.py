"""How an item of a value is named, so that two views can be told to show the same thing.

    same_as(Branch, name=lambda branch, key: (branch.tree.source, Span(low, high)))

A view never names what it shows for another view. A collection knows a row as `(holder, key)`:
the container that holds the item and its key there. A text view knows a `Span` of its text. A
model that is both (a `Source`: code as keys and as text) says how one is the other, here, and
neither view hears of it. Two places with a name in common show the same thing (gui_render.py).

A name is `(object, part)`: the object by identity, the part by value. Parts are a key, a tuple
of keys, or a `Span`.

Levers: `same_as` for a model that has a second way to name its items.
"""
from collections import namedtuple


class Span(namedtuple('Span', 'low high')):
    """Items `low .. high` of an object that is read in order: the characters of a text. Empty
    (`low == high`) is a point between two items."""
    __slots__ = ()

    def holds(self, other):
        return self.low <= other.low and other.high <= self.high


SAME = {}        # type -> name(holder, key): the item under another name, or None
FOUND = {}       # type -> the registration of its nearest class (None: it has none)


def same_as(*kinds, name):
    """`name(holder, key)` gives the item under `key` of a `kinds` value its other name, as
    `(object, part)`, or None while it has none (a reading that has not landed)."""
    for kind in kinds:
        SAME[kind] = name
    FOUND.clear()
    return name


def names(holder, key):
    """Every name of the item under `key` of `holder`, its own first: [(object, part)]."""
    kind = holder.__class__
    try:
        other = FOUND[kind]
    except KeyError:
        other = FOUND[kind] = next((SAME[base] for base in kind.__mro__ if base in SAME), None)
    found = [(holder, key)]
    if other is not None:
        again = other(holder, key)
        if again is not None:
            found.append(again)
    return found
