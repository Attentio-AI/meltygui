"""Calls under a table: the little between the three parts of `style(inside=...)`.

The dispatchers (core/runtime/dispatch.py) know functions and nothing of styles. The matcher
(style_table.py) knows tables and paths and nothing of how a call is seen. The style engine
(relative_style.py) knows rows and blocks. Here a call of a named function is asked of the
matcher, and

- the rows that end with a view are one row of its own (`row_of`; relative_style.py: `called`),
  handed to the engine for that one call (`Levels.calling`): no block is opened in the body that
  calls it, since nothing of that body is drawn inside.
- the rows that end with any other function are one `with style(...):` written around its call
  (`run`): what it draws is drawn in the body that calls it;
- a row's `view=` is the function run in place of the call (`drawer`);
- the table in force inside the thing is that row's table, so the views called there find it again
  when they run alone (relative_style.py: `Levels.table`).

What is where:
- `TABLE.get()` is the table in force where the code is running. `put` writes it; the engine does as a
  block opens and closes and as a view's run begins and ends, `Views.call` around a call.
- `VIEWS`, `IMMEDIATE` and `FUNCTIONS` are what the dispatchers ask: for a view of the graph (a
  thing with a value and a name), for a view that is none (`use_cache=False`: it draws in its
  caller's body, so it gets a block) and for any other function (a thing only for a row that names
  it). They read the calling context's table even though the dispatcher itself is shared.
- `arm` instruments the functions a table names. A table with a row by type, name or shape needs
  every view call seen: `watch` instruments every view made so far (gui_prototype.py: `VIEWS`) and
  the two functions that make them, for the ones made later (`Maker`). A view made with
  `RetainedGui.gui` is seen like a public one, unless it is the binding of a public one.
- `Step` is what a table does with one kind of thing, kept in `Table.steps`: a thing no row names
  costs a dictionary lookup (`PLAIN`).
- `led`: a view called with a `key` that carries its keys (core/rendering/keyed.py: `KeyPath`) was
  called by a collection for an item of its value. The values on the way to it are things it is
  in, though no view was called for them.

Why an unchanged call can stay unasked: the row of a call depends on the table where it is made and
on what is called. A body that runs under another table than last time, or opens a block with
another one, has every call told anew (relative_style.py: `begin_view`, `Levels.push`). A call for
an item of a collection depends on the values on the way too, so those are compared run to run
(`Capture.walked`). A shape can also change without a new value, so those calls use the same check.

Levers: what a thing's name is (`Views.call`: `name=`, else a `key` that is a str, else the last
of the keys a `KeyPath` carries when that is a str); which row gives a property (style_table.py: `rank`).
"""
import importlib
import inspect
import sys
import types
import weakref
from contextvars import ContextVar

from meltygui.core.rendering import gui_prototype
from meltygui.core.rendering.gui_prototype import _window
from meltygui.core.rendering.keyed import KeyPath, keyed
from meltygui.core.runtime import dispatch
from meltygui.core.styling import style_structure, style_table
from meltygui.core.styling.style_structure import HIDDEN
from meltygui.core.styling.style_table import EMPTY, Table

ABSENT = inspect.Parameter.empty        # what a view is called with when no value is passed (gui_prototype.py)
TABLE = ContextVar('style_table', default=EMPTY)
WATCHED = [False]                       # every view is instrumented (`watch`)
FIRST = weakref.WeakKeyDictionary()     # view -> the name of its first parameter, for a value passed by name
BODIES = weakref.WeakSet()              # the bodies of the public views: a surface's binding of one is not a view to see
BARE = []                               # the style of a block that only holds a table, made on first use
RELATIVE = None                         # relative_style.py, which gives itself as it loads (it imports this file)
MISSING = object()
# Structure for the calls of a body (style_structure.py). A view that lays its own children out
# (a collection: its rows) says so with `owns`, and the calls of its body are left as they are.
OWNERS = weakref.WeakSet()              # the bodies of those views
HEADER = 'meltygui.view.common.fold_view'   # the module of the header a folded group of calls gets: its `draw_fold`
FOLDING = [0]                           # a header is being called: it is no child of the parent it stands in
FOLDS = weakref.WeakKeyDictionary()     # surface -> {parent node: [what tells its run, {label: whether it is open}]}
NOTES = []                              # what did not fit as written, for the calls of bodies: the last few, newest last


