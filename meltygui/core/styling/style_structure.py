"""`style(hide=..., branches=...)`: what a parent says of its own children. Trial F10, private.

    with style(hide=('Exposure',), branches={'Lens': ('Aperture', 'Focus')}):
        inspector(Shot.data)

Plain logic: no window, no view. A parent is whatever has children in an order: a value read by
keys (view/common/dict_view.py lays its rows out with `plan`) or a body that calls named views
(core/styling/style_calls.py asks `Structure.of` for each call).

- `hide` is the children that are not there: no label, no editor, no room, no hit.
- `branches` is `{label: children}`: those children are one branch under a header, which the user
  opens and closes. Nothing is copied and nothing moves: a child stays where its parent has it,
  under the identity it had, and the header stands before the first one that is there.
- A child is named by its key or its `name=` (anything that is no type), or by a type: every
  child whose value is one. So a row added later needs no new line when a type names it.
- The description is in force for every parent under the style, each for its own children, and
  a group never reaches across two parents. To hold one parent only, give it through a row:
  `style(inside={'Camera': style(branches=...)})`.
- Each of the two is found by itself, as the other properties are. A tuple or a dict replaces
  the one around it; a rule answers from it: `hide=lambda parent: parent + ('Scene',)`,
  `branches=lambda parent: {**parent, 'Lens': ('Aperture',)}`. `hide=()` shows all again.

What is drawn when the description does not fit (`plan`, each case with a note):
- hidden and in a branch: hidden. A branch whose children are all hidden or missing has no header.
- a child that is missing: the branch is the ones that are there, and it joins when it comes.
- a child two branches name: the first branch written keeps it.
- other rows between the children of a branch: they stay where they are, outside it, whether it
  is open or shut. The branch is then several runs, the header before the first (`Fold.split`).
- a child that is a branch already (a dict): it is in the branch with its own chevron and choice.

Levers: `Structure.of` is who is hidden and who is in which branch; `plan` is the rows.
"""
import weakref

HIDDEN = object()       # `Structure.of`: the child is not there
HEADER = -1             # the place of a slot that is a branch's header, not a child
STRUCTURES = weakref.WeakValueDictionary()      # (hide, branches) -> Structure: the same description is the same object


def rule(value):
    """Whether `value` is a rule of the description around it (a function), not a description."""
    return callable(value) and not isinstance(value, type)


def members(value, what):
    """Children as written: one, or several in their order. TypeError for what names none."""
    if value.__class__ is str or isinstance(value, type) or not hasattr(value, '__iter__'):
        value = (value,)
    found = tuple(value)
    for part in found:
        try:
            hash(part)
        except TypeError:
            raise TypeError(f'style({what}=...): {part!r} names no child: a child is a key, a name or a type') from None
    return found


def hidden(value):
    """`hide=` as a style keeps it: a rule, or the children in order."""
    return value if rule(value) else members(value, 'hide')


def branched(value):
    """`branches=` as a style keeps it: a rule, or ((label, children), ...) in order."""
    if rule(value):
        return value
    if not hasattr(value, 'items'):
        raise TypeError('style(branches=...) takes {label: children}, or a function of the branches around it (parent)')
    found = []
    for label, parts in value.items():
        if label.__class__ is not str:
            raise TypeError(f'style(branches=...): {label!r} is no label: the header of a branch is a text')
        found.append((label, members(parts, 'branches')))
    return tuple(found)


class Structure:
    """One description in force: `hide`, the children as written, and `branches`, ((label,
    children), ...). `names` is every child it names by key or name, `kinds` whether it names
    any by type: then a parent has to look at each value."""
    __slots__ = ('hide', 'branches', 'names', 'kinds', 'gone', 'gone_kinds', 'folds', 'fold_kinds', 'twice', '__weakref__')

    def __init__(self, hide, branches):
        self.hide, self.branches = hide, branches
        self.gone = frozenset(part for part in hide if not isinstance(part, type))
        self.gone_kinds = tuple(part for part in hide if isinstance(part, type))
        self.folds, self.fold_kinds, self.twice = {}, [], []
        for label, parts in branches:
            for part in parts:
                if isinstance(part, type):
                    self.fold_kinds.append((part, label))
                elif self.folds.setdefault(part, label) != label:
                    self.twice.append((part, self.folds[part], label))
        self.names = tuple(dict.fromkeys((*self.gone, *self.folds)))
        self.kinds = bool(self.gone_kinds or self.fold_kinds)

    def __repr__(self):
        return f'Structure(hide={self.hide!r}, branches={dict(self.branches)!r})'

    def of(self, name, value):
        """What the child `name` that holds `value` is: HIDDEN, the label of its branch, or None."""
        if name in self.gone or (self.gone_kinds and isinstance(value, self.gone_kinds)):
            return HIDDEN
        label = self.folds.get(name)
        if label is None:
            for kind, found in self.fold_kinds:
                if isinstance(value, kind):
                    return found
        return label


