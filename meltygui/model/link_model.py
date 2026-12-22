"""Relations between parts of values, as plain data. Experimental.

    Place(root, path, span)     a part of a value: the value itself, the item under the keys `path`,
                                or items / characters `span` = (low, high) of that item
    Link(a, b, kind, parts)     two places and what relates them: 'same', 'change', 'insert', 'delete'
    Diff(a, b)                  two texts or two collections compared: the links between them, in order
    related(place)              the links that touch a place

A link holds no view, pixel or widget. A place names a part the way Python does: `root[key][key]`
is a path, `text[low:high]` a span. Whoever shows the root can be asked where the part is
(core/rendering/gui_links.py), so one value can relate things in views that know nothing of each
other.

What the structure keeps:

- An edit is a pair of ranges. Both wide: a change. One empty (`low == high`): an insertion
  point, the place on that side where the other side's range would stand.
- The 'same' links tile what did not change, so every position on one side has one on the other
  (`Diff.across`): through a 'same' run it is the same offset, through an edit it is proportional.
- `parts` are finer links inside a link: the words that differ inside changed lines.

A relation needs no edit. `related` asks the value itself (`RELATED`, by type): a `Source` answers
that the item under a key path *is* characters low..high of its text, and that a function *is* its
`def` in the file. Those are 'same' links between two addresses of one thing.

Levers: `RELATED` (what a type relates its parts to), `SHOWN` (the comparisons drawn while both
sides are on screen), `Diff.shown`, `WORDS` (lines up to which a changed run is compared by word).
Not here: moves (a block cut and pasted is a delete and an insert), three sides.
"""
import os
import weakref
from collections import namedtuple
from types import FunctionType

from meltygui.core.rendering.keyed import keyed

WORDS = 40                 # a changed run of up to this many lines has its lines compared by word (`parts`)
RELATED = {}               # type or type name -> related(place): the links the value itself knows of
SHOWN = weakref.WeakSet()  # the Diffs whose edits are drawn while both sides are on screen
SCALARS = (str, int, float, bool, type(None))


class Place:
    """A part of `root`: the item under `path` (keys from the root; () is the root itself), and of
    that item the items or characters `span` = (low, high) when given. `low == high` is the gap
    before item `low`: an insertion point. Two places are equal when they name the same part of
    the same object."""
    __slots__ = ('root', 'path', 'span')

    def __init__(self, root, path=(), span=None):
        self.root, self.path, self.span = root, tuple(path), None if span is None else (span[0], span[1])

    def __eq__(self, other):
        return (other.__class__ is Place and other.root is self.root and other.path == self.path
                and other.span == self.span)

    def __hash__(self):
        return hash((id(self.root), self.span))

    def __repr__(self):
        name = getattr(self.root, '__name__', None) or type(self.root).__name__
        keys = ''.join(f'[{key!r}]' for key in self.path)
        return f'<{name}{keys}{"" if self.span is None else f"[{self.span[0]}:{self.span[1]}]"}>'

    def item(self):
        """The object the path leads to, or None where the root has it no longer."""
        found = self.root
        for key in self.path:
            how = keyed(found.__class__)
            try:
                found = how.get(found, key) if how is not None else found[key]
            except (LookupError, AttributeError, TypeError):
                return None
        return found


class Link(namedtuple('Link', 'a b kind parts', defaults=((),))):
    """`a` and `b` are places; `kind` says what relates them; `parts` are finer links inside."""
    __slots__ = ()

    def of(self, root):
        """(the place in `root`, the place across from it), or None when the link is not about `root`."""
        if self.a.root is root:
            return self.a, self.b
        if self.b.root is root:
            return self.b, self.a
        return None


def version(value):
    """What tells one text of a `Source` (or a scope of one, or a str) from its next: read without the text."""
    if isinstance(value, str):
        return value
    file = getattr(value, 'file', value)
    ready = getattr(file, 'ready', None)
    if ready is not None:
        ready()
    return file.head


def text_of(value):
    return value if isinstance(value, str) else getattr(value, 'file', value).text


def textual(value):
    return isinstance(value, str) or hasattr(getattr(value, 'file', value), 'splice')


def starts(lines):
    found, at = [0], 0
    for line in lines:
        at += len(line)
        found.append(at)
    return found