class Step:
    """What a table does with one kind of thing: `block`, the style its rows give it (None:
    none), `table`, the table in force inside it, `view`, what is run in place of the call (None:
    the function called). `asks`: the style holds a rule for the table inside, asked at each call,
    so a block is written. `row` is the row of a view it names under no block, made on first use.
    A step is kept by the table it is of (`home`: `Table.steps`), and nothing it keeps holds that
    table back: where the table inside is `home` itself (no row moves) it is held weakly, and so
    is `row`, which holds the table inside (called to read it; the views that took the row keep
    it). A table held by its own memory would wait for the collector, with the styles of its
    rows and their rules."""
    __slots__ = ('block', 'inside', 'home', 'view', 'asks', 'row')

    def __init__(self, block, table, view, asks=False, home=None):
        self.block, self.view, self.asks, self.row = block, view, asks, None
        if table is not None and table is home:
            self.inside, self.home = None, weakref.ref(home)
        else:
            self.inside, self.home = table, None

    @property
    def table(self):
        home = self.home
        return self.inside if home is None else home()


PLAIN = Step(None, None, None)          # the step of a thing no row names: the call as it is


def put(table):
    """`table` is in force from here on. The dispatchers ask while one is."""
    TABLE.set(table)



def check(found, key):
    """What tells the style of a row apart (style_table.py: `row`): all it gives. TypeError for a row that is no style."""
    relative = RELATIVE
    if found.__class__ is not relative.style:
        raise TypeError(f'style(inside=...): the row of {key!r} is {found!r}, not a style')
    if found._source is not None:
        found = found._source.resolve()
    same = found.same
    if same is None:
        same = tuple(getattr(found, name) for name in relative.GIVEN + relative.STRUCTURE) + (found.view,)
        try:
            hash(same)
        except TypeError:
            same = id(found)            # (it holds a value with no hash: the style is itself)
        found.same = same
    return same


def structured(table, around, hide, branches):
    """`table` with the structure in force under a style that gives `hide` and `branches` where
    `around` is the one in force (style_structure.py: `resolve`): each None is the one around."""
    found = style_structure.resolve(around, hide, branches)
    if found is table.structure:
        return table
    return arm(table.having(found))


def owns(view):
    """`view` lays out its own children under a structure (it reads `inside_value` and
    style_structure.py: `plan`): the calls its body makes are its parts, not children to hide."""
    OWNERS.add(view.__gui_definition__[0])
    return view


def inside_value(table, value, key):
    """The table in force inside `value`, an item under `key` of a collection drawn under
    `table`: what `led` finds for the views called below it, for the view that draws the
    collection to lay that item's own children out with."""
    if table is EMPTY:
        return table
    thing, name = value.__class__, key if key.__class__ is str else None
    told = led, table.told(None, thing, name, value)
    step = table.steps.get(told)
    if step is None:
        step = table.steps[told] = make(table, None, thing, name, value, False)
    if step is PLAIN:
        return table
    inside = step.table
    if step.asks:
        # (As the block of that step would find it when it opens: `over` of relative_style.py.)
        inside = structured(answer(step.block.inside, inside), inside.structure, step.block.hide, step.block.branches)
    return inside


def written(mapping):
    """The table of `style(inside={...})`, as written."""
    if not hasattr(mapping, 'items'):
        raise TypeError('style(inside=...) takes a table, {path: style}, or a function of the table around it (parent)')
    return arm(style_table.write(mapping, check))


