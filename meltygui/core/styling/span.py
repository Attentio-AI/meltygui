"""`style(width=, height=)`: a view's size, found from the span it would have had (trial F9).

    style(width=0, height=0)                         # both requests as they are, also across a resize
    style(width=12, height=-4)                       # signed offsets from the unstyled span
    style(width=1e8, height=None)                    # fill across, wrap down
    style(width=lambda parent, delta: parent + delta, height=lambda: None)
    style(width=[12, 0])                             # stops: the view called here, then the views it calls

Per axis, as the view is declared (RetainedGui's wrapper, `RetainedGui._span`):
1. The span: the finite extent the view's own request (the call's, else the definition's) gets in
   this layout (`span_of`). A number is itself, fill is the parent's room from the view's origin,
   wrap is what its content measured.
2. The style (`resolve`): a number is added to that span, None wraps, a number from FILL_FROM up
   fills, and a rule answers one of the three. A rule's `parent` is the parent's span as resolved
   and `delta` the view's span less the parent's, both as they entered: before a style of their own.
3. Wrap and fill go on through the ordinary sizing, and pixels are a size on the call.

Nothing is kept from one declaration to the next: the span is found anew each time, so a styled
size is never the base of the next one, and a view that fills still follows its parent.

Levers: `layer` (what a nested style does to the one around it), `resolve` (the meaning of an
offset and of a rule's answer), `MOST` (the largest styled size). Where a wrapping axis takes its
offset: executor.rs (`wrap_offset_width`, `wrap_offset_height`).
"""
import math
import weakref
from inspect import Parameter, signature

from meltygui.core.rendering.gui_size import FILL, FILL_FROM

# The keywords, and the properties of a row, that are a size.
SPANS = ('width', 'height')
# What a style gives an axis is (base, offset): the request it starts from, then pixels added.
# KEEP is the view's own request, WRAPS an explicit None (a row holds None for "not given"),
# FILLS a number from FILL_FROM up; any other base is a rule.
KEEP, WRAPS, FILLS = 'keep', 'wrap', 'fill'
MOST = 8192.            # the largest a view can be: a styled size stops here instead of raising
# 1 once a style gave a size, anywhere: until then a view call asks nothing (RetainedGui's wrapper).
LIVE = [0]
# rule -> the arguments it names, in its order.
ARGUMENTS = weakref.WeakKeyDictionary()


class Stops(tuple):
    """One (base, offset) per level of views: the first for the view called under the style, the
    next for the views that one calls, and so on. The last repeats."""
    __slots__ = ()

    def rest(self):
        return self if len(self) == 1 else TAILS.get(self) or TAILS.setdefault(self, Stops(self[1:]))


TAILS = {}


def read(name, value, keep=lambda rule: rule):
    """What `style(width=value)` gives the axis. `keep`: the one function kept for a rule
    (relative_style.py: `kept`), so a lambda written in a body is the same row in every run."""
    if type(value) is list:
        if not value:
            raise TypeError(f'style({name}=[]) needs at least one stop')
        return Stops(_one(name, stop, keep) for stop in value)
    return _one(name, value, keep)


def _one(name, value, keep):
    if value is None:
        return WRAPS, 0.
    if callable(value):
        arguments(value)
        return keep(value), 0.
    if type(value) in (int, float) and math.isfinite(value):
        return (FILLS, 0.) if value >= FILL_FROM else (KEEP, float(value))
    raise TypeError(f'style({name}=...) takes pixels to add, None to wrap, a number from 1e6 up to fill, '
                    f'a rule of parent and delta, or a list of these, not {value!r}')


def arguments(rule):
    """The arguments a size rule names, of `parent` and `delta`, in its order."""
    names = ARGUMENTS.get(rule)
    if names is None:
        names = tuple(p.name for p in signature(rule).parameters.values() if p.default is Parameter.empty)
        for given in names:
            if given not in ('parent', 'delta'):
                raise TypeError(f'a size rule takes parent and delta, not {given!r}')
        ARGUMENTS[rule] = names
    return names


