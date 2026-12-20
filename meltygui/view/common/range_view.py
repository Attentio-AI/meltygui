"""An overlay that picks a span of steps from a history, drawn over a curve view's box.

    changed, span = draw_range(span, limits=(0, n - 1))     # inclusive integer (lo, hi) steps

Call it right after the curves, over the same box. It only dims what the span leaves out and
draws the window's two edges. All gestures are the left button, measured from the press, so a
drag is reversible until release (drag past a limit and back):

- drag within EDGE pixels of an edge moves that edge (they may cross)
- drag inside a window narrower than `limits` moves it, keeping its length
- any other drag sweeps a new span from the press to the pointer, also one that begins as the
  second press of a double click
- a double click without a drag is the whole `limits`; a single click changes nothing
- wheel zooms around the pointer step, up narrows

Steps and x map with `series_view.place` and `step_at`. None, a reversed pair, floats and steps
outside `limits` are normalized (`fit`); None is the whole `limits`. Right drags stay the window's.
The pointer is one HAND everywhere: `@gui(cursor=)` is per view, not per region. The levers are
the constants below.
"""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.series_view import place, step_at
from meltygui.view.common.value_view import SLATE, look

EDGE = 6.                        # pixels around an edge that grab it
HANDLE = 2.                      # width of an edge line
DIM = (.02, .025, .03, .6)       # what the span leaves out
LIT = .015                       # alpha of the light inside the window: on a dark plot dimming alone hardly shows
ZOOM = .8                        # the share of the window one wheel step keeps


def fit(span, limits):
    """`span` as an ordered pair of ints inside `limits`; the whole of them for None or garbage."""
    try:
        lo, hi = sorted(int(round(step)) for step in limits)
    except (TypeError, ValueError, OverflowError):
        lo = hi = 0
    try:
        a, b = sorted(int(round(step)) for step in span)
    except (TypeError, ValueError, OverflowError):
        return lo, hi
    return min(max(a, lo), hi), min(max(b, lo), hi)


def slide(lo, size, limits):
    """The window of `size` steps starting near `lo`, kept inside `limits`."""
    low, high = limits
    lo = min(max(lo, low), high - size + 1)
    return lo, lo + size - 1


def zoom(span, limits, turns, at):
    """`span` after `turns` wheel steps around step `at`: it keeps its place under the pointer."""
    lo, hi = span
    size = hi - lo + 1
    new = max(1, round(size * ZOOM ** turns))
    if new == size:
        new = max(1, size - 1) if turns > 0 else size + 1
    new = min(new, limits[1] - limits[0] + 1)
    share = (at - lo) / (hi - lo) if hi > lo else .5
    return slide(round(at - share * (new - 1)), new, limits)


@gui(cursor=mouse_cursor.HAND, no_save=('grab',))
def draw_range(input_value: object = None, limits=(0, 0), grab=None, width=0., height=0., draw_state=None,
               event=None):
    """The span `(lo, hi)` of `limits`, edited by dragging over the box. Returns (changed, (lo, hi))."""
    limits = fit(limits, limits)
    lo, hi = span = fit(input_value, limits)
    left, right = limits
    reach = right - left
    turns = event.mouse_wheel()
    event.is_hovered()
    event.mouse_moved()                 # so `event.x` is the pointer at a wheel turn: the wheel alone does not tell it
    start = grab
    if event.left_mouse_down():
        # What the press grabs: an edge, the window (when it is not the whole), or else a new span.
        x = event.x
        a, b = place(lo, limits, width), place(hi, limits, width)
        if min(abs(x - a), abs(x - b)) <= EDGE:
            mode = 'lo' if abs(x - a) <= abs(x - b) else 'hi'
        elif a < x < b and span != limits:
            mode = 'move'
        else:
            mode = 'sweep'
        grab = (mode, x, lo, hi, event.left_mouse_double_clicked())
    if grab:
        mode, x, lo0, hi0, double = grab
        if event.left_mouse_drag() and width > 0 and reach:
            moved = round(event.total_dx / width * reach)
            if mode == 'move':
                span = slide(lo0 + moved, hi0 - lo0 + 1, limits)
            elif mode == 'sweep':
                span = fit((step_at(x, limits, width), step_at(x + event.total_dx, limits, width)), limits)
            else:
                fixed, held = (hi0, lo0) if mode == 'lo' else (lo0, hi0)
                span = fit((fixed, held + moved), limits)
        if event.left_mouse_clicked():          # released without a drag: a double click is the whole
            span = limits if double else (lo0, hi0)
    if turns:
        span = zoom(span, limits, turns, step_at(event.x, limits, width))
    if event.left_mouse_up():
        grab = None
    if grab is not start:
        draw_state.grab = grab

    event.reach(0., 0., width, height)
    if not reach:                       # no history yet: nothing to pick from
        return span != fit(input_value, limits), span
    colors = look(SLATE)
    a, b = place(span[0], limits, width), place(span[1], limits, width)
    draw = imgui.get_window_draw_list()
    if span != limits:
        draw.add_rect_filled(0., 0., a, height, DIM)
        draw.add_rect_filled(b, 0., width, height, DIM)
        draw.add_rect_filled(a, 0., b, height, (*colors.caret[:3], LIT))
    for x in (a, b):
        x = min(max(x - HANDLE / 2, 0.), width - HANDLE)
        draw.add_rect_filled(x, 0., x + HANDLE, height, colors.caret)
    return span != fit(input_value, limits), span