def answer(inside, around):
    """The table a style's `inside` puts in force where `around` is: itself when it was written as
    a table, else what its rule answers from the one around. A rule is asked whenever its block
    opens and once a frame after that (relative_style.py: `Levels.reask`), mostly for the rows it
    answered last: those are kept with the table it was asked with (`Table.answers`), and the same
    paths and styles are the same table with nothing looked up."""
    if inside.__class__ is Table:
        return inside
    shown = around.shown
    result = inside(shown)
    if result is shown:
        return around
    if not hasattr(result, 'items'):
        raise TypeError(f'a rule of style(inside=...) answers a table, {{path: style}}, not {result!r}')
    paths, styles = tuple(result), tuple(result.values())
    if any(type(item) is RELATIVE.style and item._source is not None for item in styles):
        cache = drawing()
        styles = tuple(RELATIVE.class_style.applied(item._source, cache) if type(item) is RELATIVE.style and item._source is not None else item
                       for item in styles)
        result = dict(zip(paths, styles))
    answers = around.answers
    try:
        last = answers.get(inside) if answers is not None else None
    except TypeError:               # (a rule that takes no weak reference is asked in full each time)
        return arm(style_table.merge(result, around, check))
    if last is not None and last[0] == paths and last[1] == styles:
        return around if last[2] is None else last[2]
    table = arm(style_table.merge(result, around, check))
    if answers is None:
        answers = around.answers = weakref.WeakKeyDictionary()
    try:
        answers[inside] = paths, styles, None if table is around else table     # (None: `around` itself, not held by its own memory)
    except TypeError:
        pass
    return table


def arm(table):
    """The functions `table` names are asked for from here on, and every view when a row names a
    thing by its type, name or shape."""
    if not table.armed:
        table.armed = True
        for function in table.functions:
            seen(function)
        for found, _ in table.rows:
            # A plain function a row swaps: its replacement binds the call as the caller wrote it.
            last = found.path[-1]
            if found.style.view is not None and found.kinds[-1] == style_table.FUNCTION and not last.__dict__.get('__gui__'):
                dispatch.instrument(last, FUNCTIONS, written=True)
        if table.general:
            watch()
    return table


def seen(function):
    """Instrument one function a table names, or one view there is: a public view (and its body is
    known for one, `BODIES`), a view a surface made that is no binding of a public one, or any
    other function."""
    marks = function.__dict__
    if not marks.get('__gui__'):
        return dispatch.instrument(function, FUNCTIONS)
    definition = marks.get('__gui_definition__')
    if definition is not None:
        BODIES.add(definition[0])
        return dispatch.instrument(function, VIEWS if definition[1].get('use_cache', True) else IMMEDIATE)
    if marks.get('__wrapped__') not in BODIES:
        return dispatch.instrument(function, VIEWS)


def watch():
    """Every view call is seen from here on: the views made so far are in `VIEWS` of
    gui_prototype.py, the public ones first (a surface's binding of one is left alone); the two
    functions that make views are instrumented for the ones made later (`Maker`)."""
    if WATCHED[0]:
        return
    WATCHED[0] = True
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    made = sorted(gui_prototype.VIEWS, key=lambda view: '__gui_definition__' not in view.__dict__)
    for view in made:
        seen(view)
    maker = Maker()
    dispatch.instrument(gui_prototype.gui, maker)
    dispatch.instrument(RetainedGui.gui, maker)


class Maker:
    """What the dispatchers of `gui` and `RetainedGui.gui` ask: each view is instrumented as it is made."""
    on = True

    def call(self, record, args, kwargs):
        made = record.original(*args, **kwargs)
        if isinstance(made, types.FunctionType) and made.__dict__.get('__gui__') and dispatch.recorded(made) is None:
            seen(made)
        return made


def make(table, function, thing, name, value, swaps=True):
    """The step of `table` for a thing. The rows that end with it give its style; one of them
    may give another function to draw it (`view`), and then the thing is that one: the rows that
    end with it join in, and it is the one whose entries are met inside."""
    relative = RELATIVE
    applied = {found: place for place, found in table.ending(function, thing, name, value)}     # row -> where it stands
    fresh, drawn = list(applied), function
    while swaps:
        view = next((found.style.view for found in reversed(fresh) if found.style.view is not None), None)
        if view is None or view is drawn:
            break
        drawn, fresh = view, []
        for place, found in table.ending(drawn, thing, name, value):
            if found not in applied:
                applied[found] = place
                fresh.append(found)
    block = relative.joined([found.style for found in sorted(applied, key=applied.get)])
    inside, asks = table.within(drawn, thing, name, value), False
    if block is not None and block.inside is not None:
        # A table as written is the table inside; a rule is asked with the one inside, as its block opens.
        asks = block.inside.__class__ is not Table
        inside = inside if asks else block.inside
    if block is not None and not asks:
        # What the thing says of its own children holds inside it; a table as written keeps the structure around.
        inside = structured(inside, table.structure, block.hide, block.branches)
    if block is None and inside is table and drawn is function:
        return PLAIN
    return Step(block, inside, None if drawn is function else drawn, asks, table)