def words(text):
    """The text cut where a word ends: what changed lines are compared by."""
    found, low, kind = [], 0, None
    for at, letter in enumerate(text):
        now = 0 if letter.isalnum() or letter == '_' else 1 if letter.isspace() else 2
        if at and (now != kind or now == 2):
            found.append(text[low:at])
            low = at
        kind = now
    if text:
        found.append(text[low:])
    return found


class Diff:
    """What differs between `a` and `b`, as links between their parts.

        diff = Diff(left, right)        # two Sources (or strs): by line. Two dicts, lists, dataclasses: by key
        diff.links                      # every link, in order: 'same' runs, and the edits between them
        diff.edits                      # the links that are no 'same'
        diff.at(place)                  # the links that touch a place
        diff.across(place)              # the same position on the other side

    It follows its sides: asked again after a side changed, it answers for the sides as they are
    (a Source by its version, a collection once `touch()` was called or a frame ran a view).
    While it lives and `shown` is true, the views that show both sides have its edits drawn
    between them (core/rendering/gui_links.py): nobody is told about the diff but the diff."""

    def __init__(self, a, b, shown=True):
        self.a, self.b, self.shown = a, b, shown
        self.text = textual(a) and textual(b)
        self.stamp = None
        self.stale = True
        self.found = []
        SHOWN.add(self)

    def touch(self):
        """A side that has no version of its own (a dict) may have changed: compare again when asked."""
        self.stale = True

    @property
    def links(self):
        if self.text:
            stamp = version(self.a), version(self.b)
            if self.stamp is None or self.stamp != stamp:
                # (The whole of both texts, once per edit: a long file wants this on a thread.)
                self.stamp, self.found = stamp, self.lines(text_of(self.a), text_of(self.b))
        elif self.stale:
            self.stale, self.found = False, []
            self.items(self.a, self.b, (), (), self.found)
        return self.found

    @property
    def edits(self):
        return [link for link in self.links if link.kind != 'same']

    def __iter__(self):
        return iter(self.links)

    def __len__(self):
        return len(self.links)

    def __repr__(self):
        count = {}
        for link in self.links:
            count[link.kind] = count.get(link.kind, 0) + 1
        return f'<Diff {", ".join(f"{found} {kind}" for kind, found in count.items()) or "empty"}>'

    # --- texts: by line, the changed lines by word --------------------------
    def lines(self, a, b):
        from difflib import SequenceMatcher
        first, second = a.splitlines(True), b.splitlines(True)
        at, to = starts(first), starts(second)
        found = []
        for tag, i, j, k, m in SequenceMatcher(None, first, second, autojunk=False).get_opcodes():
            kind = {'equal': 'same', 'replace': 'change'}.get(tag, tag)
            parts = ()
            if tag == 'replace' and max(j - i, m - k) <= WORDS:
                parts = self.inside(''.join(first[i:j]), ''.join(second[k:m]), at[i], to[k])
            found.append(Link(Place(self.a, (), (at[i], at[j])), Place(self.b, (), (to[k], to[m])), kind, parts))
        return found

    def inside(self, a, b, low, high):
        from difflib import SequenceMatcher
        first, second = words(a), words(b)
        at, to = starts(first), starts(second)
        return tuple(Link(Place(self.a, (), (low + at[i], low + at[j])), Place(self.b, (), (high + to[k], high + to[m])),
                          {'replace': 'change'}.get(tag, tag))
                     for tag, i, j, k, m in SequenceMatcher(None, first, second, autojunk=False).get_opcodes()
                     if tag != 'equal')

    # --- collections: by key, a collection under the same key on both sides is looked into -----
    def items(self, a, b, path, other, found):
        from difflib import SequenceMatcher
        how, too = keyed(a.__class__), keyed(b.__class__)
        first, second = list(how.keys(a)), list(too.keys(b))
        if all(key.__class__ is int for key in first + second):
            # A sequence: its items are what is aligned, their positions are the keys.
            def told(value):
                try:
                    hash(value)
                    return value
                except TypeError:
                    return repr(value)
            codes = SequenceMatcher(None, [told(how.get(a, key)) for key in first],
                                    [told(too.get(b, key)) for key in second], autojunk=False).get_opcodes()
        else:
            codes = SequenceMatcher(None, first, second, autojunk=False).get_opcodes()
        for tag, i, j, k, m in codes:
            if tag == 'equal':
                for key, twin in zip(first[i:j], second[k:m]):
                    left, right = how.get(a, key), too.get(b, twin)
                    here, there = path + (key,), other + (twin,)
                    if keyed(left.__class__) is not None and keyed(right.__class__) is not None:
                        self.items(left, right, here, there, found)
                    else:
                        same = left is right or (type(left) is type(right) and left == right)
                        found.append(Link(Place(self.a, here), Place(self.b, there), 'same' if same else 'change'))
            elif tag == 'replace' and j - i == m - k:
                # Other keys or items in the same positions: each is a change of its own.
                for key, twin in zip(first[i:j], second[k:m]):
                    found.append(Link(Place(self.a, path + (key,)), Place(self.b, other + (twin,)), 'change'))
            else:
                if j > i:
                    for key in first[i:j]:
                        found.append(Link(Place(self.a, path + (key,)), Place(self.b, other, (k, k)), 'delete'))
                if m > k:
                    for twin in second[k:m]:
                        found.append(Link(Place(self.a, path, (j, j)), Place(self.b, other + (twin,)), 'insert'))

    # --- asking ------------------------------------------------------------
    def at(self, place):
        """The links that touch `place`: a position of a text is in one, an item is named by its own
        and by those of the items under it."""
        found = []
        for link in self.links:
            sides = link.of(place.root)
            if sides is None:
                continue
            here = sides[0]
            if self.text:
                if place.span is None:
                    continue
                low, high = here.span
                if low <= place.span[0] < high or (low == high == place.span[0]) or (
                        place.span[0] == low and link is self.found[-1]):
                    found.append(link)
            elif here.path[:len(place.path)] == place.path and (here.span is None or len(here.path) >= len(place.path)):
                # (An insertion point is named by the collection it is in: a branch has those inside it too.)
                if here.span is None or place.span is None:
                    found.append(link)
        return found

    def across(self, place):
        """The place on the other side that stands where `place` does: the same offset through a
        'same' run, the same share of the way through an edit. None when `place` is in neither side."""
        for link in self.at(place):
            here, there = link.of(place.root)
            if here.span is None:
                return there
            low, high = here.span
            start, end = there.span
            if link.kind == 'same' or high == low:
                offset = min(place.span[0] - low, end - start)
            else:
                offset = (place.span[0] - low) * (end - start) // (high - low)
            return Place(there.root, there.path, (start + offset, start + offset))
        return None


