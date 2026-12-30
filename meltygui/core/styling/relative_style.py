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
  make one gap. The binding applies the change during layout. Groups and ID scopes
  advance the rule for their contents without adding another perimeter.
- Fonts: sizes and weights are layers like fills (`Context.fonts`), folded per font in the
  binding (relative_style.h: `FontRun::fold`): a view's own font, each font its code pushes,
  the text on each fill. A family and a level stay the nearest style's (`letters`). Outside any
  view the font is pushed for ImGui's own text (`loose`).

"""
import inspect
import math
import operator
import sys
import types
import weakref
from contextvars import ContextVar
from functools import partial

from meltygui.core.rendering import gui_prototype
from meltygui.core.rendering.gui_prototype import _renderer_name, _window
from meltygui.core.rendering.keyed import KeyPath
from meltygui.core.runtime import dispatch
from meltygui.core.styling import effect as effects, style_table
from meltygui.core.styling.style_table import EMPTY, Table

FILLS = ('background', 'radius', 'outline', 'font_color', 'decoration')         # folded by the binding, per shape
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


MISSING = object()


# What tells two rules apart (`kept`) -> the one function that is asked for all that are the same.
# It holds no rule: one goes when the last style, pushed row or view that held it does (`gone`).
RULES = weakref.WeakValueDictionary()
# Keep the previous key so a live function edit can retire it in constant time.
WATCHED = {}
# The rules that take no weak reference: held for good, so that no other rule gets their address.
PINNED = {}
_readers = weakref.WeakKeyDictionary()


def written(parent, delta):
    """Preserve the incoming background difference relative to this layer's resolved parent."""
    return parent + delta


def same(before, after):
    if before is after:
        return True
    if type(before) is not type(after):
        return False
    if type(after) in (tuple, list):
        return len(before) == len(after) and all(same(a, b) for a, b in zip(before, after))
    return type(after) in (int, float, str) and before == after


def drawer(called, view):
    """Keep the original identity and let the normal @gui call choose the host.
    Plain callables bypass their dispatcher since the style rows already matched.
    """
    theirs, ours = getattr(called, '__gui_definition__', None), getattr(view, '__gui_definition__', None)
    if theirs is not None and ours is not None:
        window = _window.get()
        bindings, cache = getattr(window, 'bindings', None), getattr(window, 'cache', None)
        if bindings is not None and hasattr(cache, 'gui'):
            bound = bindings.get((called, view))
            if bound is None:
                identity = gui_prototype._renderer_name(theirs[0], theirs[1].get('state_id'))
                bound = bindings[called, view] = gui_prototype._view_call(ours[0], {**ours[1], 'state_id': identity})
                bound.__name__ = called.__name__
            return bound, ours[1].get('use_cache', True)
    record = dispatch.recorded(view) if isinstance(view, types.FunctionType) else None
    target = view if record is None else record.defaults(view)
    marks = getattr(view, '__dict__', {})
    return target, bool(marks.get('__gui__')) and (ours is None or ours[1].get('use_cache', True))


def named(rule):
    """The arguments `rule` is given, as its signature names them, or None without the binding.
    TypeError for a name the binding does not have (meltygui-imgui: `style_arguments`)."""
    arguments = getattr(sys.modules.get('meltygui_imgui'), 'style_arguments', None)
    return None if arguments is None else arguments(rule)


def _sides(value):
    return _four(value, 'margin', 'sides (left, top, right, bottom)')


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def colour(value, alpha=0.0):
    if number(value):
        return (value, value, value, alpha)
    if isinstance(value, tuple) and len(value) in (3, 4) and all(number(c) for c in value):
        return value if len(value) == 4 else (*value, alpha)
    raise TypeError('A background, decoration or font_color takes a grey value, an RGB or RGBA tuple, a rule, or a list of these')


def corners(value):
    return _four(value, 'radius', 'corner radii')


def _four(value, name, parts):
    if number(value):
        value = (value,) * 4
    if isinstance(value, tuple) and len(value) == 4 and all(number(c) for c in value):
        return value
    raise TypeError(f'style({name}=...) takes finite pixel offsets, four {parts}, a rule, or a list of these')


def _arguments(rule):
    names = named(rule)
    if names is None:
        from inspect import signature, Parameter
        names = tuple(p.name for p in signature(rule).parameters.values() if p.default is Parameter.empty)
    return names


def channels(rule, convert):
    """Adapt a stop once, preserving the argument order of an ordinary rule."""
    if not callable(rule):
        return convert(rule)
    rule = kept(rule)
    names = _arguments(rule)
    if names == ('parent', 'delta'):
        return rule
    if any(name not in ('parent', 'delta') for name in names):
        raise TypeError('a style stop takes parent and delta')
    return kept(lambda parent, delta: rule(*[parent if name == 'parent' else delta for name in names]))


def colours(value, level, name='background'):
    return _fills(value, level, colour, name)


def _radius(value, level):
    return _fills(value, level, corners)


def _shift(amount):
    # Each layer offsets the components it receives from the preceding layer.
    rule = kept(lambda _written: _written + amount)
    rule._offset = amount
    return rule


def _fills(value, level, convert, name=None):
    """A literal adds once per scope to each shape. A rule can compound at each nesting level."""
    if callable(value):
        named(value)
        return kept(value)
    if not isinstance(value, list):
        amount = convert(value)
        return amount if convert is _width else _shift(amount)
    if not value:
        name = name or ('radius' if convert is corners else 'outline')
        raise TypeError(f'{name} needs at least one stop')
    return _palette(tuple(channels(stop, convert) for stop in value), level, convert, keep_alpha=name == 'decoration')


