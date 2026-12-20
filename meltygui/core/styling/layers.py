"""Relative styles as values: a context is an ordered tuple of layers, and resolving is one fold.

    with style(radius=2):                                          # layer 1, outer
        with style(radius=lambda parent, delta: parent + delta):   # layer 2 works on what layer 1 made
            message(text)                                          # an ordinary cached view

Follow one edit by hand:

1. `style(...)` is a description. Coming into force (a block, `push`, the view under a decorator,
   a call that a row of `inside` names) it is read as a `Layer`, a frozen snapshot, and the
   context in force becomes `NOW[0].enter(layer)`. The same layer on the same context is the
   same `Context` object, so "the styling here changed" is `is not`.
2. A view call takes the context in force as it takes an argument. RetainedGui's wrapper mixes
   `STAMP[0]` into what the native memo compares and `Styles.call` keeps the context per view.
   Another context runs the view again; the same one costs nothing. Two more things run a view
   under the same context: a live class that gives another layer (`Styles.refresh`), and a rule
   that reads a live value and answers anew where its layer comes into force (`recheck`).
3. As a run begins (`Capture.begin_view`) the binding is told the context: the layers of fills
   and outlines as they are (`DrawCapture.layers`), which it folds per shape; the margin and
   the font of the view as `fold` here makes them.
4. The fold, the same in Python (`fold`) and in the binding (relative_style.h: `Style::fold`):
   an element's value starts as written. Each layer in turn makes it
   `rule(parent, delta)`, with `parent` the element it is in after this layer and `delta` its
   own value before this layer less the parent's before it. A number adds to the value before
   the layer. An element keeps its value after every layer (a `Trail`) for what is in it.

What is where:
- `Layer`, `Context`: the values. `style`: the caller's spelling, read as a Layer (`style.layer`).
- `Calls`: a call that rows of `inside` name runs under the context those rows make (`Context.step`),
  seen through the dispatchers (core/runtime/dispatch.py) and matched by style_table.py.
- `Styles`: what one surface (a RetainedGui) keeps: the context of each view. `recorder` makes
  the binding's capture that is told a context.
- Margins: `spaced` reads a margin, `fold` resolves it for a view and for the items of its
  body. A margin as written is half the spacing to each neighbour (`halves`), so two halves
  make one gap and the binding is told only the difference (zero: nothing at all). The boxes a
  body paints are folded one stop further in each, by the rule `boxed` hands the binding, whose
  cascade moves them (`space` says who takes part).
- Fonts: sizes and weights are layers like fills (`Context.fonts`), folded per font in the
  binding (relative_style.h: `FontRun::fold`): a view's own font, each font its code pushes,
  the text on each fill. A family and a level stay the nearest style's (`letters`). Outside any
  view the font is pushed for ImGui's own text (`loose`).

Levers: `ON` (the environment variable MELTY_STYLE=stock runs relative_style.py instead);
STYLE_LAYERS in relative_style.h of the binding, how many layers one property keeps apart.
A further property that adds is a name in FILLS (the binding folds it per shape) or a reader
like `spaced` with a `fold` where its elements are met.
"""
import inspect
import os
import sys
import types
import weakref
from contextvars import ContextVar

from meltygui.core.rendering import gui_prototype
from meltygui.core.rendering.gui_prototype import _renderer_name, _window
from meltygui.core.rendering.keyed import KeyPath, keyed
from meltygui.core.runtime import dispatch
from meltygui.core.styling import effect as effects, style_table
from meltygui.core.styling.class_style import MISSING, same
from meltygui.core.styling.relative_style import _hierarchy, _radius, _sides, _view, baked, colours, faced, found
from meltygui.core.styling.relative_style import Levels, _palette, kept, named, number, place, scalar, stroke, written
from meltygui.core.styling.style_calls import drawer
from meltygui.core.styling.style_table import EMPTY, Table

# Lever: which engine draws styles. Anything but 'stock' is this file.
ON = os.environ.get('MELTY_STYLE', 'layers') != 'stock'
DEBUG = bool(os.environ.get('MELTY_STYLE_DEBUG'))

FILLS = ('background', 'radius', 'outline')         # folded by the binding, per shape
LETTERS = ('font_size', 'weight', 'font', 'level')  # carried by the binding's FontRun
GIVEN = FILLS + ('margin',) + LETTERS + ('hierarchy', 'effect', 'inside', 'view')
ABSENT = inspect.Parameter.empty                    # what a view is called with when no value is passed

SERIAL = [0]                                # the last number given to a layer or a context
LAYERS = weakref.WeakValueDictionary()      # what a layer gives -> Layer
DECORATED = STYLES = {}                     # view name -> the style above it (`@style`)
EDITS = [0]                                 # how many decorators were written: a surface that saw fewer runs its views again
SEEN = [False]                              # a style was made in this process: views get a capture that takes one
TABLE = ContextVar('style_layers_table', default=EMPTY)     # the table in force: what the dispatchers test
RUNNING = []                                # (Styles, Capture) of the views whose bodies are running, innermost last
SURFACES = weakref.WeakSet()                # every Styles, for a live class to wake
FIRST = weakref.WeakKeyDictionary()         # view -> the name of its first parameter


class Sides(tuple):
    """Four margins (left, top, right, bottom) with arithmetic side by side, as the binding's
    StyleValue has: with a number, four numbers or another one."""
    __slots__ = ()
    left = property(lambda self: self[0])
    top = property(lambda self: self[1])
    right = property(lambda self: self[2])
    bottom = property(lambda self: self[3])

    def _with(self, other, how):
        if number(other):
            other = (other,) * 4
        return Sides(how(a, b) for a, b in zip(self, other))

    def __add__(self, other): return self._with(other, lambda a, b: a + b)
    def __sub__(self, other): return self._with(other, lambda a, b: a - b)
    def __rsub__(self, other): return self._with(other, lambda a, b: b - a)
    def __mul__(self, other): return self._with(other, lambda a, b: a * b)
    def __truediv__(self, other): return self._with(other, lambda a, b: a / b)
    def __neg__(self): return Sides(-a for a in self)
    def __abs__(self): return Sides(abs(a) for a in self)
    def clip(self, low, high): return Sides(min(max(a, low), high) for a in self)
    __radd__, __rmul__ = __add__, __mul__


NO_SIDES = Sides((0.0, 0.0, 0.0, 0.0))


class Trail:
    """What an element keeps for the elements in it: its value after each layer (`values`), the
    layers by number (`ids`), how many elements down to it took an answer from each (`taken`),
    and its value as `written` and as `styled`."""
    __slots__ = ('ids', 'values', 'taken', 'written', 'styled')

    def __init__(self, ids, values, taken, written, styled):
        self.ids, self.values, self.taken, self.written, self.styled = ids, values, taken, written, styled

    def __eq__(self, other):
        return (other.__class__ is Trail and self.ids == other.ids and self.values == other.values
                and self.taken == other.taken and self.written == other.written)

    __hash__ = None


NO_TRAIL = Trail((), (), (), NO_SIDES, NO_SIDES)


def fold(entries, below, own, ask):
    """One property of one element through the layers that give it: `entries` is ((layer id,
    entry), ...) outer first, `below` the Trail of the element it is in and `own` its value as
    written. `ask(entry, parent, delta, own, depth)` is one layer's answer, None to take none.
    A layer the parent is not under leaves the parent what it is drawn as."""
    written, under, shared = own, below.written, True
    ids, values, counts = [], [], []
    for at, (serial, entry) in enumerate(entries):
        if shared and not (at < len(below.ids) and below.ids[at] == serial):
            shared, under = False, below.styled
        parent = below.values[at] if shared else under
        taken = below.taken[at] if shared else 0
        got = ask(entry, parent, own - under, own, taken)
        ids.append(serial)
        counts.append(taken if got is None else taken + 1)
        if got is not None:
            own = got
        values.append(own)
        under = parent
    return Trail(tuple(ids), tuple(values), tuple(counts), written, own)