def structure(hide, branches):
    """The one Structure of this description, or None when it says nothing."""
    if not hide and not branches:
        return None
    found = STRUCTURES.get((hide, branches))
    if found is None:
        found = STRUCTURES[hide, branches] = Structure(hide, branches)
    return found


def resolve(around, hide, branches):
    """The description in force under a style that gives `hide` and `branches` (None: the one
    around it, `around`), each by itself. A rule is asked with what is around it."""
    if hide is None and branches is None:
        return around
    was_hide, was_branches = (around.hide, around.branches) if around is not None else ((), ())
    if hide is None:
        hide = was_hide
    elif rule(hide):
        hide = members(hide(was_hide), 'hide')
    if branches is None:
        branches = was_branches
    elif rule(branches):
        branches = branched(dict(branches(dict(was_branches))))
        if rule(branches):
            raise TypeError('a rule of style(branches=...) answers {label: children}')
    return structure(hide, branches)


class Fold:
    """One branch a parent makes of its children: `label`, whether it is `open`, how many
    children it `holds` (shown or not), and `split`: the first row that stands between two of
    them (None: they follow each other)."""
    __slots__ = ('label', 'open', 'holds', 'split', 'last')

    def __init__(self, label, open):
        self.label, self.open, self.holds, self.split, self.last = label, open, 0, None, None

    def __repr__(self):
        return f'Fold({self.label!r}, open={self.open}, holds={self.holds}, split={self.split!r})'


def plan(described, keys, item, shut=()):
    """The rows of one parent under `described`: (slots, ends, folds, notes).

    `keys` are its children in order, `item(key)` the value under one (asked only when a type
    names children) and `shut` the labels the user closed. A slot is `(place, fold, start)`:
    `place` the index of a child in `keys`, or HEADER for the header of `fold`; `fold` the branch
    the child is in (None: in none); `start` the slot its run begins at (the header for the
    first run). `ends[start]` is the last slot of that run. `folds` is {label: Fold} and `notes`
    says, a line each, what did not fit as written. Hidden children and the children of a shut
    branch have no slot. Cost: one pass over the keys."""
    slots, ends, folds, notes = [], {}, {}, []
    kinds, of = described.kinds, described.of
    shown, before = 0, None                 # visible children so far, and the key of the last one
    for index, key in enumerate(keys):
        verdict = of(key, item(key) if kinds else None)
        if verdict is HIDDEN:
            continue
        shown += 1
        if verdict is None:
            slots.append((index, None, len(slots)))
            before = key
            continue
        fold = folds.get(verdict)
        if fold is None:
            fold = folds[verdict] = Fold(verdict, verdict not in shut)
            slots.append((HEADER, fold, len(slots)))
        elif fold.last != shown - 1 and fold.split is None:
            fold.split = before
            notes.append(f'{verdict}: {before!r} stands between its rows and stays where it is')
        fold.holds, fold.last = fold.holds + 1, shown
        if fold.open:
            last = slots[-1]
            start = last[2] if last[1] is fold else len(slots)
            slots.append((index, fold, start))
            ends[start] = len(slots) - 1
        before = key
    for start, (place, fold, _) in enumerate(slots):
        if place == HEADER:
            ends.setdefault(start, start)
    for name, kept, refused in described.twice:
        if kept in folds:
            notes.append(f'{refused}: {name!r} is in {kept}, which was written first')
    for label, parts in described.branches:
        if label in folds:
            missing = [part for part in parts if not isinstance(part, type) and part not in keys
                       and part not in described.gone]
            if missing:
                notes.append(f'{label}: no {", ".join(map(repr, missing))} here')
    return slots, ends, folds, notes