def _palette(stops, level, convert, keep_alpha=False):
    step = channels(level, convert) if callable(level) else None
    last = len(stops) - 1

    def palette(parent, delta, depth, _written):
        if step is None:
            at = (level or 0) + depth
        else:
            at = 0
            for _ in range(int(depth)):
                at = step(at, 0)
        at = min(last, max(0, at))
        index = int(at)

        def answer(i):
            stop = stops[i]
            if not callable(stop):
                return _written + stop
            # Each stop can use a different kind of rule, even in the same blend.
            call = getattr(sys.modules.get('meltygui_imgui.core'), '_style_call', None)
            return call(stop, (parent, delta)) if call else stop(parent, delta)

        low = answer(index)
        if at == index:
            return low

        def components(value):
            if value is None:
                return parent + delta
            if convert is _width or convert is float:
                return value
            if not number(value):
                value = tuple(value)
                if None in value:
                    relative = parent + delta
                    value = tuple(relative[i] if c is None else c for i, c in enumerate(value))
            return colour(value, _written[3] if keep_alpha else 1.0) if convert is colour else corners(value)

        left, right = components(low), components(answer(index + 1))
        if convert is _width or convert is float:
            return left + (right - left) * (at - index)
        return tuple(a + (b - a) * (at - index) for a, b in zip(left, right))

    result = kept(palette)
    if convert is float:
        result._font_stops = len(stops)
    return result


def _width(outline):
    if not number(outline):
        raise TypeError('style(outline=...) takes finite pixel offsets, a rule, or a list of these')
    return float(outline)


def stroke(outline, level=None):
    return _fills(outline, level, _width)


def scalar(name, value, stops=True):
    """A `font_size`, a `weight` or a `level` as the binding takes it: a rule, a number, or (not a
    `level`) the stops, a tuple of numbers. One out of range is the nearest in range where the
    font is found, as a rule's answer is (meltygui-imgui: FONT_SMALLEST to FONT_LARGEST,
    FONT_LIGHTEST to FONT_HEAVIEST; a place: the stops)."""
    if value is None:
        return None
    if callable(value):
        named(value)
        return kept(value)
    if stops and isinstance(value, (list, tuple)) and value:
        if all(number(stop) for stop in value):
            return tuple(float(stop) for stop in value)
        if all(number(stop) or callable(stop) for stop in value):
            return _palette(tuple(channels(stop, float) for stop in value), None, float)
    if not number(value):
        raise TypeError(f'style({name}=...) takes a number{", a list of numbers (the stops)" if stops else ""} '
                        'or a function of the arguments it names (parent, delta)')
    return float(value)


def faced(value):
    """A `font` as the binding takes it: the number of the family a name stands for (fonts.py:
    `family`), a tuple of them for stops, or a rule (`facing`)."""
    if value is None:
        return None
    if callable(value):
        return facing(value)
    from meltygui.core.styling.fonts import family
    if isinstance(value, str) and value:
        return float(family(value))
    if isinstance(value, (list, tuple)) and value and all(isinstance(name, str) and name for name in value):
        return tuple(float(family(name)) for name in value)
    raise TypeError('style(font=...) takes the name of a font, a list of names (the stops) '
                    'or a function of the arguments it names (parent, delta)')


def facing(rule):
    """A `font` rule as the binding asks it. Families go by number there; the rule is given their
    names, `parent` the family around the font and `delta` the family the code wrote, and
    answers a name (None: as written). A name with no font is the family around it."""
    names = named(rule)
    if names is None:
        names = ('parent', 'delta')
    if not set(names) <= {'parent', 'delta'}:
        raise TypeError('style(font=...) takes a function of parent and delta')
    rule = kept(rule)

    def asked(parent, delta):
        from meltygui.core.styling.fonts import family, family_name, missing
        given = {'parent': family_name(int(parent)), 'delta': family_name(int(delta))}
        answer = rule(*[given[name] for name in names])
        if answer is None:
            return None
        if not isinstance(answer, str):
            raise TypeError('a font rule answers the name of a font')
        answer = family(answer)
        return -1.0 if missing(answer) else float(answer)
    return kept(asked)


def found(face):
    """A `font` as the binding is told it now: a name with no font (fonts.py: `missing`) is the
    family around it. Asked where the rules are told, since a lookup answers later."""
    if face is None or callable(face):
        return face
    from meltygui.core.styling.fonts import missing
    if type(face) is tuple:
        return tuple(-1.0 if missing(int(family)) else family for family in face)
    return None if missing(int(face)) else face


def place(font_size, weight, font, level):
    """The place on the stops a style gives the text it comes into force for (the view under
    it, the block it opens): its `level` when that is a number, 0 where it writes stops, else
    None: the rule in force, or the step of one."""
    if level is not None and not callable(level):
        return level
    if type(font_size) is tuple or type(weight) is tuple or type(font) is tuple:
        return 0.0
    if getattr(font_size, '_font_stops', 0) or getattr(weight, '_font_stops', 0):
        return 0.0
    return None


def baked(binding):
    """The binding knows the fonts of the atlas as it is baked now: told before a font rule is
    asked, once per bake (`FontManager.tell`)."""
    from meltygui.core.melty import Melty
    fonts = Melty.font_mgr
    if fonts is not None:
        fonts.tell(binding)


def alike(values):
    """The values a rule holds (its defaults, what it captured), as what tells them apart: a style
    by what it gives (`check`), anything else itself. A rule of a table that hands
    on a style made for it (`lambda parent: parent | {float: small}`) is the same rule when that
    style gives the same, so a table built anew around it is the table it was."""
    for value in values:
        if value.__class__ is style:
            return tuple([(style, check(value, None)) if value.__class__ is style else value for value in values])
    return values


def kept(rule):
    """The one function kept for a rule: a lambda written in a body is another object in every run,
    and it is the same rule when its code, its defaults and what it captured are the same (`alike`),
    and a method when it is bound to the same thing as well. One that holds a value with no hash,
    or is no plain function or method, is itself."""
    try:
        bound, keywords, closure = getattr(rule, '__self__', None), rule.__kwdefaults__, rule.__closure__
        key = (rule.__code__, id(rule.__globals__), alike(rule.__defaults__) if rule.__defaults__ else None,
               alike(tuple([cell.cell_contents for cell in closure])) if closure else (),
               None if bound is None else id(bound), tuple(keywords.items()) if keywords else None)
        same = RULES.get(key)
    except (AttributeError, TypeError, ValueError):
        key = same = None
    if same is not None:
        return same
    address = id(rule)
    if address not in WATCHED and address not in PINNED:
        try:
            weakref.finalize(rule, gone, address).atexit = False
            WATCHED[address] = None
        except TypeError:
            PINNED[address] = rule
    if key is not None:
        RULES[key] = rule
        WATCHED[address] = key
    return rule