def drawer(called, view):
    """(what runs `view` in place of a call of `called`, whether that is a view of the graph).
    One `@gui` view in place of another is bound under the identity of the one the code called,
    so the thing keeps its node and the state it holds across the swap and back
    (retained_gui_prototype.py: the wrapper rebinds an identity that another view drew). Anything
    else is called as it is, past its own dispatcher: its rows were found with the call."""
    theirs, ours = getattr(called, '__gui_definition__', None), getattr(view, '__gui_definition__', None)
    if theirs is not None and ours is not None:
        window = _window.get()
        bindings, cache = getattr(window, 'bindings', None), getattr(window, 'cache', None)
        if bindings is not None and hasattr(cache, 'gui') and theirs[1].get('use_cache', True) and ours[1].get('use_cache', True):
            bound = bindings.get((called, view))
            if bound is None:
                options = {name: option for name, option in ours[1].items() if name not in ('use_cache', 'live')}
                options['state_id'] = gui_prototype._renderer_name(theirs[0], theirs[1].get('state_id'))
                bound = bindings[called, view] = cache.gui(ours[0], **options)
            return bound, True
    record = dispatch.recorded(view) if isinstance(view, types.FunctionType) else None
    target = view if record is None else record.defaults(view)
    marks = getattr(view, '__dict__', {})
    return target, bool(marks.get('__gui__')) and (ours is None or ours[1].get('use_cache', True))


def drawing():
    """The surface that is drawing (a RetainedGui): the one of the window whose frame this is, or,
    for a surface with no window around it, the one whose view is running. None: none is."""
    cache = getattr(_window.get(), 'cache', None)
    if cache is None:
        levels = RELATIVE.running()
        cache = levels.owner if levels is not None else None
    return cache


def led(table, key, passed):
    """A view is called with a key that carries the keys `key` (a `KeyPath`'s parts): by a
    collection, for the item of its value that they lead to (view/common/dict_view.py keys its
    rows so, and knows nothing more). The values on the way are things the item is in, each under
    the key that led to it as its name (when that is a str):
    (the table in force after them, the steps of those that a row names).
    Keys that do not lead to the value passed are no such path, and nothing is changed."""
    cache = drawing()
    call = cache.invocations.get(cache.stack[-1]) if cache is not None and cache.stack else None
    if call is None or call[0] is ABSENT:
        return table, ()
    value, within = call[0], []
    try:
        for part in key:
            value = keyed(value.__class__).get(value, part)
            within.append((value, part))
    except (LookupError, AttributeError, TypeError):
        return table, ()
    if value is not passed:
        return table, ()
    steps = []
    for value, part in within[:-1]:
        thing, name = value.__class__, part if part.__class__ is str else None
        told = led, table.told(None, thing, name, value)
        step = table.steps.get(told)
        if step is None:
            step = table.steps[told] = make(table, None, thing, name, value, False)     # no call: nothing to swap
        if step is not PLAIN:
            steps.append(step)
            table = step.table
    return table, tuple(steps)


def run(cache, target, blocks, args, kwargs):
    """Call `target` under the blocks [(style, the table in force inside it)], outermost first:
    for a callee that draws in the body that calls it. `cache` is the surface of the window that
    is drawing (None: no window is)."""
    levels = cache.levels if cache is not None and cache.stack else None
    before = TABLE.get()
    opened = []
    try:
        for block, table in blocks:
            if block is None:
                if not BARE:
                    BARE.append(RELATIVE.style())
                block = BARE[0]
            put(table)
            block.open(levels)
            opened.append(block)
        return target(*args, **kwargs)
    finally:
        try:
            for block in reversed(opened):
                block.shut(levels, False)
        finally:
            put(before)


