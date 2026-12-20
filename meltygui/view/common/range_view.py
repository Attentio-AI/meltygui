"""An interval slider over steps 0..count-1, drawn translucent so a plot underneath stays visible.

    changed, span = draw_range(span, count=n)       # span: inclusive (lo, hi), None is the whole

Left button: drag the track to sweep a new interval, drag inside the band to move it, drag near an
edge to move that edge (past the other edge the roles swap), double-click for the whole. A plain
click does nothing. Stack it on a plot with the same `left`, `top`, `width` and `height`.
"""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import SLATE, look

GRAB = 6.0                      # pixels either side of a band edge that grab it
SLOP = 3.0                      # pixels a press must travel before a sweep starts
SHADE = 0.55                    # opacity of the shade outside the band
EDGE = 1.0                      # width of the band edges
LABEL = 3.0                     # gap between a label and the edge it sits at


class Drag:
    def __init__(self):
        self.mode = None            # 'sweep', 'move', 'lo', 'hi' or None between drags
        self.start = (0, 0)         # the span at the press
        self.fixed = 0              # the step a sweep or an edge drag keeps


def clamp(span, last):
    lo, hi = (int(v) for v in span) if span is not None else (0, last)
    lo = min(max(lo, 0), last)
    return lo, min(max(hi, lo), last)


@gui(cursor=mouse_cursor.RESIZE_EW, no_save=('drag',))
def draw_range(input_value: object, drag: Drag, count=0, width=0.0, height=0.0, event=None):
    """Return (changed, (lo, hi)) with 0 <= lo <= hi <= count - 1. Needs `count` steps."""
    down, moving = event.left_mouse_down(), event.left_mouse_drag()
    released, double, hot = event.left_mouse_up(), event.left_mouse_double_clicked(), event.is_hovered()
    if count < 1:
        return False, input_value
    imgui.dummy(width, height)
    last, scale = count - 1, width / count
    span = lo, hi = clamp(input_value, last)
    step = lambda x: min(max(int(x / scale), 0), last)
    left, right = lo * scale, (hi + 1) * scale

    if double:
        drag.mode, span = None, (0, last)
    elif down:
        x = event.x
        near_lo, near_hi = abs(x - left) <= GRAB, abs(x - right) <= GRAB
        drag.start, drag.fixed = span, step(x)
        if near_lo or near_hi:
            nearer_hi = abs(x - right) < abs(x - left) if near_lo and near_hi else near_hi
            drag.mode, drag.fixed = ('hi', lo) if nearer_hi else ('lo', hi)
        else:
            drag.mode = 'move' if left < x < right and span != (0, last) else 'sweep'
    elif moving and drag.mode:
        x, shift = event.x, round(event.total_dx / scale)
        if drag.mode == 'move':
            first, last_ = drag.start
            shift = min(max(shift, -first), last - last_)
            span = first + shift, last_ + shift
        elif drag.mode != 'sweep' or abs(event.total_dx) >= SLOP or span != drag.start:
            span = tuple(sorted((drag.fixed, step(x))))
    if released:
        drag.mode = None

    draw = imgui.get_window_draw_list()
    table = look(SLATE)
    lo, hi = span
    left, right = lo * scale, (hi + 1) * scale
    shade = (*table.field[:3], SHADE)
    draw.add_rect_filled(0.0, 0.0, left, height, shade)
    draw.add_rect_filled(right, 0.0, width, height, shade)
    edge = (*table.caret[:3], 1.0 if hot or drag.mode else 0.7)
    for x in (left, right):
        x = min(max(x, EDGE / 2), width - EDGE / 2)
        draw.add_line(x, 0.0, x, height, edge, EDGE)
    low, high = imgui.core._box_text(str(lo)), imgui.core._box_text(str(hi))
    at = lambda x, w: min(max(x, 0.0), max(width - w, 0.0))
    draw.push_clip_rect(0.0, 0.0, width, height, True)
    if at(left + LABEL, low.x) + low.x + 2 * LABEL <= at(right - LABEL - high.x, high.x):
        draw.add_text(at(left + LABEL, low.x), LABEL, table.text, str(lo))
        draw.add_text(at(right - LABEL - high.x, high.x), LABEL, table.text, str(hi))
    else:
        both = f'{lo}-{hi}' if lo != hi else str(lo)
        size = imgui.core._box_text(both).x
        draw.add_text(at((left + right - size) / 2, size), LABEL, table.text, both)
    draw.pop_clip_rect()

    if span == clamp(input_value, last):
        return False, input_value
    return True, span