def gone(address):
    """The rule at `address` was freed. The binding keeps answers by that address, and the next
    rule made may get it: its answers are dropped (meltygui-imgui: `forget_style`)."""
    WATCHED.pop(address, None)
    forget_answers(address)


def uses_literal(rule, field):
    """A cached rule can read its literal in a helper."""
    for function in field.preview or ():
        if function is not rule:
            _readers.setdefault(function, weakref.WeakSet()).add(rule)


def literal_edited(function):
    rule_edited(function)
    for rule in tuple(_readers.get(function, ())):
        rule_edited(rule)


def rule_edited(rule):
    """The function kept its identity. Drop the old code's cache entry and repaint its users."""
    address = id(rule)
    if address not in WATCHED:
        return
    key = WATCHED[address]
    if key is not None:
        RULES.pop(key, None)
        WATCHED[address] = None
    ANSWERS.pop(rule, None)
    forget_answers(address)
    for surface in tuple(SURFACES):
        surface.turn(rule, 0)


def forget_answers(address):
    forget = getattr(sys.modules.get('meltygui_imgui'), 'forget_style', None)
    if forget is not None:
        forget(address)


def _hierarchy(value):
    if type(value) is not bool:
        raise TypeError('style(hierarchy=...) takes True or False')
    return value


def _view(view):
    if not callable(view):
        raise TypeError(f'style(view=...) takes what draws the thing: a view, or anything that can be called, not {view!r}')
    return view


class _SideComparison(TypeError):
    """The rule needs a number for each side."""


class Sides(tuple):
    """Four margins (left, top, right, bottom) with arithmetic side by side, as the binding's
    StyleValue has: with a number, four numbers or another one."""
    __slots__ = ()
    left = property(lambda self: self[0])
    top = property(lambda self: self[1])
    right = property(lambda self: self[2])
    bottom = property(lambda self: self[3])

    def _compare(self, other):
        if isinstance(other, (Sides, int, float)):
            raise _SideComparison('Compare individual margin sides inside a style rule')
        return NotImplemented

    __lt__ = __le__ = __gt__ = __ge__ = _compare

    def _with(self, other, how):
        if number(other):
            other = (other,) * 4
        return Sides(map(how, self, other))

    def __add__(self, other): return self._with(other, operator.add)
    def __sub__(self, other): return self._with(other, operator.sub)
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
        delta = NO_SIDES if own is under else own - under
        got = ask(entry, parent, delta, own, taken)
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


def _margin_answer(rule, asked):
    try:
        return rule(*asked)
    except _SideComparison:
        pass
    sides = []
    for i in range(4):
        parts = [float(arg[i]) if isinstance(arg, Sides) else arg for arg in asked]
        sides.append(rule(*parts))
    return None if sides == [None] * 4 else tuple(sides)


def space(entry, parent, delta, own, depth, kind='view'):
    """One layer's answer for a view, widget, group or explicitly selected drawing."""
    how = entry[0]
    if how == 'add':
        if kind in MARKS:
            return None
        return entry[1] if own is NO_SIDES else own + entry[1]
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
    got = _margin_answer(entry[1], asked)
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
                anew = bool(_margin_answer(rule, asked) != got)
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


def boxed(spaces, trail, spacing, forget):
    """Resolve sibling spacing at the active group/ID depth. A painted
    hierarchy is only needed for rules targeting marks or custom box levels."""
    chain = []

    def rule(depth, kind, _written):
        depth = int(depth)
        while len(chain) < depth:
            chain.append(fold(spaces, chain[-1] if chain else trail, spacing, space))
        below = chain[depth - 1] if depth else trail
        took = []

        def ask(entry, parent, delta, own, taken):
            got = space(entry, parent, delta, own, taken, kind)
            if got is not None:
                took.append(True)
            return got
        # Local spacing changes the written shares, never the current stop.
        written = Sides(_written)
        made = fold(spaces, below, written, ask)
        if not took:
            return None             # every layer skipped it: no margin, and no stop taken
        if kind == 'box' and len(chain) == depth:
            chain.append(made)
        return tuple(made.styled - made.written)
    rule._margin_stops = True
    # A rule selecting painted marks skips ordinary layout. Merely naming
    # kind or using a list must not move an already placed control again.
    selects = any('kind' in (named(fn) or ()) for _, entry in spaces for fn in ruled(entry))
    rule._painted = selects and rule(0, 'view', spacing) is None
    forget(id(rule))                # no answer kept for another rule that had this address
    return rule


def position_context(context, name):
    """Include a decorator before the caller places an explicitly positioned view."""
    own = DECORATED.get(name)
    if own is not None:
        layer = own.layer()
        if layer.margin is not None:
            return context.enter(layer)
    return context


def perimeter():
    """Start a measured layout. Its labels and placed cells share the same four sides."""
    if not NOW[0].spaces:
        return NO_SIDES
    ran = running()
    if ran is not None and ran[1] is not None and ran[1].perimeters is None:
        ran[1].perimeters = {}
    return placement(NOW[0])


def _margin_at(above, spaces, gap, depth):
    """Rows share a path for this draw. Positioned cells and sibling spacing start at different gaps."""
    outer = above.trail if above is not None else NO_TRAIL
    if above is not None and above.perimeters is not None and above.context.spaces is spaces:
        levels = above.perimeters.get(gap)
        if levels is None:
            levels = above.perimeters[gap] = []
        while len(levels) <= depth:
            levels.append(fold(spaces, levels[-1] if levels else outer, gap, space))
        return levels[depth]
    for _ in range(depth):
        outer = fold(spaces, outer, gap, space)
    return fold(spaces, outer, gap, space)


