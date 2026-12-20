"""An inclusive span of steps, chosen by dragging across the whole extent.

    changed, state.span = draw_span(state.span, extent=(0, 2999), width=600.0, height=40.0)

Drag outside the band (or anywhere while it holds everything) to draw a new one, inside it to slide it, at an edge to move that edge (an
edge can be dragged past the other one). A double click selects the whole extent. Transparent, so it
can lie over an overview plot (plot_view.py) that uses the same axis (scrub_view.py `column`).
"""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.scrub_view import step_at
from meltygui.view.common.value_view import SLATE, box_row, look

TINT = SLATE
GRAB = 6.0                      # pixels from an edge that take that edge
SHADE = (0.0, 0.0, 0.0, 0.45)   # over the steps outside the span
EDGE = 2.0                      # width of an edge line
BAND = 0.18                     # alpha of the selection colour inside the span


class Grip:
    """What the press took: 'lo', 'hi', 'move' or 'new', the step it was at and the span then."""

    def __init__(self):
        self.mode = None
        self.anchor = 0
        self.start = (0, 0)


def edges(span, extent, width):
    """x of the left edge of lo's bin and the right edge of hi's."""
    first, last = extent
    bin = width / (last - first + 1)
    return (span[0] - first) * bin, (span[1] - first + 1) * bin


def fit(span, extent):
    """The span inside the extent with lo <= hi."""
    first, last = extent
    lo, hi = sorted(span)
    return max(first, min(lo, last)), max(first, min(hi, last))


@gui(cursor=mouse_cursor.HAND, height=None, no_save=('grip',))
def draw_span(input_value: tuple, grip: Grip, extent=(0, 0), width=0.0, height=0.0, canvas=None, event=None):
    """Pick an inclusive (lo, hi) inside extent=(first, last). Returns (changed, span)."""
    first, last = extent
    down, drag, double = event.left_mouse_down(), event.left_mouse_drag(), event.left_mouse_double_clicked()
    if first > last:
        event.reach(0.0, 0.0, 0.0, 0.0)
        return False, input_value
    if canvas.height is None:
        height = min(height, box_row())
    imgui.dummy(width, height)
    span = fit(input_value if input_value is not None else extent, extent)
    new = span
    step = step_at(event.x, first, last, width)
    if double:
        new, grip.mode = (first, last), None
    elif down:
        left, right = edges(span, extent, width)
        grip.mode = ('lo' if abs(event.x - left) <= GRAB else 'hi' if abs(event.x - right) <= GRAB
                     else 'move' if left < event.x < right and span != (first, last) else 'new')
        grip.anchor, grip.start = step, span
        if grip.mode == 'new':
            new = (step, step)
    elif drag and grip.mode:
        lo, hi = grip.start
        if grip.mode == 'lo':
            new = fit((step, hi), extent)
        elif grip.mode == 'hi':
            new = fit((lo, step), extent)
        elif grip.mode == 'new':
            new = fit((grip.anchor, step), extent)
        else:
            shift = min(last - hi, max(first - lo, step - grip.anchor))
            new = (lo + shift, hi + shift)

    table = look(TINT)
    ink = imgui.get_window_draw_list()
    left, right = edges(new, extent, width)
    ink.push_clip_rect(0.0, 0.0, width, height, True)
    ink.add_rect_filled(0.0, 0.0, left, height, SHADE)
    ink.add_rect_filled(right, 0.0, width, height, SHADE)
    ink.add_rect_filled(left, 0.0, right, height, (*table.select[:3], BAND))
    ink.add_line(left, 0.0, left, height, table.text, EDGE)
    ink.add_line(right, 0.0, right, height, table.text, EDGE)
    ink.pop_clip_rect()
    if input_value is not None and new == tuple(input_value):
        return False, input_value
    changed = new != span or input_value is None and (down or double)
    return changed, (new if changed else input_value)