def row_of(start, below, steps, step):
    """The row of a view call (relative_style.py: `called`), or None when no row names it: what
    the steps of the values on the way and its own give it, over the row its call stands in
    (`below`: the block on top in the body that calls it, or None). Kept with that row, or, when
    there is none, with its step or the table the call was made under (`start`): weakly there,
    since the row holds the table inside the view (`Step`)."""
    if not steps and step is PLAIN:
        return None
    if below is None:
        if not steps:
            held = step.row
            row = None if held is None else held()
            if row is None:
                row = RELATIVE.called(None, step.block, step.table)
                step.row = weakref.ref(row)
            return row
        kept, key = start.steps, (row_of, steps, step)
        held = kept.get(key)
        row = None if held is None else held()
    else:
        kept = below.get('calls')
        if kept is None:
            kept = below['calls'] = {}
        key = (steps, step)
        below['owned'] = True           # (`Levels.push`: when this block is another one, its views are told anew)
        row = kept.get(key)
    if row is None:
        relative = RELATIVE
        blocks = [one.block for one in (*steps, step) if one.block is not None]
        row = relative.called(below, blocks[0] if len(blocks) == 1 else relative.joined(blocks) if blocks else None,
                              step.table if step is not PLAIN else steps[-1].table)
        kept[key] = row if below is not None else weakref.ref(row)
    return row


def one(cache, target, start, steps, step, walk, args, kwargs):
    """Call a view of the graph that rows name: its row is handed to the engine for this one
    call (`Levels.calling`, taken in `Levels.tell`), and the table inside it is in force while
    it runs. For collection paths and shapes, compare the replacement and row with the last run.
    The same object can now match a different selector."""
    levels, stack = cache.levels, cache.stack
    if stack:
        parent = stack[-1]
        pushes = levels.stacks.get(parent)
    else:
        parent, pushes = 0, RELATIVE.LOOSE.get()
    row = step.row() if step.row is not None and not pushes and not steps else None
    if row is None:
        row = row_of(start, pushes[-1] if pushes else None, steps, step)
    if row is not None and row['by'] is not None:
        for rule in row['by'].rules:
            address = id(rule)
            if address not in levels.checked:
                RELATIVE.recheck(rule, levels, parent)
                levels.checked.add(address)
    forced = False
    if walk and parent:
        scope, last = cache.captures.get(parent), MISSING
        current = (step.view, row['key'] if row is not None else None)
        if scope.__class__ is levels.kind:
            if scope.walked is None:
                scope.walked = []
            at, walks = len(scope.walked), scope.walks
            scope.walked.append(current)
            if walks is not None and at < len(walks):
                last = walks[at]
        if last != current:
            forced = parent not in levels.telling
            if forced:
                levels.telling.add(parent)
    inside = TABLE.get() if row is None else row['inside']
    opened = RELATIVE.OPEN
    if row is not None:
        levels.calling = parent, row
        opened[0] += 1                  # (the wrapper asks `Levels.tell` while a style is on anywhere)
    if inside is not start:
        put(inside)
    try:
        return target(*args, **kwargs)
    finally:
        if inside is not start:
            put(start)
        if row is not None:
            opened[0] -= 1
            levels.calling = None
        if forced:
            levels.telling.discard(parent)


def shown(verdict, name, kwargs):
    """Whether a call that the structure in force names is made (`verdict`, style_structure.py:
    `Structure.of`). A hidden one is not: no view is declared, so it has no room and takes no
    hit. One of a branch is made while the branch is open, and the first of them in a run of the
    parent's body declares the header before itself (`fold`). The calls of a view that lays its
    own children out are its parts and are all made (`owns`)."""
    cache = drawing()
    if cache is None:
        return True
    parent = cache.stack[-1] if cache.stack else 0
    if parent and cache.records[parent][2] in OWNERS:
        return True
    if verdict is HIDDEN:
        return False
    runs = FOLDS.get(cache)
    if runs is None:
        runs = FOLDS[cache] = {}
    memo = runs.get(parent)
    # A run of the parent's body is told by the executor's count (a root with no body: by the frame's own set).
    if memo is None or (cache.executor.ran_since(parent, memo[0]) if parent else memo[0] is not cache.frame_roots):
        memo = runs[parent] = [cache.executor.runs if parent else cache.frame_roots, {}]
    opened = memo[1].get(verdict)
    if opened is None:
        opened = memo[1][verdict] = fold(verdict, name, kwargs)
    return opened