def layer(outer, inner):
    """An inner style over the one around it, for one call: offsets add, and a request (wrap, fill,
    a rule) replaces the one around it and starts its offset at zero. So fill then -12 is the fill
    span less 12, and wrap then +12 is the content and 12 more. Stops are taken whole."""
    if outer is None or inner is None:
        return inner if outer is None else outer
    if type(inner) is Stops or type(outer) is Stops:
        return inner
    base, offset = inner
    return (outer[0], outer[1] + offset) if base is KEEP else inner


def step(given):
    """(what a style gives the view called under it, what that view hands the views it calls)."""
    if type(given) is Stops:
        return given[0], given.rest()
    return given, None


def fills(request):
    return request is not None and request >= FILL_FROM


def span_of(request, room, measured):
    """The finite extent a request gets. `room`: from the view's origin to the parent's far edge,
    None where the parent has no span of its own there (it wraps: a fill wraps too). `measured`:
    what the content measured in its last run, None before the first. None: only the content
    can say, and it has not been measured."""
    if request is None or (room is None and request >= FILL_FROM):
        return measured if room is None or measured is None else min(measured, room)
    return room if request >= FILL_FROM else float(request)


class Seen:
    """One axis of a styled view, as it was resolved: what a review reads (RetainedGui.spans).
    `asked` the view's own request, `span` the extent that request gets here, `parent` and
    `entering` the parent's span as resolved and before its own style, `delta` and `answer` what a
    rule was given and what it said (`skipped`: why it was not asked), `request` what went on to
    the ordinary sizing (pixels, None or FILL), `pad` the pixels added to a wrapping axis's
    measure, `limit` the first thing that held the result back (the wrapper writes it)."""
    __slots__ = ('asked', 'span', 'parent', 'entering', 'delta', 'answer', 'skipped', 'request', 'pad', 'limit')

    def __repr__(self):
        return 'Seen(' + ', '.join(f'{name}={getattr(self, name)!r}' for name in self.__slots__) + ')'


def resolve(given, asked, room, entering_room, measured, parent, entering):
    """One axis: `given` (base, offset) over the request `asked`. Returns a Seen whose `request`
    is the size to declare and `pad` what a wrapping axis adds to its measure."""
    base, offset = given
    seen = Seen()
    seen.asked, seen.parent, seen.entering = asked, parent, entering
    seen.span = span_of(asked, room, measured)
    seen.delta = seen.answer = seen.skipped = seen.limit = None
    request, pad = asked, 0.
    if base is WRAPS:
        request = None
    elif base is FILLS:
        request = FILL
    elif base is not KEEP:
        names = arguments(base)
        if names and parent is None:
            # The open case: nothing bounds the parent here. The request stands, as the wrap fallback does.
            seen.skipped = 'the parent has no span of its own on this axis'
        else:
            relative = 'delta' in names
            if relative:
                # As it entered: the parent before its own style. A wrap not measured yet enters at its room.
                known = span_of(asked, entering_room, measured)
                if known is None:
                    known = entering_room if entering_room is not None else 0.
                seen.delta = known - entering
            answer = seen.answer = base(*[parent if name == 'parent' else seen.delta for name in names])
            if answer is None:
                request = None
            elif type(answer) not in (int, float) or math.isnan(answer):
                raise TypeError(f'a size rule answers pixels, None to wrap or 1e8 to fill, not {answer!r}')
            elif answer >= FILL_FROM:
                request = FILL
            elif relative and (asked is None or (room is None and asked >= FILL_FROM)):
                # The view's own size is its content's, measured as it runs: the answer is kept as its
                # distance from what entered, and added to this run's measure (no frame late for
                # `parent + delta`, whatever the content does).
                pad = answer - known
            else:
                request = float(answer)
    if offset or pad:
        if request is None or (room is None and request >= FILL_FROM):
            pad += offset           # a wrapping axis: added to what it measures
        elif request >= FILL_FROM:
            request = room + offset     # found again from the room at every declaration: it follows the parent
        else:
            request += offset
    if request is not None and request < FILL_FROM:
        if request > MOST:
            request, seen.limit = MOST, f'the largest view is {MOST:g} px'
        elif request < 0.:
            request, seen.limit = 0., 'no size is below 0 px'
    seen.request, seen.pad = request, pad
    return seen
