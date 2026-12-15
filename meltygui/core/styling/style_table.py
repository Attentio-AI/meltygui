"""The table of `style(inside={path: style})`: what a path names and which row wins.

Plain logic: no window, no view, nothing of how a call is seen or how a style is drawn. A caller
(core/styling/style_calls.py) tells it each thing that is drawn and is told the rows that end there
and the table in force inside it.

    table = write({(list, dict, Dog): BIG, 'age': SMALL}, check)
    rows = table.ending(function, kind, name, value)        # [(where it stands, row)], the weakest first
    inside = table.within(function, kind, name, value)      # the table in force inside that thing

- A path is read outermost first and its last entry is the thing styled. An entry is a function
  (a view, or any Python function), a type (`object` is anything), a name (a str) or a shape (an
  object with `matches(value, kind)`: core/rendering/shaped.py). Anything may lie between two
  entries, and each entry is another thing.
- A thing is `(function, kind, name, value)`: what draws it, the type of the value it draws, the
  name it is drawn under. `kind` None is a thing that draws no value (a plain function): only an
  entry that is that function names it.
- Nothing here knows where a thing is. A `Table` is rows with how many entries of each have been
  met (`met`), so the table inside a thing is this one with some rows one entry further
  (`Table.within`), and a view that runs alone, with none of its callers running, is where it was.
- A table is the same object when its rows are the same (`TABLES`), and a row when its path and its
  style are (`ROWS`; `check(style)` says what tells two styles apart). So "the same rows" is `is`,
  and a table can be a key.
- Which row wins, for each property by itself (`Table.ending` sorts them, weakest first): one that
  ends in a name over one that does not, then the longer path, then the nearer class over its
  base (a shape is nearer than any class, a function as near as the class itself), then the later
  row. To change the order, edit `rank`.

Cost: `ending` and `within` look at the rows that wait for the thing (`Table.waiting`: by function,
name and type, a dictionary each). Their answers depend only on `Table.told(function, kind, name,
value)`, which the caller keys its own memory by (`Table.steps`): a thing no row names costs that
lookup. A rule's answer costs a lookup for each row it hands on as it is (`merge`).
"""
import types
import weakref

FUNCTION, KIND, NAME, SHAPE = range(4)      # what an entry of a path is (and where its rows wait: `Table.waiting`)
ROWS = weakref.WeakValueDictionary()        # (path, what tells its style apart) -> Row
TABLES = weakref.WeakValueDictionary()      # (((row, met), ...), structure) -> Table


def entry(part, key):
    """What `part` of the path `key` is, or TypeError."""
    if part.__class__ is str and part:
        return NAME
    if isinstance(part, type):
        return KIND
    if isinstance(part, types.FunctionType):
        return FUNCTION
    if hasattr(part, 'matches') and hasattr(part, 'matches_type'):
        return SHAPE
    if callable(part):
        raise TypeError(f'style(inside=...): {key!r} names {part!r}, which is not written in Python and has no code '
                        'to swap: a path names views, Python functions, types, names and Shaped patterns')
    raise TypeError(f'style(inside=...): {key!r} is no path: a path is a view, a function, a type, a name, a Shaped '
                    'pattern, or a tuple of them, outermost first')


class Row:
    """One row of a table: `path`, its entries outermost first, with what each is (`kinds`); the
    `style` it gives; `key`, the path as it was written."""
    __slots__ = ('path', 'kinds', 'style', 'key', '__weakref__')

    def __init__(self, path, kinds, style, key):
        self.path, self.kinds, self.style, self.key = path, kinds, style, key

    def __repr__(self):
        return f'Row({self.key!r})'


def row(key, style, check):
    """The row `key: style`. TypeError for a key that is no path and, from `check`, for a row that is no style."""
    path = key if key.__class__ is tuple else (key,)
    if not path:
        raise TypeError(f'style(inside=...): {key!r} is no path: it names nothing')
    same = check(style, key)
    try:
        found = ROWS.get((path, same))
    except TypeError:               # an entry with no hash: `entry` says what a path is
        found = None
    if found is None:
        kinds = tuple(entry(part, key) for part in path)
        found = ROWS[path, same] = Row(path, kinds, style, key if len(path) > 1 else path[0])
    return found


def table_of(rows, structure=None):
    """The one Table of these rows: ((row, how many of its entries are met), ...) in their order,
    with the `structure` in force beside them (style_structure.py; None: none)."""
    found = TABLES.get((rows, structure))
    if found is None:
        found = TABLES[rows, structure] = Table(rows, structure)
    return found


def write(mapping, check):
    """A table as written: `{path: style}`, no entry of any row met."""
    return table_of(tuple((row(key, style, check), 0) for key, style in mapping.items()))