def fold(label, name, kwargs):
    """Declare the header of the branch `label` where its first child is about to be, and return
    whether it is open. The header is a view of the parent that is running, keyed by the label:
    the user's choice is its own state, kept with the session and apart from any value. In the
    flow it takes the child's place and the child follows it. A child placed by hand cannot be
    moved from here (its parent computed where it is): the header is drawn above it and `NOTES`
    says so. To change what a header looks like, edit `draw_fold`; to change where it goes, this."""
    view = sys.modules.get(HEADER) or importlib.import_module(HEADER)
    place = {}
    top, left, width = kwargs.get('top'), kwargs.get('left'), kwargs.get('width')
    if top is not None:
        place['top'] = top - view.tall()
        note = f'{label}: {name!r} is placed by hand (top={top:g}), so nothing moves: the header is drawn above it'
        if note not in NOTES:
            NOTES.append(note)
            del NOTES[:-32]
    if left is not None:
        place['left'] = left
    if width is not None and top is not None:
        place['width'] = width
    FOLDING[0] += 1
    try:
        return view.draw_fold(key=f'fold\x1f{label}', label=label, **place)[1]
    finally:
        FOLDING[0] -= 1


class Scoped:
    __slots__ = ()
    scope = TABLE, EMPTY        # what a dispatcher tests for itself (dispatch.py): no table, no asking

    @property
    def on(self):
        return TABLE.get() is not EMPTY


class Views(Scoped):
    """What the dispatcher of a view asks while a table is in force. The thing is the view, the
    type of the value it is called with (`object` when it is passed none) and its name.
    `retained`: its calls are views of the graph, which take a row of their own."""
    __slots__ = ('retained',)

    def __init__(self, retained):
        self.retained = retained

    def call(self, record, args, kwargs):
        start, function = TABLE.get(), record.live()
        table, value = start, args[0]
        if value is ABSENT and kwargs:
            first = FIRST.get(function)
            if first is None:
                body = getattr(function, '__gui_definition__', (function.__dict__.get('__wrapped__'),))[0]
                first = FIRST[function] = gui_prototype.positional(body)[1] or ''
            value = kwargs.get(first, ABSENT)
        steps = None
        name = kwargs.get('name')
        if not name:
            key = kwargs.get('key')
            if key.__class__ is str:
                name = key
            elif key.__class__ is KeyPath:
                parts = key.parts
                name = parts[-1] if parts and parts[-1].__class__ is str else None
                table, steps = led(table, parts, value)
        described = start.structure
        if described is not None and steps is None and not FOLDING[0]:
            # A child of the body that is running: hidden, or under a header with the others of its branch.
            verdict = described.of(name, value)
            if verdict is not None and not shown(verdict, name, kwargs):
                value = None if value is ABSENT else value
                return (False, value, None) if kwargs.get('return_extras') else (False, value)
        thing = object if value is ABSENT else value.__class__
        told = table.told(function, thing, name, value)
        step = table.steps.get(told)
        if step is None:
            step = table.steps[told] = make(table, function, thing, name, value)
        walk = steps is not None or bool(start.shapes)
        if not walk and step is PLAIN:
            return record.original(*args, **kwargs)
        if steps is None:
            steps = ()
        # (A step is kept for every function its table does not name: one of them may be the view it swaps in.)
        target, retained = record.original, self.retained
        if step.view is not None and step.view is not function:
            target, retained = drawer(function, step.view)
        cache = drawing()
        if retained and cache is not None and not step.asks and not (steps and any(held.asks for held in steps)):
            return one(cache, target, start, steps, step, walk, args, kwargs)
        blocks = [(held.block, held.table) for held in steps]
        if step is not PLAIN:
            blocks.append((step.block, step.table))
        return run(cache, target, blocks, args, kwargs) if blocks else target(*args, **kwargs)


class Functions(Scoped):
    """What the dispatcher of any other function asks: a thing only for a row that names it."""
    __slots__ = ()

    def call(self, record, args, kwargs):
        table, function = TABLE.get(), record.live()
        told = table.told(function, None, None, None)
        step = table.steps.get(told)
        if step is None:
            step = table.steps[told] = make(table, function, None, None, None)
        if step is PLAIN:
            return record.original(*args, **kwargs)
        target = record.original
        if step.view is not None and step.view is not function:
            target = drawer(function, step.view)[0]
        if step.block is None and step.table is table:
            return target(*args, **kwargs)
        return run(drawing(), target, ((step.block, step.table),), args, kwargs)


VIEWS, IMMEDIATE, FUNCTIONS = Views(True), Views(False), Functions()
