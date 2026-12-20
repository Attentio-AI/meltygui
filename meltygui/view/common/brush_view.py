"""The whole history of the curves, with the inclusive interval to look at marked on it.

    _, state.span = draw_brush(state.span, series=chosen)

Drag across the curves to mark a new interval, drag inside it to move it, drag its edge to
widen or narrow it. The marks above the curves are the biggest jumps of any curve
(`marks_view.events`): a press on one narrows the interval around it. A double click or
**All** returns to the whole. Levers: `EDGE` grab reach, `ZOOM` share a mark narrows to,
`SHADE` outside the interval, `RIM` its edges (brighter than white).
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.button_view import draw_button
from meltygui.view.common.lines_view import draw_lines, place, step_at, whole
from meltygui.view.common.marks_view import HEIGHT, draw_marks, events
from meltygui.view.common.ruler_view import TICK, draw_ruler
from meltygui.view.common.value_view import PAD

EDGE = 6.0                      # pixels from an edge of the interval that grab the edge
ZOOM = 20                       # a mark pressed on the whole narrows to 1 / ZOOM of it
LEAST = 8                       # and to at least this many steps
GAP = 6.0                       # between the curves and All
SHADE = (0.0, 0.0, 0.0, 0.65)   # over the steps outside the interval
RIM = (1.4, 1.4, 1.4, 1.0)      # the interval's edges
ALL = 'All'


@gui(listen=())
def shade(input_value=None, full=None, width=0.0, height=0.0):
    """Dims what lies outside the interval `input_value` of `full`."""
    lo, hi = input_value
    left, right = place(lo, full, width), place(hi, full, width)
    ink = imgui.get_window_draw_list()
    ink.add_rect_filled(0.0, 0.0, left, height, SHADE)
    ink.add_rect_filled(right, 0.0, width, height, SHADE)
    ink.add_line(left, 0.0, left, height, RIM, 1.5)
    ink.add_line(right, 0.0, right, height, RIM, 1.5)


def keep(lo, hi, full):
    """(lo, hi) slid inside `full`, its length kept where it fits."""
    length = min(hi - lo, full[1] - full[0])
    lo = min(max(lo, full[0]), full[1] - length)
    return lo, lo + length


@gui(no_save=('grab', 'found'))
def draw_brush(input_value: tuple = None, series=None, width=0.0, height=0.0, event=None, draw_state=None,
               grab=None, found=None, mark=None):
    """Returns (changed, (lo, hi)): the interval a drag, a mark or All left."""
    pressed = event.left_mouse_down()
    dragged = event.left_mouse_drag()
    released = event.left_mouse_up()
    series = series or {}
    full = whole(series)
    button = imgui.core._box_text(ALL).x + 2.0 * PAD
    across = max(width - button - GAP, 1.0)
    ruler = TICK + imgui.core._box_text().y
    tall = max(height - HEIGHT - ruler, 1.0)
    event.reach(0.0, HEIGHT, across, HEIGHT + tall)
    if full is None:
        draw_lines(series, name='lines', left=0.0, top=HEIGHT, width=across, height=tall)
        return False, input_value
    before = lo, hi = keep(*(input_value or full), full)
    if pressed:
        at = step_at(event.x, full, across)
        x = event.x
        if event.clicks == 2:
            lo, hi = full
            grab = None
        elif abs(x - place(lo, full, across)) <= EDGE:
            grab = ('edge', hi)
        elif abs(x - place(hi, full, across)) <= EDGE:
            grab = ('edge', lo)
        elif (lo, hi) != full and place(lo, full, across) < x < place(hi, full, across):
            grab = ('move', at - lo)
        else:
            grab = ('edge', at)
            lo = hi = at
        draw_state.grab = grab
    elif dragged and grab:
        at = step_at(event.x, full, across)
        kind, anchor = grab
        if kind == 'edge':
            lo, hi = min(anchor, at), max(anchor, at)
        else:
            lo, hi = keep(at - anchor, at - anchor + hi - lo, full)
    if released and grab:
        draw_state.grab = None
    key = tuple(map(id, series.values()))
    if found is None or found[0] != key:
        found = draw_state.found = (key, events(series))
    chosen = mark if mark is not None and lo <= mark <= hi and (lo, hi) != full else None
    picked, step = draw_marks(chosen, name='marks', steps=found[1], span=full, left=0.0, top=0.0,
                              width=across, height=HEIGHT)
    if picked:
        draw_state.mark = step
        length = hi - lo if (lo, hi) != full else max((full[1] - full[0]) // ZOOM, LEAST)
        lo, hi = keep(step - length // 2, step - length // 2 + length, full)
    draw_lines(series, name='lines', span=full, left=0.0, top=HEIGHT, width=across, height=tall)
    if (lo, hi) != full:
        shade((lo, hi), name='shade', full=full, left=0.0, top=HEIGHT, width=across, height=tall)
    draw_ruler(full, name='ruler', left=0.0, top=HEIGHT + tall, width=across, height=ruler)
    if draw_button(ALL, name='all', left=across + GAP, top=HEIGHT, width=button, height=None)[0]:
        lo, hi = full
    if (lo, hi) == before:
        return False, input_value
    return True, (int(lo), int(hi))