# --- Margins -----------------------------------------------------------------------------------------

def spaced(margin, level=None):
    """A `margin` as a layer keeps it: ('add', four sides), ('rule', rule, the arguments it names)
    or ('stops', entries, level). TypeError for anything else."""
    if isinstance(margin, list):
        if not margin:
            raise TypeError('margin needs at least one stop')
        return 'stops', tuple(spaced(stop) for stop in margin), level
    if callable(margin):
        rule = kept(margin)
        names = named(rule)
        if names is None:
            names = ('parent', 'delta')
        return 'rule', rule, tuple(names)
    return 'add', Sides(_sides(margin))


MARKS = ('rect', 'line')    # painted things that hold no item: only a rule that names `kind` gives them a margin


def space(entry, parent, delta, own, depth, kind='view', item=False):
    """One layer's answer for a margin of a `kind` of thing ('view', 'box', or a mark): four
    sides, or None to take none. Who takes part:
    - a number or a rule is for everything: the view, the boxes painted in it (a fill that holds
      an item), and the plain items of its body (`item`, asked as a 'view');
    - a list of stops places framed things, one stop each: the view, then the boxes in it. Plain
      items keep their spacing under a list (`[gap, 0]` and `[0, gap]` both leave the lines of a
      body alone), since an item in a box moves with its box and a spacer is no thing at all."""
    how = entry[0]
    if how == 'add':
        return None if kind in MARKS else own + entry[1]
    if how == 'stops' and item:
        return None
    if how == 'stops':
        stops, level = entry[1], entry[2]
        at = depth
        if callable(level):
            at = 0
            for _ in range(int(depth)):
                at = level(at)
        elif level is not None:
            at = depth + level
        at = min(len(stops) - 1, max(0, at))
        low = int(at)
        first = space(stops[low], parent, delta, own, depth, kind)
        if at == low:
            return first
        # A fractional place blends two stops, and takes none when either does.
        second = space(stops[low + 1], parent, delta, own, depth, kind)
        if first is None or second is None:
            return None
        return first + (second - first) * (at - low)
    if kind in MARKS and 'kind' not in entry[2]:
        return None
    given = {'parent': parent, 'delta': delta, 'depth': depth, 'kind': kind, '_written': own}
    asked = tuple([given[name] for name in entry[2]])
    got = entry[1](*asked)
    remember(entry[1], asked, got)
    if got is None:
        return None
    if number(got):
        return Sides((got,) * 4)
    got = tuple(got)
    if len(got) != 4:
        raise TypeError('a margin rule answers a number or four sides (left, top, right, bottom)')
    if None in got:
        got = tuple(own[at] if side is None else side for at, side in enumerate(got))
    return Sides(got)


# A margin rule is answered here, not in the binding, so what it answered is kept here: rule ->
# {the arguments it was given: its answer}, to ask it again where its layer comes into force
# (`recheck`), as the binding does for the rules of fills and fonts (relative_style.h: style_recheck).
ANSWERS = weakref.WeakKeyDictionary()
CHECKED = weakref.WeakKeyDictionary()   # rule -> the `FRAME` it was last asked again in
FRAME = [0]                             # counts the flushes of every surface (`Styles.refresh`): at least one a frame
MOST = 256                              # Lever: answers kept per margin rule. Past it all go, and it counts as answering anew
DROPPED = object()


def remember(rule, asked, got):
    """`rule` answered `got` for `asked`."""
    try:
        kept_ = ANSWERS.get(rule)
        if kept_ is None:
            kept_ = ANSWERS[rule] = {}
        elif len(kept_) >= MOST:
            kept_.clear()
            kept_[DROPPED] = True
        kept_[asked] = got
    except TypeError:
        pass                    # (no weak reference to it, or an argument with no hash: it is not asked again)


def answers_anew(rule):
    """Ask a margin rule again for all it has answered, once between two flushes: True when an
    answer is another one now (it reads what is outside it). Its answers are dropped then."""
    kept_ = ANSWERS.get(rule)
    if not kept_:
        return False
    if CHECKED.get(rule) == FRAME[0]:
        return False
    CHECKED[rule] = FRAME[0]
    anew = DROPPED in kept_
    if not anew:
        for asked, got in tuple(kept_.items()):
            try:
                anew = bool(rule(*asked) != got)
            except Exception:
                continue        # a rule that raises leaves its answer
            if anew:
                break
    if anew:
        del ANSWERS[rule]
    return anew


def ruled(margin):
    """The rules of a margin as a layer keeps it (`spaced`), each stop's included."""
    if margin is None or margin[0] == 'add':
        return []
    if margin[0] == 'rule':
        return [margin[1]]
    return [rule for stop in margin[1] for rule in ruled(stop)]


def asks(entries):
    """A margin of these layers reads what is written (a rule): the spacing in force is looked up."""
    return any(entry[0] != 'add' for _, entry in entries)


def halves(imgui):
    """A margin as written: half the spacing to each neighbour, so a 12 pixel gap is 6 + 6."""
    across, down = imgui.get_style().item_spacing
    return Sides((across * 0.5, down * 0.5, across * 0.5, down * 0.5))


def boxed(spaces, trail, spacing, imgui):
    """What the binding asks for the margin of all a view's body lays out, when a layer answers
    by rule or by stops: its items (`kind` 'view'), each box its code painted (a fill that holds
    an item) with `depth` boxes around it, and its marks. A box is an element one stop further
    in than what holds it, so the fold goes on from the view's `trail` box by box. The binding
    moves a box, what is in it, the rows after it and their hits (retained_capture.h: cascade)."""
    chain = []      # the Trail of the box at each depth
    written = [spacing]

    def rule(depth, kind):
        depth = int(depth)
        # A margin as written is half the spacing in force where the thing is laid: a body may push
        # its own around the rows of a child window, and the boxes there are folded from that one.
        spacing = halves(imgui)
        if spacing != written[0]:
            written[0] = spacing
            del chain[:]
        item = kind == 'view'       # (the view itself is told its margin by `told`: here it is its items)
        while len(chain) < depth:
            chain.append(fold(spaces, chain[-1] if chain else trail, spacing, space))
        below = chain[depth - 1] if depth else trail
        took = []

        def ask(entry, parent, delta, own, taken):
            got = space(entry, parent, delta, own, taken, kind, item)
            if got is not None:
                took.append(True)
            return got
        made = fold(spaces, below, spacing, ask)
        if not took:
            return None             # every layer skipped it: no margin, and no stop taken
        if kind == 'box' and len(chain) == depth:
            chain.append(made)
        return tuple(made.styled - made.written)
    rule._margin_stops = True       # (the binding counts `depth` by the boxes this rule gave a margin)
    imgui.forget_style(id(rule))    # no answer kept for another rule that had this address
    return rule


def told(trail, placed=False):
    """What the binding is told of a margin: its change from the written one, or None for no change.
    `placed`: the leading sides (left, top) moved the view where it was called (`Styles.lead`), so
    only the trailing ones are the binding's."""
    change = trail.styled - trail.written
    if placed:
        change = (0.0, 0.0, change[2], change[3])
    return tuple(change) if any(abs(side) > 1e-6 for side in change) else None


# --- Layers and contexts -----------------------------------------------------------------------------

class Layer:
    """What one style gives, read once. `id` names it to the binding, `key` tells it from another."""
    __slots__ = GIVEN + ('id', 'key', 'lettered', 'rules', '__weakref__')

    def __repr__(self):
        return f'Layer({", ".join(name for name in GIVEN if getattr(self, name) is not None)})'