def placement(context):
    """Only layers added since this view was placed translate its local coordinates."""
    spaces = context.spaces
    if not spaces:
        return NO_SIDES
    ran = running()
    above = ran[1] if ran else None
    inherited = 0 if above is None or above.perimeters is not None else len(above.context.spaces)
    if inherited == len(spaces):
        return NO_SIDES
    made = context.fixed_margin
    if made is None:
        depth = getattr(ran[0].owner.imgui.core, '_margin_depth', None) if ran else None
        made = _margin_at(above, spaces, NO_SIDES, depth() if depth else 0)
    # Compare at the same depth. A change of stop alone creates no new origin.
    return made.styled - made.values[inherited - 1] if inherited else made.styled


def told(trail):
    """Signed change from the written gap, once per side."""
    change = trail.styled if trail.written is NO_SIDES else trail.styled - trail.written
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
    block, or a body). The rest is read off the layers once: `fills`, `ink` and `marks` hold
    ((layer id, entry), ...) per property, `spaces` the same for margins, `lettered` and
    `hierarchy`. `steps` remembers what each kind of call runs under."""
    __slots__ = ('layers', 'table', 'start', 'stamp', 'kids', 'steps', 'fills', 'ink', 'marks', 'spaces', 'lettered', 'hierarchy',
                 'effect', 'parent', 'fonts', 'letters', 'fixed_margin', 'fixed_items', 'rows', '__weakref__')

    def __init__(self, layers, table, start=None, effect=None, parent=None):
        self.layers, self.table, self.start = layers, table, start
        self.effect = effect if effect is not None and effect.parts else None
        # A context keeps the one it was made from, and is kept by none: while a view holds one, the
        # contexts on the way to it are the same objects in every frame.
        self.parent = parent
        self.rows = ()
        SERIAL[0] += 1
        # What the native memo of a view call compares (RetainedGui's wrapper): any 64 bits that differ.
        self.stamp = (SERIAL[0] * 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF if layers or table is not EMPTY else 0
        self.kids = weakref.WeakValueDictionary()
        self.steps = {}
        fills = tuple(tuple((one.id, entry(getattr(one, name))) for one in layers if getattr(one, name) is not None)
                      for name in FILLS)
        self.ink, self.marks = fills[3:]
        self.fills = fills[:3] if any(fills) else None
        if (self.ink or self.marks) and fills[0]:
            # Keep the background at each foreground rule, even between two background changes.
            tones = tuple((one.id, entry(one.background) if one.background is not None else (0.,) * 4)
                          for one in layers if one.background is not None or one.font_color is not None
                          or one.decoration is not None)
            self.fills = tones, fills[1], fills[2]
        self.spaces = tuple((one.id, one.margin) for one in layers if one.margin is not None)
        # Numeric margins add the same offset to every item. Rules and stops
        # still need the parent and the current spacing when the view runs.
        self.fixed_margin = self.fixed_items = None
        if self.spaces and not asks(self.spaces):
            self.fixed_margin = fold(self.spaces, NO_TRAIL, NO_SIDES, space)
            self.fixed_items = told(self.fixed_margin)
        self.letters = {}
        self.lettered = any(one.lettered for one in layers)
        # Sizes and weights as the binding folds them per font (relative_style.h: FontRun::fold).
        self.fonts = tuple(tuple((one.id, getattr(one, name)) for one in layers if getattr(one, name) is not None)
                           for name in ('font_size', 'weight'))
        self.hierarchy = next((one.hierarchy for one in reversed(layers) if one.hierarchy is not None), None)

    def __repr__(self):
        return f'Context({", ".join(map(repr, self.layers))}; {self.table!r})'

    def enter(self, entered, table=None, call=False, rows=()):
        """The context with `entered` on top. `table`: the one in force there (default: what the
        layer's `inside` makes of this one's). `call`: it comes into force at a view's own call."""
        if table is None:
            table = self.table if entered is None or entered.inside is None else tabled(entered.inside, self.table)
        key = (entered, table, call, rows)
        made = self.kids.get(key)
        if made is None:
            layers = self.layers if entered is None else self.layers + (entered,)
            start = len(self.layers) if call and entered is not None else None
            effect = self.effect if entered is None or entered.effect is None else entered.effect
            made = Context(layers, table, start, effect, self)
            made.rows = rows
            self.kids[key] = made
        return made

    def body(self):
        """Pass the resolved style to descendants without reapplying call-specific rules."""
        return self if self.start is None else self.enter(None, self.table)

    def step(self, function, thing, name, value):
        """What a call of `function` for a thing (the type of its value, its name) runs under here:
        (the layer its rows give or None, the table inside it, the function run in its place or None).
        The rows that end with it give its style; one of them may give another function to draw
        it (`view`), and then the thing is that one: its rows join in."""
        table = self.table
        applied = {row: rank for rank, row in table.ending(function, thing, name, value)}
        fresh, drawn = list(applied), function
        while fresh:
            view = next((row.style.view for row in reversed(fresh) if row.style.view is not None), None)
            if view is None or view is drawn:
                break
            drawn, fresh = view, []
            for rank, row in table.ending(drawn, thing, name, value):
                if row not in applied:
                    applied[row] = rank
                    fresh.append(row)
        rows = tuple(sorted(applied, key=applied.get))
        given = joined([row.style.layer() for row in rows]) if rows else None
        inside = table.within(drawn, thing, name, value)
        if given is not None and given.inside is not None:
            # A table as written is the table inside; a rule is asked with the one inside.
            if callable(given.inside):
                asked(given.inside, inside, tabled(given.inside, inside))
            inside = tabled(given.inside, inside)
        if given is None and inside is table and drawn is function:
            return None
        return given, inside, None if drawn is function else drawn, rows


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
    return _palette(value, None, float) if value.__class__ is tuple else value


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
        'font_color': given('font_color', colours, level, 'font_color'),
        'decoration': given('decoration', colours, level, 'decoration'),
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
    `decoration` colours marks such as lines and triangles. Its offsets adjust the mark itself.
    For `font_color` an offset is measured from the resolved background under the text.
    `inside` is a table {path: style} for the calls made under it, `view` (in a row) what draws
    the thing in place of the function the code called."""
    __slots__ = ('source', 'values', 'read', 'raw', 'live', 'opened', '__weakref__')
    # What tells two styles apart where a rule holds one (relative_style.py: `kept`, `alike`): the layer it gives.
    same = property(lambda self: self.layer().key)

    def __init__(self, source=MISSING, /, **given):
        for name in given:
            if name not in GIVEN:
                raise TypeError(f'style() takes {", ".join(GIVEN)}: {name!r} is none of them')
        if source is not MISSING and not isinstance(source, type):
            raise TypeError('style() takes a class as its positional argument')
        SEEN[0] = True
        if effects._edits:
            effects._preview(sys._getframe(1), given)
        self.source, self.values, self.opened = source, given, []
        window = _window.get()
        if window is not None and window.cache._inspections:
            from meltygui.model.inspect_style_model import constructed
            constructed(self, sys._getframe(1))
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
            # Keep the last stops separate from the lists the inspector edits in place.
            for name, value in raw.items():
                if type(value) is list:
                    raw[name] = value.copy()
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
        window = _window.get()
        if window is not None and window.cache._inspections:
            from meltygui.model.inspect_style_model import entered
            entered(self, sys._getframe(1))
        return self

    def __exit__(self, *error):
        try:
            window = _window.get()
            if window is not None and window.cache._inspections and (not error or error[0] is None):
                cache = window.cache
                inspection = cache._inspections.get(cache.stack[-1] if cache.stack else 0)
                if inspection is not None:
                    inspection.style_exit(sys._getframe(1))
        finally:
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
        if entered is not None and (entered.lettered or entered.font_color is not None or entered.decoration is not None
                                    or (entered.background is not None and (context.ink or context.marks))):
            loose(context, opens)
        return
    styles, scope, node = ran
    if opens and entered is not None and entered.rules:
        recheck(entered, styles, node)
    if scope is not None:
        scope.block(context, entered, other, opens)
        return
    # The first style can open before the parent has a style recorder. Its plain
    # capture already supports item margins, which its children need on this frame.
    capture = styles.owner.captures.get(node)
    if capture is not None and entered is not None and entered.margin is not None:
        imgui = styles.owner.imgui
        capture.margins(context.fixed_items if context.fixed_margin is not None or not context.spaces
                        else boxed(context.spaces, NO_TRAIL, halves(imgui), imgui.forget_style))
    if opens:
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
INSTRUMENTED = [False]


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
    if INSTRUMENTED[0]:
        return
    INSTRUMENTED[0] = True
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


def stepped(context, function, thing, name, value, call=False):
    """(the context a call for a thing runs under, the function run in its place or None)."""
    key = context.table.told(function, thing, name, value), call
    step = context.steps.get(key, MISSING)
    if step is MISSING:
        found_ = context.step(function, thing, name, value)
        if found_ is None:
            step = None
        else:
            entered, table, replacement, rows = found_
            args = entered, table, call, rows
            step = weakref.ref(context.enter(*args)), replacement, args
        if found_ is None or found_[0] is None or not callable(found_[0].inside):
            context.steps[key] = step       # (a row whose table is a rule is asked at each call)
    if step is None:
        return context, None
    under = step[0]()
    if under is None:
        # Nothing ran under it since: made again from what the rows gave.
        under = context.enter(*step[2])
        context.steps[key] = (weakref.ref(under), step[1], step[2])
    return under, step[1]


def collection_context():
    """A collection without selectors needs no per-item style resolution."""
    return NOW[0] if NOW[0].table is not EMPTY else None


def select(context, view, value, key):
    """Resolve the virtual call before deciding whether it can be flattened."""
    name = key if type(key) is str else None
    return stepped(context, view, value.__class__, name, value, True)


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

    @dispatch.chooser
    def call(self, record, args, kwargs):
        before, function = NOW[0], record.live()
        selection = None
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
                    # A plain replacement may forward this key to a different editor.
                    selection, key.selection = key.selection, None
            thing = object if value is ABSENT else value.__class__
        retained = self.kind == 'view'
        context, view = selection or stepped(before, function, thing, name, value, retained)
        if context is before and view is None:
            return record.original(*args, **kwargs)
        target = record.original
        if view is not None:
            target, retained = drawer(function, view)
            if dispatch.trace_target is not None:
                dispatch.trace_target(target)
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

def letters(context, start):
    """What the binding is told of the fonts of a view or block beside the layers of sizes and
    weights (`Context.fonts`, which it folds per font): family, level rule, place and the font
    properties given here. The layers from `start` on come into force here. A rule or
    stops stay in force further in, so the nearest one before `start` is told too. `place`:
    where the layers here put their own text on the stops."""
    # A style context is immutable. Resolve the family name against the live
    # atlas on every call, since a previously missing font may now be ready.
    cached = context.letters.get(start)
    if cached is not None:
        face, level, at, last = cached
        return found(face), level, at, last
    layers = context.layers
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
    level = level if callable(level) else None
    context.letters[start] = face, level, at, last
    return found(face), level, at, last


def loose(context, opens, start=-1):
    """A block opens or closes outside any view (the body of an immediate root, or the style above
    one): the text drawn there is ImGui's own, so its font is pushed for it in the binding
    (open_style_font), and the views called there begin with that font."""
    binding = sys.modules.get('meltygui_imgui')
    if binding is None:
        return
    if not getattr(binding, 'STYLE_LAYERS', False):
        raise RuntimeError('Relative styles require meltygui-imgui 2.0.22 or later.')
    if not opens:
        binding.close_style_font()
        return
    face, level, at, given = letters(context, start)
    baked(binding)
    layers = context.fonts
    if context.ink or context.marks:
        layers += (context.ink, context.fills[0], context.marks)
    binding.open_style_font(None, None, given['font_size'] is not None, given['weight'] is not None, face, level,
                            given['font'] is not None, at is None and given['level'] is not None, at, layers)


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

    class Capture(base):
        styles = None       # the Styles of its surface, held weakly and called to read it
        node = 0
        name = ''           # the view's name, for the style above it (DECORATED)
        portal = False      # a popup or a floating window
        context = ROOT      # what its body runs under
        told = None         # what the binding was last told for its runs: (context, tint)
        styled = False      # recording fills since the start of this run
        bare = True         # the binding was never told a style for it: a run under no style is the binding's own
        fonted = False      # the binding was told a font for its runs
        edged = None        # the margin the binding was last told for its runs
        items = None        # the margin of the items of its body, as its run began
        scrolling = False
        flowing = False     # the graph was told its drawing moved what it laid out
        seated = False      # its parent has seated it (Styles.seat)
        told_own = None     # those as the binding was last told them for its runs (`relook`)
        looking = None      # the look of the levels drawn now, in the run that is drawing
        looks_run = None    # the looks told in its last run, each as it was told: what moves with no body run
        running = False     # its body is running
        before = None       # the context in force as its run began
        trail = NO_TRAIL    # its margin, for the views and items in it
        perimeters = None   # measured layout, by written gap and group depth for this run
        spacing = NO_SIDES  # the margin as written of the items of its body
        opened = ()         # the blocks open in the run that is drawing, each with what it changed

        def begin_view(self, width, height, x, y, label):
            styles = self.styles()
            owner, node = styles.owner, self.node
            if styles.readers:
                styles.readers.pop(node, None)
            called = styles.contexts.get(node, ROOT)
            if hasattr(self, '_placed_axes'):
                self._placed_axes(styles.placed.get(node, 0))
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
            self.before = NOW[0]
            RUNNING.append((styles, self))
            if own is not None:
                context = context.enter(own.layer())
            look = context.effect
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
            if self.styled != styled or self.told != (context, tint):
                self.styled = styled
                self.told = context, tint
                if fills is not None:
                    if (above is not None and (context.ink or context.marks)
                            and not (above.context.ink or above.context.marks)):
                        styles.record_fills(above.node)
                    self.paint_layers(context)
                elif styled:
                    self.layers((), (), ())
                else:
                    self.layers(on=False)
                # Give the run a rule so the active layers apply, preserving the incoming delta.
                self.restyle(written if styled else None, tint, self.portal, None)
            # The margin: its own, of what `fold` makes of the layers and the view around it.
            spaces = context.spaces
            margin = items = None
            if spaces:
                around = above.trail if above is not None else NO_TRAIL
                if context.fixed_margin is not None:
                    self.trail = context.fixed_margin if around is NO_TRAIL else fold(spaces, around, NO_SIDES, space)
                    self.spacing = NO_SIDES
                else:
                    saved = styles.gaps.get(node, (NO_SIDES, 0))
                    gap, depth = (saved, 0) if len(saved) == 4 else saved
                    self.trail = _margin_at(above, spaces, gap, depth)
                    self.spacing = halves(owner.imgui)
                items = self.inner(context)
                margin = items if context.fixed_margin is not None else told(self.trail)
            elif self.trail is not NO_TRAIL:
                self.trail = NO_TRAIL
            # A rule can skip the view and still target a row in its scrolled content.
            scrolling = bool(spaces) and owner.graph.is_scrollable(node)
            if margin != self.edged or self.scrolling != scrolling:
                self.scrolling = scrolling
                self.remargin(margin, scrolling)
                self.edged = margin
            if scrolling:
                self.rescroll(*owner.graph.state(node).scroll_offset)
            if spaces and above is not None:
                self.surround(above)
            if lettered or self.fonted:
                face, level, at, _ = letters(context, start)
                if lettered:
                    baked(owner.imgui)
                # Sizes and weights are the context's layers, folded per font in the binding.
                self.refont(None, None, lettered, above, face, level, at, context.fonts if lettered else None)
                self.fonted = lettered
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
                getattr(self, '_body_margins', self.margins)(items)
                self.items = items
            if context.hierarchy:
                owner.imgui.core._show_hierarchy(self, True)

        def inner(self, context):
            """Resolve sibling spacing once for offsets, or by depth for live rules."""
            if context.fixed_margin is not None:
                return context.fixed_items
            return boxed(context.spaces, self.trail, self.spacing, self.styles().owner.imgui.forget_style)

        def paint_layers(self, context, running=False):
            if context.marks:
                self.layers(*context.fills, running=running, font_color=context.ink, decoration=context.marks)
            else:
                self.layers(*context.fills, running=running, font_color=context.ink)

        @property
        def foreground(self):
            """Preserve local overrides for drawing deferred until after a block closes."""
            marks = NOW[0].marks
            if marks and marks != self.context.marks:
                return partial(self.styles().owner.imgui.core._foreground, decoration=marks)

        def block(self, context, entered, other, opens):
            """A block opens or closes in the body that is running: the binding is told what
            `entered` gives, as `context` has it now."""
            owner = self.styles().owner
            if entered is None:
                return
            if opens and entered.rules:
                self.opened = [*self.opened, entered]
            paints = (entered.background is not None or entered.radius is not None
                      or entered.outline is not None or entered.font_color is not None or entered.decoration is not None)
            if opens and paints and not self.styled and self.node not in self.styles().painted:
                # A block can start styling midway through the first draw. Give it
                # the same ground as the next full capture.
                self.restyle(None, self.styles().backdrop(self.node), self.portal, None)
            if opens and (entered.font_color is not None or entered.decoration is not None):
                self.styles().record_fills(self.node)
            elif paints or entered.effect is not None:
                self.styles().painted.add(self.node)
            if paints or (entered.effect is not None and opens):
                fills = context.fills
                if fills is None:
                    self.layers((), (), (), running=True)
                else:
                    self.paint_layers(context, running=True)
            if entered.margin is not None:
                spaces = context.spaces
                if spaces and context.fixed_margin is None:
                    self.spacing = halves(owner.imgui)
                items = self.inner(context) if spaces else None
                if items != self.items:
                    self.margins(items)
                    self.items = items
            if entered.hierarchy is not None:
                owner.imgui.core._show_hierarchy(self, bool(context.hierarchy))
            if entered.lettered:
                if opens:
                    face, level, at, _ = letters(context, len(context.layers) - 1)
                    baked(owner.imgui)
                    self.fonts(None, None, True, face, level, context.fonts)
                    self.font_open(entered.font_size is not None, entered.weight is not None, entered.font is not None,
                                   at is None and entered.level is not None, at)
                else:
                    self.font_close()
                    face, level, _, _ = letters(context, len(context.layers))
                    on = context.lettered
                    self.fonts(None, None, on, face, level, context.fonts if on else None)
            # (Last: an effect that fails as it opens leaves a block that closes as any other.)
            if entered.effect is not None and context.effect is not self.looking:
                self.styles().tell_look(self, context.effect)

        def finish(self):
            if self.running:
                self.running = False
                if RUNNING and RUNNING[-1][1] is self:
                    RUNNING.pop()
                switch(self.before)
                self.before = None
                self.perimeters = None

        def end(self):
            # With a live widget the native end, and therefore the fill comparison,
            # waits until after end_view. A raised body skips end_view entirely.
            finished = not self.running
            self.finish()
            base.end(self)
            if finished and self.moved:
                self.styles().settle(self)

        def end_view(self, end_if_idle):
            ended = base.end_view(self, end_if_idle)
            self.finish()
            styles = self.styles()
            if self.looks_run is not None or self.node in styles.moving or self.node in styles.glass:
                styles.moved(self)
            if ended[3] is not None and self.moved:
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
    """What one surface (a RetainedGui) keeps of styles: the context each view was called under."""

    def __init__(self, owner):
        self.owner = owner
        self.kind = None            # the capture class of this surface's binding (`recorder`)
        self.contexts = {}          # view -> the Context it was last called under
        self.gaps = {}              # view -> written sides and group depth for a solo redraw
        self.placed = {}            # axes inset before the view was declared
        self.painted = set()        # views whose body opens a block that gives fills or effects: styled runs
        self.readers = {}           # view -> [(style, the layer it gave)] its body read from a live class
        self.lettered = {}          # view -> the font and epoch around its last call (`letter`)
        self.late = set()           # views whose body opened a block under a capture that takes no style
        self.edits = EDITS[0]
        SURFACES.add(self)
        # Effects (`ready`, `moved`, `move` below): the programs this surface linked, the views whose
        # effects move with no body run, and the views that read what is behind them.
        self.programs, self.next_trim, self.moving, self.glass, self.backdrops, self.demote = {}, 64, {}, {}, {}, set()
        self.rooted = False

    def ready(self, look):
        """Link each layout once per surface. Hot edits are swept after the finished packets land."""
        for program, _, _ in look.parts:
            if program.number not in self.programs:
                usage = (False, False, False)
                if self.owner.graphics:
                    gpu = self.owner._ensure_gpu()
                    usage = gpu.effect_program(program.number, program.source, program.uniforms)
                self.programs[program.number] = program, usage

    def trim(self):
        for number in self.owner.gpu.trim_effects():
            self.programs.pop(number)
        self.next_trim = len(self.programs) + 64

    def tell_look(self, scope, look):
        """The effects of the levels the running view draws from here on are `look` (None: none):
        those of a block that opened or closed in its body."""
        if look is scope.context.effect:
            scope.looks(own=True)
        elif look is None:
            scope.looks(None)
        else:
            # Told once in a run: a block that opens again (one around each of many fills) hands the
            # binding the telling it has, which it knows by that object.
            for one, told in scope.looks_run or ():
                if one is look:
                    break
            else:
                self.ready(look)
                told = look.told()
                if scope.looks_run is None:
                    scope.looks_run = []
                scope.looks_run.append((look, told))
            scope.looks(told)
        scope.looking = look

    def unglass(self, node):
        """A capture left the surface or stopped sampling its surroundings."""
        self.moving.pop(node, None)
        for boundary in self.glass.pop(node, ()):
            self.backdrops[boundary] -= 1
            if not self.backdrops[boundary]:
                del self.backdrops[boundary]
                self.demote.discard(boundary)

    def moved(self, scope):
        """A backdrop reader and its ancestors must share the pass up to a root or portal.
        Keep the path so a retired reader can release it after the graph dropped the node."""
        node = scope.node
        timed = pointed = behind = dynamic = False
        for look, _ in scope.looks_run or ():
            dynamic = dynamic or look.ruled or look.reaches
            for program, _, _ in look.parts:
                clock, pointer, backdrop = self.programs[program.number][1]
                timed |= clock
                pointed |= pointer
                behind |= backdrop
        if behind and node not in self.glass:
            graph = self.owner.graph
            path = self.glass[node] = []
            boundary = node
            while not graph.is_portal(boundary):
                parent = graph.parent(boundary)
                if not parent:
                    break
                path.append(boundary)
                if boundary not in self.backdrops:
                    self.demote.add(boundary)
                self.backdrops[boundary] = self.backdrops.get(boundary, 0) + 1
                boundary = parent
        elif not behind and node in self.glass:
            self.unglass(node)
        if timed or pointed or dynamic:
            self.moving[node] = scope, timed, pointed
        else:
            self.moving.pop(node, None)

    def move(self):
        """Once a frame, before its views run (`refresh`): what an effect reads that no body runs
        for. A reach that is a rule and answers another one runs the view, since it sizes what is
        drawn. A value that is a rule is asked again (the binding's `retone`), and its rows are
        handed to the raster when one moved; a body that reads `mouse` is given the pointer in its
        view; one that reads `time` is drawn again in every frame. Each of those replays the pass
        that holds the view and asks for the next frame, and no view body runs."""
        owner = self.owner
        gpu, pointer = owner.gpu, None
        for node, (scope, timed, pointed) in tuple(self.moving.items()):
            if gpu is None or owner.captures.get(node) is not scope:
                del self.moving[node]
                continue
            again = timed
            ruled = False
            for look, told in scope.looks_run or ():
                if look.reaches and look.told() != told:
                    owner.graph.invalidate_node(node)
                    break
                ruled = ruled or look.ruled
            else:
                if pointed:
                    if pointer is None:
                        pointer = owner.imgui.get_io().mouse_pos
                    x, y = owner._position(node)
                    again = gpu.pointer(node, pointer[0] - owner.origin[0] - x, pointer[1] - owner.origin[1] - y) or again
                rows = scope.retone() if ruled else None
                if rows is not None:
                    gpu.effect_rows(node, rows)
                if again or rows is not None:
                    owner.graph.request_composition(node)
                    if owner.request_frame:
                        owner.request_frame()

    @property
    def blocks(self):
        """Whether a view's tint is asked of its capture (RetainedGui._background)."""
        return SEEN[0]

    def capture(self, node, spacing=None):
        """The recorder of one view: the binding's own until the process has made a style, so an
        app without one runs the code it always did."""
        owner = self.owner
        if not SEEN[0]:
            scope = owner.imgui.DrawCapture(f'gui-capture-{id(owner)}-{node}')
        else:
            if self.kind is None:
                if not getattr(owner.imgui, 'STYLE_LAYERS', False):
                    raise RuntimeError('Relative styles require meltygui-imgui 2.0.22 or later.')
                self.kind = recorder(owner.imgui.DrawCapture)
                from meltygui import hdr_color
                owner.imgui.set_style_curve(*hdr_color._curve_params())
            scope = self.kind(f'gui-capture-{id(owner)}-{node}')
            scope.styles = weakref.ref(self)
            scope.node = node
            scope.name = _renderer_name(owner.records[node][2])
            scope.portal = bool(owner.graph.is_portal(node))
        # Python can be hot-reloaded while an earlier native binding stays mapped.
        if hasattr(scope, '_scope_margins'):
            if spacing is None:
                scope._scope_margins()
            else:
                scope._scope_margins(spacing)
        around = self.lettered.get(node, 0) & FONT
        if around:
            baked(owner.imgui)
            scope.around(around)
        return scope

    def call(self, node, around):
        """A view is called (RetainedGui's wrapper): the context in force is its own from here on.
        Return whether it was drawn under another context or font. The caller schedules the redraw."""
        context, owner = NOW[0], self.owner
        again = False
        if self.contexts.get(node, ROOT) is not context:
            if context is ROOT:
                del self.contexts[node]
            else:
                self.contexts[node] = context
            scope = owner.captures.get(node)
            if scope is not None and scope.__class__ is not self.kind:
                self.retake(node)
            again = True
        if context.spaces and context.fixed_margin is None:
            depth = getattr(owner.imgui.core, '_margin_depth', None)
            gap = halves(owner.imgui), depth() if depth else 0
            if self.gaps.get(node) != gap:
                self.gaps[node] = gap
                again = True
        if self.lettered.get(node) != around and self.letter(node, around):
            again = True
        return again

    def retake(self, node):
        """A view whose capture was made before the process had a style gets one that takes a style."""
        owner = self.owner
        owner.executor.forget_capture(node)
        old = owner.captures.pop(node)
        spacing = old._caller_spacing() if hasattr(old, '_caller_spacing') else None
        old.close()
        owner.captures[node] = self.capture(node, spacing)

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

    def enter(self, context=ROOT):
        """Begin with the caller's styles, then apply any immediate root decorator."""
        root = self.owner.imgui_input.root
        own = DECORATED.get(root)
        if own is None and context is ROOT:
            return False
        if own is not None:
            given = own.layer()
            context = context.enter(given)
        switch(context)
        if own is not None and given.rules:
            recheck(given)
        # An immediate root starts on a fresh ImGui stack. All inherited layers open here.
        if root and (context.lettered or context.ink or context.marks):
            loose(context, True, start=0)
            self.rooted = True
        return True

    def leave(self):
        if self.rooted:
            loose(ROOT, False)
            self.rooted = False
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
            if user in inside:
                owner.invalidate_node(user)
            elif user != node and user not in owner.stack and user in owner.records:
                owner.wake_next(user)

    def record_fills(self, node):
        """A foreground rule can start after its background was drawn. Record earlier fills
        on the next run, including those behind transparent ancestors."""
        owner = self.owner
        while node and node not in self.painted:
            scope = owner.captures.get(node)
            if scope is None:
                break
            self.painted.add(node)
            if scope.__class__ is not self.kind:
                self.late.add(node)
            elif not scope.styled:
                owner.wake_next(node)
            elif scope.context.ink or scope.context.marks:
                break
            node = owner.graph.parent(node)

    def backdrop(self, node):
        """A view's own opaque background as its code wrote it (its `tint`), or None: its first level."""
        owner = self.owner
        state = owner.states.get(node)
        call = owner.invocations.get(node)
        tint = call[1].get('tint') if call is not None else None
        if state is not None:
            tint = state._peek('tint', tint)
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
        self.readers.pop(node, None)
        self.lettered.pop(node, None)
        self.contexts.pop(node, None)
        self.gaps.pop(node, None)
        self.placed.pop(node, None)

    def release(self):
        """The surface is closed: nothing of it is kept."""
        SURFACES.discard(self)
        for kept_ in (self.contexts, self.gaps, self.placed, self.readers, self.lettered, self.late, self.programs, self.moving,
                      self.glass, self.backdrops, self.demote):
            kept_.clear()
        self.owner = None