def merge(mapping, around, check):
    """The table a rule answered from the table `around`: a row that is in both has met what it
    met where it was written, a row that is new has met nothing."""
    held, met, rows = around.held, around.met, []
    for key, style in mapping.items():
        kept = held.get(key)
        if kept is not None and kept[0].style is style:
            rows.append(kept)               # handed on as it is: nothing to look up
        else:
            found = row(key, style, check)
            rows.append((found, met.get(found, 0)))
    return table_of(tuple(rows), around.structure)


def rank(found, position, thing):
    """Where a row that ends at a thing stands among the others that do: the larger wins."""
    last, part = found.kinds[-1], found.path[-1]
    if last == KIND:
        order = thing.__mro__
        near = -(order.index(part) if part in order else len(order) - 1)
    else:
        near = 1 if last == SHAPE else 0
    return last == NAME, len(found.path), near, position


class Table:
    """A table in force: `rows`, each with how many of its entries the things around have met.
    `shown` is what a rule is given as `parent`, `{path as written: style}`. `names`, `functions`
    and `shapes` are what its rows can tell things apart by, `general` whether a row names a thing
    by anything but its function: then every view call under the table has to be seen.
    `steps` is the caller's memory, keyed by `told`, `armed` its mark that it has seen the table,
    and `answers` what it keeps of the rules it asked with this table.
    `held` is the rows by their path as written. `waits` is the rows by the entry each waits for,
    made when a thing is first met: `waiting` then looks only at the rows a thing can be next for.
    `structure` is what a parent under the table does with its own children (style_structure.py):
    it is no row and names no path, it only travels with the table, to every body that runs under it."""
    __slots__ = ('rows', 'shown', 'met', 'held', 'names', 'functions', 'shapes', 'general', 'steps', 'armed', 'answers',
                 'waits', 'structure', '__weakref__')

    def __init__(self, rows, structure=None):
        self.rows, self.structure = rows, structure
        self.shown = types.MappingProxyType({found.key: found.style for found, _ in rows})
        self.met = dict(rows)
        self.held = {found.key: (found, met) for found, met in rows}
        parts = [(kind, part) for found, _ in rows for kind, part in zip(found.kinds, found.path)]
        self.names = frozenset(part for kind, part in parts if kind == NAME)
        self.functions = frozenset(part for kind, part in parts if kind == FUNCTION)
        self.shapes = tuple(dict.fromkeys(part for kind, part in parts if kind == SHAPE))
        # (A structure names children by name and type: every view call under it has to be seen.)
        self.general = structure is not None or any(kind != FUNCTION for kind, _ in parts)
        self.steps, self.armed, self.answers, self.waits = {}, False, None, None

    def __repr__(self):
        return f'Table({", ".join(f"{found.key!r}@{met}" for found, met in self.rows)}{"" if self.structure is None else f", {self.structure!r}"})'

    def having(self, structure):
        """This table's rows with another structure beside them: itself when it is the same one."""
        return self if structure is self.structure else table_of(self.rows, structure)

    def told(self, function, thing, name, value):
        """All of a thing that this table can tell: two things with the same answer meet the same rows."""
        function = function if function in self.functions else None
        if thing is None:
            return function
        name = name if name in self.names else None
        if self.shapes:
            return function, thing, name, tuple(shape.matches(value, thing) for shape in self.shapes)
        return function, thing, name

    def waiting(self, function, thing, name, value):
        """The rows whose next entry is this thing: [(place in the table, row, entries met)]."""
        waits = self.waits
        if waits is None:
            # entry -> the rows that wait for it, by what the entry is; and type of a value -> the rows of the types it is.
            waits = self.waits = {}, {}, {}, {}, {}
            for place, (found, met) in enumerate(self.rows):
                waits[found.kinds[met]].setdefault(found.path[met], []).append((place, found, met))
        functions, kinds, names, shapes, typed = waits
        found = functions.get(function, ())
        if thing is None:
            return found
        rows = typed.get(thing)
        if rows is None:
            rows = typed[thing] = [row for part, rows in kinds.items() if part is object or issubclass(thing, part)
                                   for row in rows]
        found = [*found, *rows, *names.get(name, ())]
        for part, rows in shapes.items():
            if part.matches(value, thing):
                found += rows
        return found

    def ending(self, function, thing, name, value):
        """The rows that end with this thing, each after where it stands (`rank`): the weakest first."""
        return sorted(((rank(found, place, thing), found) for place, found, met in self.waiting(function, thing, name, value)
                       if met == len(found.path) - 1), key=lambda ranked: ranked[0])

    def within(self, function, thing, name, value):
        """The table in force inside this thing: the rows whose next entry it is are one entry
        further (not the ones that end with it: each entry is another thing). This table itself
        when no row moves."""
        moved = {found for _, found, met in self.waiting(function, thing, name, value) if met < len(found.path) - 1}
        if not moved:
            return self
        return table_of(tuple((found, met + 1 if found in moved else met) for found, met in self.rows), self.structure)


EMPTY = table_of(())