def layer(values):
    """The one Layer of `values`, {name: what the style gives as read}."""
    key = tuple([values.get(name) for name in GIVEN])
    try:
        made = LAYERS.get(key)
    except TypeError:               # a value with no hash: the layer is itself
        key = made = None
    if made is None:
        made = Layer()
        for name in GIVEN:
            setattr(made, name, values.get(name))
        SERIAL[0] += 1
        made.id = SERIAL[0]
        made.key = made.id if key is None else key
        made.lettered = any(values.get(name) is not None for name in LETTERS)
        # The rules whose answers are kept (by the binding; a margin's here, `ANSWERS`): asked again where
        # the layer comes into force (`recheck`).
        made.rules = tuple(rule for rule in [entry(values.get(name)) for name in FILLS] + [values.get(name) for name in LETTERS]
                           + ruled(values.get('margin')) if callable(rule))
        if key is not None:
            LAYERS[key] = made
    return made


def joined(layers):
    """One layer of several, the weakest first: each property from the last that gives it, as the
    rows of a table that name one thing give it. None when they give nothing."""
    if len(layers) == 1:
        return layers[0]
    values = {}
    for one in layers:
        for name in GIVEN:
            value = getattr(one, name)
            if value is not None:
                values[name] = value
    return layer(values) if values else None


def entry(value):
    """A fill property as the binding takes it in a layer: the fixed offset of a number, else the rule."""
    offset = getattr(value, '_offset', None)
    return value if offset is None else offset