def relates(*kinds):
    """Register the decorated `related(place)` for values of `kinds` (types, or type names this
    module should not import): the links such a value itself knows of."""
    def register(function):
        for kind in kinds:
            RELATED[kind] = function
        return function
    return register


def related(place):
    """The links that touch `place`: what its root says of itself (`RELATED`), what the live
    comparisons say (`SHOWN`), and the link itself where the part is one."""
    found = []
    root = place.root
    for kind in root.__class__.__mro__:
        answer = RELATED.get(kind) or RELATED.get(kind.__name__)
        if answer is not None:
            found.extend(answer(place))
            break
    for diff in list(SHOWN):
        if diff.shown and (root is diff.a or root is diff.b):
            found.extend(link for link in diff.at(place) if link.kind != 'same')
    item = place.item() if place.span is None else None
    if item.__class__ is Link:
        found.append(item)
    return found


# --- what a Source says of itself: an item of its tree is characters of its text -----------------
def spanned(native, entry):
    return native.tree_span(entry)


def held(native, node, offset, line, path, leaf):
    """(path, low, high) of the narrowest entry under `node` whose text holds `offset`; an entry
    whose value starts later on the offset's line when none does (the name of an assignment)."""
    count = native.tree_count(node)
    if not count:
        return None
    keys = native.tree_keys(node, 0, count)
    low, high = 0, count
    while low < high:
        middle = (low + high) // 2
        if spanned(native, native.tree_find(node, keys[middle])[0])[4] <= offset:
            low = middle + 1
        else:
            high = middle
    best, at, first = None, low - 1, True
    while at >= 0:
        entry = native.tree_find(node, keys[at])[0]
        span = spanned(native, entry)
        inside = span[4] <= offset <= span[5]
        if not inside and not first:
            break
        if native.tree_text(entry)[0] < leaf:
            # A branch: its body may hold the offset where its header does not.
            deeper = held(native, entry, offset, line, path + (keys[at],), leaf)
            if deeper is not None and (best is None or deeper[2] - deeper[1] < best[2] - best[1]):
                best = deeper
        if inside and (best is None or span[5] - span[4] <= best[2] - best[1]):
            best = (path + (keys[at],), span[4], span[5])
        first = False
        at -= 1
    if best is None and low < count:
        span = spanned(native, native.tree_find(node, keys[low])[0])
        # (`name = value`, `key: value`, `name=default`: nothing but the name stands between. Not `f(a`: that is `f`.)
        if span[0] == line and not set(native.slice(offset, span[4])) & SEPARATE:
            best = (path + (keys[low],), span[4], span[5])
    return best