class Context:
    """The styles in force somewhere: `layers` outer first, and the `table` for the calls made
    there. `start` is where the layers that came into force at a view's own call begin (None: a
    block, or a body). The rest is read off the layers once: `fills` (background, radius, outline
    as ((layer id, entry), ...) each, or None), `spaces` the same for margins, `lettered` and
    `hierarchy`. `steps` remembers what each kind of call runs under."""
    __slots__ = ('layers', 'table', 'start', 'stamp', 'kids', 'steps', 'fills', 'spaces', 'lettered', 'hierarchy',
                 'effect', 'parent', 'fonts', '__weakref__')

    def __init__(self, layers, table, start=None, effect=None, parent=None):
        self.layers, self.table, self.start, self.effect = layers, table, start, effect
        # A context keeps the one it was made from, and is kept by none: while a view holds one, the
        # contexts on the way to it are the same objects in every frame.
        self.parent = parent
        SERIAL[0] += 1
        # What the native memo of a view call compares (RetainedGui's wrapper): any 64 bits that differ.
        self.stamp = (SERIAL[0] * 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF if layers or table is not EMPTY else 0
        self.kids = weakref.WeakValueDictionary()
        self.steps = {}
        fills = tuple(tuple((one.id, entry(getattr(one, name))) for one in layers if getattr(one, name) is not None)
                      for name in FILLS)
        self.fills = fills if any(fills) else None
        self.spaces = tuple((one.id, one.margin) for one in layers if one.margin is not None)
        self.lettered = any(one.lettered for one in layers)
        # Sizes and weights as the binding folds them per font (relative_style.h: FontRun::fold).
        self.fonts = tuple(tuple((one.id, getattr(one, name)) for one in layers if getattr(one, name) is not None)
                           for name in ('font_size', 'weight'))
        self.hierarchy = next((one.hierarchy for one in reversed(layers) if one.hierarchy is not None), None)

    def __repr__(self):
        return f'Context({", ".join(map(repr, self.layers))}; {self.table!r})'

    def enter(self, entered, table=None, call=False):
        """The context with `entered` on top. `table`: the one in force there (default: what the
        layer's `inside` makes of this one's). `call`: it comes into force at a view's own call."""
        if table is None:
            table = self.table if entered is None or entered.inside is None else tabled(entered.inside, self.table)
        key = (entered, table, call)
        made = self.kids.get(key)
        if made is None:
            # An effect is local: for the fills of the block that gives it and the views called there.
            if entered is None:
                made = Context(self.layers, table, parent=self)
            else:
                made = Context(self.layers + (entered,), table, len(self.layers) if call else None,
                               self.effect if entered.effect is None else entered.effect, self)
            self.kids[key] = made
        return made

    def body(self):
        """The context a view's body runs under: this one, with nothing coming into force at a call
        and no effect (the view took it for its own fills: its views take none from it)."""
        return self if self.start is None and self.effect is None else self.enter(None, self.table)

    def step(self, function, thing, name, value, swaps=True):
        """What a call of `function` for a thing (the type of its value, its name) runs under here:
        (the layer its rows give or None, the table inside it, the function run in its place or None).
        The rows that end with it give its style; one of them may give another function to draw
        it (`view`), and then the thing is that one: its rows join in."""
        table = self.table
        applied = {row: rank for rank, row in table.ending(function, thing, name, value)}
        fresh, drawn = list(applied), function
        while swaps:
            view = next((row.style.view for row in reversed(fresh) if row.style.view is not None), None)
            if view is None or view is drawn:
                break
            drawn, fresh = view, []
            for rank, row in table.ending(drawn, thing, name, value):
                if row not in applied:
                    applied[row] = rank
                    fresh.append(row)
        given = joined([row.style.layer() for row in sorted(applied, key=applied.get)]) if applied else None
        inside = table.within(drawn, thing, name, value)
        if given is not None and given.inside is not None:
            # A table as written is the table inside; a rule is asked with the one inside.
            if callable(given.inside):
                asked(given.inside, inside, tabled(given.inside, inside))
            inside = tabled(given.inside, inside)
        if given is None and inside is table and drawn is function:
            return None
        return given, inside, None if drawn is function else drawn


ROOT = Context((), EMPTY)
NOW = [ROOT]            # the context in force where the code is running
STAMP = [0]             # its stamp, for RetainedGui's wrapper


def switch(context):
    """`context` is in force from here on."""
    NOW[0] = context
    STAMP[0] = context.stamp
    if TABLE.get() is not context.table:
        TABLE.set(context.table)


# --- The caller's spelling ---------------------------------------------------------------------------

def _checked(check, *args):
    """Drop only the bad property when there is a view to show the error in."""
    try:
        return check(*args)
    except Exception as error:
        from meltygui.core.rendering.gui_window_prototype import _render_error
        caller = sys._getframe(3)
        if not _render_error(style, error, f'{caller.f_code.co_qualname}:{caller.f_lineno}:{check.__name__}'):
            raise
        return None


def sized(name, value):
    """A `font_size` or a `weight` as a layer keeps it: a number (an offset), a rule, or the rule
    its stops make (asked at the place of the font: relative_style.py `_palette`)."""
    value = scalar(name, value)
    return _palette(value, (), None, float) if value.__class__ is tuple else value


def read(values):
    """The Layer of what a style was written with: each keyword as the engine keeps it."""
    def given(name, check, *more):
        value = values.get(name, MISSING)
        return None if value is MISSING or value is None else _checked(check, value, *more)

    level = values.get('level', MISSING)
    level = None if level is MISSING or level is None else _checked(scalar, 'level', level, False)
    font_size, weight = values.get('font_size', MISSING), values.get('weight', MISSING)
    inside = values.get('inside', MISSING)
    return layer({
        'background': given('background', colours, level), 'radius': given('radius', _radius, level),
        'outline': given('outline', stroke, level), 'margin': given('margin', spaced, level),
        'font_size': None if font_size is MISSING or font_size is None else _checked(sized, 'font_size', font_size),
        'weight': None if weight is MISSING or weight is None else _checked(sized, 'weight', weight),
        'font': given('font', faced), 'level': level, 'hierarchy': given('hierarchy', _hierarchy),
        'effect': given('effect', effects.looked), 'view': given('view', _view),
        'inside': None if inside is MISSING or inside is None else _checked(kept if callable(inside) else table_of, inside)
    })


class style:
    """Rules for what is drawn: above a view (`@style(...)` over `@gui` or `@os_window`) for that
    view and every view inside it, or around a part of a body (`with style(...):`, or `push()`
    and `pop()`) for what is drawn there and the views called there. Blocks nest as layers, outer
    first: each works on what the one before made. `style(MyClass)` reads the keywords from the
    class each time it comes into force, so an assignment shows; explicit keywords win.
    A number offsets, a rule answers from `parent` and `delta`, a list gives one stop per level.
    `inside` is a table {path: style} for the calls made under it, `view` (in a row) what draws
    the thing in place of the function the code called."""
    __slots__ = ('source', 'values', 'read', 'raw', 'live', 'opened', '__weakref__')
    # What tells two styles apart where a rule holds one (relative_style.py: `kept`, `alike`): the layer it gives.
    _source = None
    same = property(lambda self: self.layer().key)

    def __init__(self, source=MISSING, /, **given):
        for name in given:
            if name not in GIVEN:
                raise TypeError(f'style() takes {", ".join(GIVEN)}: {name!r} is none of them')
        if source is not MISSING and not isinstance(source, type):
            raise TypeError('style() takes a class as its positional argument')
        SEEN[0] = True
        self.source, self.values, self.opened = source, given, []
        table = given.get('inside')
        # Read again each time it comes into force: a class, or a table with a row that reads one.
        self.live = source is not MISSING or (isinstance(table, dict) and any(row.__class__ is style and row.live
                                                                             for row in table.values()))
        self.read = self.raw = None
        if not self.live:
            self.read = read(given)

    def __getattr__(self, name):
        if name in GIVEN:
            return getattr(self.layer(), name)
        raise AttributeError(name)

    def layer(self):
        """What it gives now, as a Layer: the same object until a value it reads is another one."""
        if not self.live:
            return self.read
        source = self.source
        raw = {} if source is MISSING else {name: getattr(source, name) for name in GIVEN
                                            if name not in self.values and getattr(source, name, None) is not None}
        table = self.values.get('inside', raw.get('inside'))
        rows = tuple(row.layer() for row in table.values() if row.__class__ is style) if isinstance(table, dict) else ()
        before = self.raw
        if (self.read is None or before[1] != rows or before[0].keys() != raw.keys()
                or any(not same(before[0][name], value) for name, value in raw.items())):
            self.read, self.raw = read({**raw, **self.values}), (raw, rows)
        if source is not MISSING:
            watch(source)
        ran = running()
        if ran is not None:
            # The view whose body reads the class runs again when it gives another layer (`Styles.refresh`).
            ran[0].readers.setdefault(ran[2], []).append((self, self.read))
        elif source is not MISSING:
            # Outside any view (an immediate root): the surface whose frame it is draws another one.
            for styles in SURFACES:
                owner = styles.owner
                if owner is not None and owner.frame_roots is not None:
                    styles.readers.setdefault(0, []).append((self, self.read))
        return self.read

    def __call__(self, view):
        if not getattr(view, '__gui__', False):
            raise TypeError('@style goes above @gui or @os_window')
        DECORATED[_renderer_name(view.__gui_definition__[0])] = self
        EDITS[0] += 1
        return view

    def push(self):
        """This style holds from here on, until `pop`, or until the body that is running ends."""
        before = NOW[0]
        entered = self.layer()
        context = before.enter(entered)
        if callable(entered.inside):
            asked(entered.inside, before.table, context.table)
        opened(context, entered, before)
        self.opened.append((before, entered))

    def pop(self):
        if not self.opened:
            raise RuntimeError('style.pop() without a push: styles are popped last first')
        before, entered = self.opened[-1]
        if NOW[0].layers[len(before.layers):] != (entered,):
            raise RuntimeError('style.pop() out of order: styles are popped last first')
        self.opened.pop()
        block(before, entered, NOW[0], False)

    def __enter__(self):
        self.push()
        return self

    def __exit__(self, *error):
        self.pop()
        return False


def block(context, entered, other, opens):
    """A block opens (`opens`: `context` has `entered` on top of `other`) or closes (`context` is
    the one before it, `other` the one that ends): `context` is in force, and the capture of the
    view whose body is running is told what `entered` gives."""
    switch(context)
    ran = running()
    if ran is None:
        if opens and entered is not None and entered.rules:
            recheck(entered)
        loose(context, entered, opens)
        return
    styles, scope, node = ran
    if opens and entered is not None and entered.rules:
        recheck(entered, styles, node)
    if DEBUG:
        print('layers: block', 'open' if opens else 'close', entered, 'in', node, scope and scope.name, file=sys.stderr)
    if scope is not None:
        scope.block(context, entered, other, opens)
    elif opens:
        # Its capture was made before the process had a style: it gets one that takes a style, a frame on.
        styles.late.add(node)
        if styles.owner.request_frame:
            styles.owner.request_frame()


def opened(context, entered, before):
    """A block opens. One that fails on the way (a rule of an effect that raises) is closed again:
    nothing of it is in force, and the error is its caller's."""
    try:
        block(context, entered, before, True)
    except BaseException:
        try:
            block(before, entered, context, False)
        finally:
            switch(before)
        raise


def running():
    """(Styles, capture, view) of the view whose body is running, or None when none is. The capture
    is None for one that takes no style: it was made before the process had a style."""
    if RUNNING:
        styles, scope = RUNNING[-1]
        stack = styles.owner.stack
        if stack and stack[-1] == scope.node and scope.running:
            return styles, scope, scope.node
    for styles in SURFACES:
        owner = styles.owner
        if owner is not None and owner.stack:
            return styles, None, owner.stack[-1]
    return None


# --- Tables: which calls a row names --------------------------------------------------------------------

def check(row, key):
    """What tells the style of a row apart (style_table.py: `row`): the layer it gives now."""
    if row.__class__ is not style:
        raise TypeError(f'style(inside=...): the row of {key!r} is {row!r}, not a style')
    return row.layer().key


def table_of(mapping):
    """The table of `style(inside={...})`, as written."""
    if not hasattr(mapping, 'items'):
        raise TypeError('style(inside=...) takes a table, {path: style}, or a function of the table around it (parent)')
    return arm(style_table.write(mapping, check))


def tabled(inside, around):
    """The table a layer's `inside` puts in force where `around` is: itself when it was written
    as a table, else what its rule answers from the one around."""
    if inside.__class__ is Table:
        return inside
    shown = around.shown
    result = inside(shown)
    if result is shown:
        return around
    if not hasattr(result, 'items'):
        raise TypeError(f'a rule of style(inside=...) answers a table, {{path: style}}, not {result!r}')
    return arm(style_table.merge(result, around, check))


class Asked:
    """A rule of `inside` and the table it was asked with: `layer` asks it again, as a live
    class is read again (`Styles.refresh`)."""
    __slots__ = ('rule', 'around')

    def __init__(self, rule, around):
        self.rule, self.around = rule, around

    def layer(self):
        return tabled(self.rule, self.around)


def asked(rule, around, answer):
    """A rule of `inside` answered `answer` in the body that is running: that view runs again
    when the rule answers another table, with no body run to ask it (a row that comes and goes
    with a setting)."""
    ran = running()
    if ran is not None:
        ran[0].readers.setdefault(ran[2], []).append((Asked(rule, around), answer))


def arm(table):
    """The functions `table` names are asked for from here on, and every view when a row names a
    thing by its type, name or shape."""
    if not table.armed:
        table.armed = True
        for function in table.functions:
            seen(function)
        for row, _ in table.rows:
            last = row.path[-1]
            if row.style.view is not None and row.kinds[-1] == style_table.FUNCTION and not last.__dict__.get('__gui__'):
                dispatch.instrument(last, FUNCTIONS, written=True)
        if table.general:
            watch_views()
    return table


BODIES = weakref.WeakSet()      # the bodies of the public views: a surface's binding of one is not a view to see
WATCHED = [False]


def seen(function):
    """Instrument one function a table names, or one view there is."""
    marks = function.__dict__
    if not marks.get('__gui__'):
        return dispatch.instrument(function, FUNCTIONS)
    definition = marks.get('__gui_definition__')
    if definition is not None:
        BODIES.add(definition[0])
        return dispatch.instrument(function, VIEWS if definition[1].get('use_cache', True) else IMMEDIATE)
    if marks.get('__wrapped__') not in BODIES:
        return dispatch.instrument(function, VIEWS)


def watch_views():
    """Every view call is seen from here on: the views made so far and, through the two functions
    that make them, the ones made later."""
    if WATCHED[0]:
        return
    WATCHED[0] = True
    from meltygui.core.rendering.retained_gui_prototype import RetainedGui
    for view in sorted(gui_prototype.VIEWS, key=lambda view: '__gui_definition__' not in view.__dict__):
        seen(view)
    maker = Maker()
    dispatch.instrument(gui_prototype.gui, maker)
    dispatch.instrument(RetainedGui.gui, maker)


class Maker:
    """What the dispatchers of `gui` and `RetainedGui.gui` ask: each view is instrumented as it is made."""
    on = True

    def call(self, record, args, kwargs):
        made = record.original(*args, **kwargs)
        if made.__class__ is types.FunctionType and made.__dict__.get('__gui__') and dispatch.recorded(made) is None:
            seen(made)
        return made


def led(context, key, passed):
    """A view is called with a key that carries the keys `key` (a KeyPath's parts): by a
    collection, for the item of its value that they lead to. The values on the way are things
    the item is in, each under its key as its name: the context after them."""
    ran = running()
    if ran is None:
        return context
    call = ran[0].owner.invocations.get(ran[2])
    if call is None or call[0] is ABSENT:
        return context
    value, within = call[0], []
    try:
        for part in key:
            value = keyed(value.__class__).get(value, part)
            within.append((value, part))
    except (LookupError, AttributeError, TypeError):
        return context
    if value is not passed:
        return context
    for value, part in within[:-1]:
        context = stepped(context, None, value.__class__, part if part.__class__ is str else None, value, False)[0]
    return context


def stepped(context, function, thing, name, value, swaps=True, call=False):
    """(the context a call for a thing runs under, the function run in its place or None)."""
    key = context.table.told(function, thing, name, value), swaps, call
    step = context.steps.get(key, MISSING)
    if step is MISSING:
        found_ = context.step(function, thing, name, value, swaps)
        step = None if found_ is None else (weakref.ref(context.enter(found_[0], found_[1], call)), found_[2], found_[:2])
        if found_ is None or found_[0] is None or not callable(found_[0].inside):
            context.steps[key] = step       # (a row whose table is a rule is asked at each call)
    if step is None:
        return context, None
    under = step[0]()
    if under is None:
        # Nothing ran under it since: made again from what the rows gave.
        under = context.enter(step[2][0], step[2][1], call)
        context.steps[key] = (weakref.ref(under), step[1], step[2])
    return under, step[1]


class Calls:
    """What a dispatcher asks while a table is in force. The thing is the function, the type of
    the value it is called with (`object` when it is passed none) and its name. `kind`: a view
    of the graph (it takes the context as its own), a view that draws in its caller's body, or
    any other function (a thing only for a row that names it)."""
    __slots__ = ('kind',)
    scope = TABLE, EMPTY        # what a dispatcher tests for itself (dispatch.py): no table, no asking

    def __init__(self, kind):
        self.kind = kind

    @property
    def on(self):
        return TABLE.get() is not EMPTY

    def call(self, record, args, kwargs):
        before, function = NOW[0], record.live()
        context = before
        if self.kind == 'function':
            thing = name = value = None
        else:
            value = args[0]
            if value is ABSENT and kwargs:
                first = FIRST.get(function)
                if first is None:
                    body = getattr(function, '__gui_definition__', (function.__dict__.get('__wrapped__'),))[0]
                    first = FIRST[function] = gui_prototype.positional(body)[1] or ''
                value = kwargs.get(first, ABSENT)
            name = kwargs.get('name')
            if not name:
                key = kwargs.get('key')
                if key.__class__ is str:
                    name = key
                elif key.__class__ is KeyPath:
                    parts = key.parts
                    name = parts[-1] if parts and parts[-1].__class__ is str else None
                    context = led(context, parts, value)
            thing = object if value is ABSENT else value.__class__
        retained = self.kind == 'view'
        context, view = stepped(context, function, thing, name, value, True, retained)
        if context is before and view is None:
            return record.original(*args, **kwargs)
        target = record.original
        if view is not None:
            target, retained = drawer(function, view)
            if not retained and self.kind == 'view':
                context = context.body()
        if retained:
            # A view of the graph takes the context where it is called (`Styles.call`): nothing is drawn here.
            if context.start is not None:
                ran = running()
                for one in context.layers[context.start:]:
                    if one.rules:
                        recheck(one, ran and ran[0], ran[2] if ran else 0)
            switch(context)
            try:
                return target(*args, **kwargs)
            finally:
                switch(before)
        entered = context.layers[-1] if len(context.layers) > len(before.layers) else None
        opened(context, entered, before)
        try:
            return target(*args, **kwargs)
        finally:
            block(before, entered, context, False)


VIEWS, IMMEDIATE, FUNCTIONS = Calls('view'), Calls('immediate'), Calls('function')


# --- Live classes ------------------------------------------------------------------------------------

WATCHES = {}        # id of a class -> its watch, kept while the class lives


class Changes:
    """A class that a style reads was assigned to: a surface with a view (or an immediate root)
    that read another value of it draws a frame, where those views run again (`Styles.refresh`).
    An equal value, and a class no body reads any more, wake nothing."""

    def wake(self, token):
        for styles in tuple(SURFACES):
            owner = styles.owner
            if owner is not None and owner.request_frame and any(
                    one.layer() is not given for uses in tuple(styles.readers.values()) for one, given in uses):
                owner.request_frame()


CHANGES = Changes()


def watch(cls):
    """Wake an idle window when `cls` or a base of it is assigned to (CPython 3.12: dictionary watches)."""
    if id(cls) in WATCHES or sys.version_info < (3, 12):
        return
    try:
        from meltygui.core.windowing import glfw_utils
        _, token = glfw_utils.waker(CHANGES, 0)
        watching = glfw_utils._wakes._watch_class
        for base in cls.__mro__:
            if base is not object and id(base) not in WATCHES:
                watching(base, token)
                WATCHES[id(base)] = weakref.ref(base, lambda _, address=id(base): WATCHES.pop(address, None))
    except Exception:
        WATCHES[id(cls)] = None     # no window system: a change shows with the next frame


# --- Fonts -------------------------------------------------------------------------------------------

def letters(layers, start):
    """What the binding is told of the fonts of a view or block beside the layers of sizes and
    weights (`Context.fonts`, which it folds per font): (family, level rule, place, on). These
    three are the nearest style's. The layers from `start` on come into force here; a rule or
    stops stay in force further in, so the nearest one before `start` is told too. `place`:
    where the layers here put their own text on the stops."""
    here, before = layers[start:], layers[:start]
    face = next((one.font for one in reversed(here) if one.font is not None), None)
    if face is None:
        face = next((one.font for one in reversed(before) if callable(one.font) or one.font.__class__ is tuple), None)
    level = next((one.level for one in reversed(here) if one.level is not None), None)
    last = {name: next((getattr(one, name) for one in reversed(here) if getattr(one, name) is not None), None)
            for name in LETTERS}
    at = place(last['font_size'], last['weight'], last['font'], last['level'])
    if level is None:
        level = next((one.level for one in reversed(before) if callable(one.level)), None)
    on = any(one.lettered for one in layers)
    return found(face), level if callable(level) else None, at, on


def loose(context, entered, opens):
    """A block opens or closes outside any view (the body of an immediate root, or the style above
    one): the text drawn there is ImGui's own, so its font is pushed for it in the binding
    (open_style_font), and the views called there begin with that font."""
    if entered is None or not entered.lettered:
        return
    binding = sys.modules.get('meltygui_imgui')
    if not hasattr(binding, 'open_style_font'):
        return
    if not opens:
        binding.close_style_font()
        return
    face, level, at, _ = letters(context.layers, len(context.layers) - 1)
    baked(binding)
    binding.open_style_font(None, None, entered.font_size is not None, entered.weight is not None, face, level,
                            entered.font is not None, at is None and entered.level is not None, at, context.fonts)


def recheck(entered, styles=None, node=0):
    """A layer comes into force: in `node` of `styles` (a block opens in its body, or its run
    begins under it), or outside any view. A rule may read what is outside it (a setting, a
    slider's value) and the binding keeps its answers, so it is asked again for what it answered,
    once a frame; when an answer is another one the views drawn with the old ones run again."""
    changed = getattr(sys.modules.get('meltygui_imgui'), 'style_changed', None)
    if changed is None:
        return
    for rule in entered.rules:
        if changed(rule) or answers_anew(rule):
            # (By the rule, not by this layer: one rule may be in several styles, and the binding
            # says that it answers anew only once a frame.)
            for surface in tuple(SURFACES):
                surface.turn(rule, node if surface is styles else 0)


# --- One surface -------------------------------------------------------------------------------------

def recorder(base):
    """The binding's DrawCapture, told the context of its view as each run begins."""
    cascades = hasattr(base, 'cascaded')
    contours = hasattr(base, 'restack')     # (a binding that keeps the items of child windows: flow-contours)

    class Capture(base):
        styles = None       # the Styles of its surface, held weakly and called to read it
        node = 0
        name = ''           # the view's name, for the style above it (DECORATED)
        portal = False      # a popup or a floating window
        context = ROOT      # what its body runs under
        told = None         # what the binding was last told for its runs: (context, tint)
        bare = True         # the binding was never told a style for it: a run under no style is the binding's own
        fonted = False      # the binding was told a font for its runs
        edged = None        # the margin the binding was last told for its runs
        items = None        # the margin of the items of its body, as its run began
        scrolling = False
        flowing = False     # the graph was told its drawing moved what it laid out
        seated = False      # its parent has seated it (Styles.seat)
        look = None         # its effects (effect.py: Look): of its own style, or of the block it is called in
        told_own = None     # those as the binding was last told them for its runs (`relook`)
        looking = None      # the look of the levels drawn now, in the run that is drawing
        looks_run = None    # the looks told in its last run, each as it was told: what moves with no body run
        running = False     # its body is running
        before = None       # the context in force as its run began
        trail = NO_TRAIL    # its margin, for the views and items in it
        spacing = NO_SIDES  # the margin as written of the items of its body
        opened = ()         # the blocks open in the run that is drawing, each with what it changed

        def begin_view(self, width, height, x, y, label):
            styles = self.styles()
            owner, node = styles.owner, self.node
            if styles.readers:
                styles.readers.pop(node, None)
            called = styles.contexts.get(node, ROOT)
            if called is ROOT and self.bare and not DECORATED and node not in styles.painted:
                # Nothing is in force and the binding was told nothing: the run it always made.
                self.before = NOW[0]
                RUNNING.append((styles, self))
                if self.before is not ROOT:
                    switch(ROOT)
                base.begin_view(self, width, height, x, y, label)
                self.running = True
                return
            self.bare = False
            start = len(called.layers) if called.start is None else called.start
            context = called.body()
            own = DECORATED.get(self.name)
            if DEBUG and self.running:
                print('layers: begin while running', self.name, file=sys.stderr)
            self.before = NOW[0]
            RUNNING.append((styles, self))
            look = called.effect
            if own is not None:
                given = own.layer()
                # (Its effect is for its own ground and fills: the views its body calls take none from it.)
                context = context.enter(given).body()
                look = look if given.effect is None else given.effect
            self.look = look = look if look is not None and look.parts else None
            self.context, self.opened = context, []
            switch(context)
            for one in context.layers[start:]:
                if one.rules:
                    recheck(one, styles, node)
            above = owner.captures.get(owner.graph.parent(node))
            if above.__class__ is not styles.kind:
                above = None
            fills, lettered = context.fills, context.lettered
            # (A view whose body opens a block that paints is styled from its first shape: `painted`.)
            styled = (fills is not None or lettered or look is not None or bool(context.hierarchy)
                      or node in styles.painted)
            tint = styles.backdrop(node) if styled else None
            if self.told != (context, tint):
                self.told = context, tint
                if DEBUG:
                    print('layers: tell', self.name, fills, context.spaces, tint, file=sys.stderr)
                if fills is not None:
                    self.layers(*fills)
                elif styled:
                    self.layers((), (), ())
                else:
                    self.layers(on=False)
                # A run is styled at all when it has a rule: `written` draws as written, and the layers fold.
                self.restyle(written if styled else None, tint, self.portal, None)
            # The margin: its own, of what `fold` makes of the layers and the view around it.
            spaces = context.spaces
            margin = items = None
            if spaces:
                around = above.trail if above is not None else NO_TRAIL
                asked = asks(spaces)
                self.trail = fold(spaces, around, styles.gaps.get(node, NO_SIDES) if asked else NO_SIDES, space)
                self.spacing = halves(owner.imgui) if asked else NO_SIDES
                margin = told(self.trail, node in styles.led)
                items = self.inner(spaces)
            elif self.trail is not NO_TRAIL:
                self.trail = NO_TRAIL
            if margin != self.edged or (margin is not None and self.scrolling != owner.graph.is_scrollable(node)):
                self.scrolling = margin is not None and owner.graph.is_scrollable(node)
                self.remargin(margin, self.scrolling)
                self.edged = margin
            if margin is not None:
                if self.scrolling:
                    self.rescroll(*owner.graph.state(node).scroll_offset)
                if above is not None:
                    self.surround(above)
            if lettered or self.fonted:
                face, level, at, on = letters(context.layers, start)
                if on:
                    baked(owner.imgui)
                # Sizes and weights are the context's layers, folded per font in the binding.
                self.refont(None, None, on, above, face, level, at, context.fonts if on else None)
                self.fonted = on
            if look is not None or self.told_own is not None:
                # Told as each run begins: a reach that is a rule is asked here.
                shown = None
                if look is not None:
                    styles.ready(look)
                    shown = look.told()
                if shown != self.told_own:
                    self.relook(shown)
                    self.told_own = shown
                self.looks_run = [(look, shown)] if look is not None else None
            elif self.looks_run is not None:
                self.looks_run = None
            self.looking = look
            base.begin_view(self, width, height, x, y, label)
            self.running = True
            self.items = margin
            if items != margin:
                # The items of its body are one level further in than the view: told as the run has begun.
                self.margins(items)
                self.items = items
            if context.hierarchy:
                owner.imgui.core._show_hierarchy(self, True)

        def inner(self, spaces):
            """What the binding is told for the margin of what the body lays out: the change of
            its items, which every box in it shares while the layers only add; else the rule
            that folds each box by its depth (`boxed`), made anew for the run so that a rule
            which reads a live value answers with it."""
            if not asks(spaces):
                return told(fold(spaces, self.trail, self.spacing, space))
            return boxed(spaces, self.trail, self.spacing, self.styles().owner.imgui)

        def block(self, context, entered, other, opens):
            """A block opens or closes in the body that is running: the binding is told what
            `entered` gives, as `context` has it now."""
            owner = self.styles().owner
            if entered is None:
                return
            if opens and entered.rules:
                self.opened = [*self.opened, entered]
            paints = entered.background is not None or entered.radius is not None or entered.outline is not None
            if paints or entered.effect is not None:
                self.styles().painted.add(self.node)
            if paints or (entered.effect is not None and opens):
                fills = context.fills
                if fills is None:
                    self.layers((), (), (), running=True)
                else:
                    self.layers(*fills, running=True)
            if entered.margin is not None:
                spaces = context.spaces
                if asks(spaces):
                    self.spacing = halves(owner.imgui)
                items = self.inner(spaces) if spaces else None
                if items != self.items:
                    self.margins(items)
                    self.items = items
            if entered.hierarchy is not None:
                owner.imgui.core._show_hierarchy(self, bool(context.hierarchy))
            if entered.lettered:
                if opens:
                    face, level, at, _ = letters(context.layers, len(context.layers) - 1)
                    baked(owner.imgui)
                    self.fonts(None, None, True, face, level, context.fonts)
                    self.font_open(entered.font_size is not None, entered.weight is not None, entered.font is not None,
                                   at is None and entered.level is not None, at)
                else:
                    self.font_close()
                    face, level, _, on = letters(context.layers, len(context.layers))
                    self.fonts(None, None, on, face, level, context.fonts if on else None)
            # (Last: an effect that fails as it opens leaves a block that closes as any other.)
            if entered.effect is not None:
                look = context.effect if opens or context is not self.context else self.look
                look = look if look is not None and look.parts else None
                if look is not self.looking:
                    self.styles().tell_look(self, look)

        def finish(self):
            if self.running:
                self.running = False
                if DEBUG and not (RUNNING and RUNNING[-1][1] is self):
                    print('layers: finish out of order', self.name, [scope.name for _, scope in RUNNING], file=sys.stderr)
                if RUNNING and RUNNING[-1][1] is self:
                    RUNNING.pop()
                switch(self.before)
                self.before = None

        def end(self):
            # (A body that raised ends here, with no `end_view`.)
            self.finish()
            base.end(self)
            self.front()

        def front(self):
            """The run is over. Its items moved under a pointer at rest so that another one is in
            front there (the binding's `restack`): the hover it drew is the last run's, and the
            view runs once more in the next frame."""
            if contours and self.restack:
                self.styles().owner.wake_next(self.node)

        def end_view(self, end_if_idle):
            ended = base.end_view(self, end_if_idle)
            if ended:
                self.front()
            self.finish()
            styles = self.styles()
            if self.looks_run is not None or self.node in styles.moving or self.node in styles.glass:
                styles.moved(self)
            if self.moved:
                styles.settle(self)
            if cascades and self.cascaded != self.flowing:
                # Its containers moved what it laid out, or no longer do: the graph asks this
                # capture where a child is drawn and what is under the pointer (`remap`, `unmap`).
                self.flowing = self.cascaded
                styles.owner.graph.cascade(self.node, self if self.flowing else None)
            if not self.seated:
                styles.seat(self)
            return ended

    return Capture


FONT = 0xFFFFFFFF       # the bits of a view call's `around` that are the font there


class Styles:
    """What one surface (a RetainedGui) keeps of styles: the context each view was called under
    (`contexts`), and the views that read a live class (`readers`). The names RetainedGui reads
    off the stock engine's Levels and this design has no use for are empty here (at the end)."""

    def __init__(self, owner):
        self.owner = owner
        self.kind = None            # the capture class of this surface's binding (`recorder`)
        self.contexts = {}          # view -> the Context it was last called under
        self.gaps = {}              # view -> its margin as written where it was called, under a margin rule
        self.led = set()            # views whose leading margin moved them where they are called (`lead`)
        self.painted = set()        # views whose body opens a block that gives fills or effects: styled runs
        self.leading = None         # what `lead` did for the call being made: read by `call`
        self.readers = {}           # view -> [(style, the layer it gave)] its body read from a live class
        self.lettered = {}          # view -> the font and epoch around its last call (`letter`)
        self.late = set()           # views whose body opened a block under a capture that takes no style
        self.edits = EDITS[0]
        SURFACES.add(self)
        # Effects (`ready`, `moved`, `move` below): the programs this surface linked, the views whose
        # effects move with no body run, and the views that read what is behind them.
        self.programs, self.next_trim, self.moving, self.glass, self.backdrops, self.demote = {}, 64, {}, {}, {}, set()
        self.live = False
        # Read by RetainedGui, unused here.
        self.held, self.telling, self.pushed, self.changed = 0, set(), {}, set()
        # (RetainedGui drops `classes[0]` as a frame begins and a view's as it is retired: the readers.)
        self.classes = self.readers
        self.rooted = None          # the layer of the style above the immediate root, while its frame draws

    # Effects are the stock engine's as they are (relative_style.py): linking a program once per
    # surface, a block's look, what an effect reads that no body runs for.
    ready, trim, tell_look = Levels.ready, Levels.trim, Levels.tell_look
    moved, move, unglass = Levels.moved, Levels.move, Levels.forget

    @property
    def blocks(self):
        """Whether a view's tint is asked of its capture (RetainedGui._background)."""
        return SEEN[0]

    def capture(self, node):
        """The recorder of one view: the binding's own until the process has made a style, so an
        app without one runs the code it always did."""
        owner = self.owner
        if not SEEN[0]:
            scope = owner.imgui.DrawCapture(f'gui-capture-{id(owner)}-{node}')
        else:
            if self.kind is None:
                if not getattr(owner.imgui, 'STYLE_LAYERS', False):
                    raise RuntimeError('style() needs a meltygui-imgui with DrawCapture.layers: build the binding of '
                                       '~/Desktop/meltygui-imgui-style-layer-flow')
                self.kind = recorder(owner.imgui.DrawCapture)
                from meltygui import hdr_color
                owner.imgui.set_style_curve(*hdr_color._curve_params())
            scope = self.kind(f'gui-capture-{id(owner)}-{node}')
            scope.styles = weakref.ref(self)
            scope.node = node
            scope.name = _renderer_name(owner.records[node][2])
            scope.portal = bool(owner.graph.is_portal(node))
        around = self.lettered.get(node, 0) & FONT
        if around:
            baked(owner.imgui)
            scope.around(around)
        return scope

    def lead(self, kwargs):
        """A view is about to be called under a margin (RetainedGui's wrapper, before the call is
        placed): the cursor moves by what its leading sides (left, top) change, so the whole view
        is placed there, with all it paints and its hit boxes. An axis the call fixes (`left=`,
        `top=`), a popup and a floating window are in no flow: the binding insets those instead."""
        self.leading = None
        if 'popup' in kwargs or kwargs.get('melty_window'):
            return
        context = NOW[0]
        ran = running()
        if ran is None or ran[0] is not self:
            return
        imgui = self.owner.imgui
        around = ran[1].trail if ran[1] is not None else NO_TRAIL
        own = halves(imgui) if asks(context.spaces) else NO_SIDES
        change = fold(context.spaces, around, own, space)
        change = change.styled - change.written
        across = 0.0 if kwargs.get('left') is not None else change[0]
        down = 0.0 if kwargs.get('top') is not None else change[1]
        if across or down:
            x, y = imgui.get_cursor_screen_pos()
            imgui.set_cursor_screen_pos((x + across, y + down))
        self.leading = context

    def call(self, node, around):
        """A view is called (RetainedGui's wrapper): the context in force is its own from here on.
        True when it is to run again now: it was drawn under another context or font. One the
        frame's input already ran runs in the next frame instead, so no body runs twice in one."""
        context, owner = NOW[0], self.owner
        again = False
        if self.leading is context:
            self.led.add(node)
        elif node in self.led:
            self.led.discard(node)
            again = True
        self.leading = None
        if self.contexts.get(node, ROOT) is not context:
            if context is ROOT:
                del self.contexts[node]
            else:
                self.contexts[node] = context
            scope = owner.captures.get(node)
            if scope is not None and scope.__class__ is not self.kind:
                self.retake(node)
            again = True
        if context.spaces and asks(context.spaces):
            gap = halves(owner.imgui)
            if self.gaps.get(node) != gap:
                self.gaps[node] = gap
                again = True
        if again and owner.executor.ran_since(node, owner.since):
            owner.wake_next(node)
            again = False
        if self.lettered.get(node) != around and self.letter(node, around):
            again = True
        return again

    def retake(self, node):
        """A view whose capture was made before the process had a style gets one that takes a style."""
        owner = self.owner
        owner.executor.forget_capture(node)
        owner.captures.pop(node).close()

    def letter(self, node, around):
        """A view is called under another `around` than at its last call: another font (the low
        bits), which its capture is told for the runs of the view alone, or another epoch above
        them (RetainedGui.atlas). True when the view is to run again."""
        old = self.lettered.get(node)
        self.lettered[node] = around
        owner = self.owner
        if old is None or (old ^ around) & FONT:
            scope = owner.captures.get(node)
            if scope is not None:
                scope.around(around & FONT)
            if old is None:
                return False
            if old & FONT:
                if owner.executor.ran_since(node, owner.since):
                    owner.wake_next(node)
                    return False
                return True
            if old == around & ~FONT:
                return False
        return not owner.executor.ran_since(node, owner.drawn)

    def refresh(self, tree=False):
        """A frame begins (RetainedGui._renew, `tree`) or is flushed. The views whose body read a
        live class run again when it gives another layer now. True (under a host with a tree)
        when every view is to run where the tree declares it: a decorator was written since."""
        owner = self.owner
        if not owner.stack:
            FRAME[0] += 1       # (not for a flush inside a running body: a rule is asked again once, not per call)
        if owner.hosted is not tree or owner.stack:
            return False
        if RUNNING or NOW[0] is not ROOT:
            # A frame begins: what a body that raised left in force is over.
            del RUNNING[:]
            switch(ROOT)
        for node in self.late:
            if node in owner.captures and owner.captures[node].__class__ is not self.kind:
                self.retake(node)
                owner.graph.invalidate_node(node)
        self.late.clear()
        if self.moving:
            self.move()
        for node, uses in tuple(self.readers.items()):
            if not node:
                continue                # an immediate root read it: it runs with every frame
            if node not in owner.records:
                del self.readers[node]
            elif any(one.layer() is not given for one, given in tuple(uses)):
                del self.readers[node]
                owner.graph.invalidate_node(node)
        if self.edits == EDITS[0]:
            return False
        self.edits = EDITS[0]
        for node in owner.records:
            scope = owner.captures.get(node)
            if scope is not None and scope.__class__ is not self.kind:
                self.retake(node)
            if not tree:
                owner.graph.invalidate_node(node)
        return True

    def enter(self):
        """The host's tree begins (RetainedGui.frame). An immediate root is no view: the style
        above it is in force for the views its body calls. True when one is: `leave` ends it."""
        own = DECORATED.get(self.owner.imgui_input.root)
        if own is None:
            return False
        self.rooted = given = own.layer()
        context = ROOT.enter(given)
        switch(context)
        if given.rules:
            recheck(given)
        loose(context, given, True)
        return True

    def leave(self):
        loose(ROOT, self.rooted, False)
        self.rooted = None
        switch(ROOT)

    def turn(self, rule, node):
        """`rule` answers anew (`recheck`, as a layer that holds it comes into force in `node`; 0:
        on another surface, or outside a view): the views drawn under any layer that holds it run
        again. Those inside `node` in this frame, as its body calls them; the others in the next,
        since they may have run in this one, as has a view inside that the frame's input ran."""
        owner = self.owner
        if owner is None:
            return
        users = [user for user, scope in owner.captures.items() if scope.__class__ is self.kind
                 and any(rule in one.rules for one in (*scope.context.layers, *scope.opened))]
        if not users:
            return
        inside, pending = set(), list(owner.capture_children.get(node, ())) if node else []
        while pending:
            child = pending.pop()
            inside.add(child)
            pending.extend(owner.capture_children.get(child, ()))
        for user in users:
            if user in inside and not owner.executor.ran_since(user, owner.since):
                owner.graph.invalidate_node(user)
            elif user != node and user not in owner.stack and user in owner.records:
                owner.wake_next(user)

    def backdrop(self, node):
        """A view's own opaque background as its code wrote it (its `tint`), or None: its first level."""
        owner = self.owner
        state = owner.states.get(node)
        call = owner.invocations.get(node)
        tint = call[1].get('tint') if call is not None else None
        if state is not None:
            tint = state.get('tint', tint)
        if tint is not None and (len(tint) == 3 or tint[3] >= 1.0):
            return tint
        return None

    def tint(self, background):
        """A view's `tint` as its run styled it (RetainedGui._background, as the run ends)."""
        owner = self.owner
        scope = owner.captures.get(owner.stack[-1])
        if scope.__class__ is not self.kind:
            return background
        styled = scope.tint
        if not (styled is None or len(background) > 3 and background[3] < 1.0):
            background = styled
        if background[3] > 0.0:
            # A view that keeps a margin clear inside its rectangle paints its tint itself, inside it.
            asked = (owner.invocations.get(owner.stack[-1]) or (None, {}))[1]
            if scope.paint(background, asked.get('width', 0.0) is None, asked.get('height', 0.0) is None):
                return (0.0, 0.0, 0.0, 0.0)
        return background

    def seat(self, scope):
        """A view's first run is done. Alone (mounted after its parent ran) it took the window's
        background: the parent's last run seats it here, and it runs again in the next frame."""
        scope.seated = True
        owner = self.owner
        parent = owner.graph.parent(scope.node)
        if not parent or parent in owner.stack:
            return
        held = owner.captures.get(parent)
        if held.__class__ is self.kind:
            (left, top), (x, y) = owner.graph.origin(parent), owner.graph.origin(scope.node)
            if held.seat(scope, x - left, y - top):
                owner.wake_next(scope.node)

    def settle(self, scope):
        """A view drew other fills than in its last run: each view inside is seated on the fill
        that holds it now, and one that was drawn on another runs again."""
        owner = self.owner
        origin = owner.graph.origin
        left, top = origin(scope.node)
        for child in owner.capture_children.get(scope.node, ()):
            held = owner.captures.get(child)
            if held.__class__ is self.kind:
                x, y = origin(child)
                seated = scope.seat(held, x - left, y - top)
                if seated == 1:
                    owner.graph.invalidate_node(child)
                elif seated == 2:
                    owner.wake_next(child)

    def forget(self, node):
        """A view's capture is dropped: the view may stay, or be another function's from here on
        (a row swapped what draws it), so what its call was given (`contexts`) stays with it."""
        self.painted.discard(node)
        self.late.discard(node)
        self.unglass(node)

    def retire(self, node):
        """The view is gone from the tree (RetainedGui, where it drops what it kept per view)."""
        self.contexts.pop(node, None)
        self.gaps.pop(node, None)
        self.led.discard(node)

    def release(self):
        """The surface is closed: nothing of it is kept."""
        SURFACES.discard(self)
        for kept_ in (self.contexts, self.gaps, self.readers, self.lettered, self.late, self.programs, self.moving,
                      self.glass, self.backdrops, self.demote):
            kept_.clear()
        self.owner = None


if ON:
    # What imports `style` from the stock module gets this spelling: one engine draws in a process.
    import meltygui.core.styling.relative_style as _stock
    _stock.stock_style, _stock.style = _stock.style, style