SEPARATE = set('(),[]{}\n')      # what ends the name a value belongs to
FOUND = {}       # (id of the File, its tree's stamp, offset) -> what `held` found: one entry, for a pointer that rests


def code(root):
    """(file, tree, the branch `root` is, its tree) of a Source or a scope of one; None while it loads."""
    file = getattr(root, 'file', root)
    if getattr(file, 'loaded', True) is False:
        return None
    top = root.tree
    return file, file.grown, top


@relates('_SourceMapping')
def source_related(place):
    """A Source's own links. A position of its text: the item of its tree written there, and the
    running views whose `def` it is. An item of its tree: the characters that spell it."""
    root = place.root
    found = code(root)
    if found is None:
        return ()
    file, tree, top = found
    native = file.native
    if place.span is not None and not place.path:
        from meltygui.model.tree_model import LEAF
        offset = place.span[0]
        key = (id(file), tree.stamp, id(top), offset)
        if FOUND.get('key') != key:
            node = top.entry()
            line = native.place(min(offset, native.size))[0]
            FOUND['key'], FOUND['held'] = key, held(native, node, offset, line, (), LEAF) if node >= 0 else None
        entry = FOUND['held']
        if entry is None:
            return ()
        path, low, high = entry
        where = Place(root, (), (low, high))
        links = [Link(where, Place(root, path), 'same')]
        view = defined(file, getattr(root, 'key_path', ()) + path)
        if view is not None:
            links.append(Link(where, Place(view), 'same'))
        return links
    if place.path and place.span is None:
        branch = top.down(place.path[:-1])
        if branch is None:
            return ()
        try:
            _, low, high = tree.spot(branch, place.path[-1])
        except KeyError:
            return ()
        return [Link(Place(root, place.path), Place(root, (), (low, high)), 'same')]
    return ()


# --- what a function says of itself: it is its `def` in the file -----------------------------------
DEFINED = {'count': -1, 'views': {}}      # (real path, qualified name) -> the function, of every view made


def defined(file, path):
    """The `@gui` view function whose `def` is the tree entry at `path` of `file`, or None."""
    host = __import__('sys').modules.get('meltygui.core.rendering.gui_prototype')
    if host is None or not path:
        return None
    views = host.VIEWS
    if len(views) != DEFINED['count']:
        table = {}
        for view in list(views):
            function = getattr(view, '__gui_definition__', (getattr(view, '__wrapped__', None),))[0]
            if isinstance(function, FunctionType):
                table[(os.path.realpath(function.__code__.co_filename), function.__qualname__)] = function
        DEFINED['count'], DEFINED['views'] = len(views), table
    name = '.'.join('<locals>' if key == 'locals' else str(key) for key in path)
    return DEFINED['views'].get((file.path, name))


@relates(FunctionType)
def function_related(place):
    """A function is its `def`: a link to the header's characters in the file, when that file is open
    (model/source_file_model.py: `FILES`). Nothing is opened or read for it."""
    function = place.root
    if place.path or place.span is not None:
        return ()
    files = __import__('sys').modules.get('meltygui.model.source_file_model')
    if files is None:
        return ()
    file = files.FILES.get(os.path.realpath(function.__code__.co_filename))
    if file is None or not file.loaded:
        return ()
    from meltygui.model.tree_model import keys_of
    file.tree                  # (grown on first asking, then with every reading of the text)
    branch = file.grown.under(keys_of(function.__qualname__))
    node = branch.entry()
    if node < 0:
        return ()
    span = file.native.tree_span(node)
    return [Link(Place(function), Place(file, (), (span[4], span[5])), 'same')]
