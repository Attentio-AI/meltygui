"""A brush over the whole history of some series: an inclusive interval of steps, edited by hand.

    _, span = draw_brush(span, series=chosen)       # span: (first, last) zero-based steps, None for all

- Drag across the curves to sweep out a new interval. Drag inside the band to move it, its edges to resize.
- A click outside the band centres it there. A double click goes to the whole history, and again back.

The curves are `draw_lines` and the ruler `draw_axis` over every step, so step i is the cell
`[i * width / n, (i + 1) * width / n)` of all three. The band covers its first cell to its last.
Returns `(changed, (first, last))`. A list span is edited in place.
"""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.hdr_color import white
from meltygui.view.common.axis_view import draw_axis
from meltygui.view.common.lines_view import draw_lines
from meltygui.view.common.value_view import row

# Levers: pixels, then colours (extended sRGB, the edge above white).
GRIP = 6.0                      # how far an edge handle reaches to each side of the edge
SWEEP = 3.0                     # how far a drag goes before it sweeps out a new interval
EDGE_WIDTH = 1.5
VEIL = (0.0, 0.0, 0.0, 0.8)     # over the steps outside the band
EDGE = (*white(1.6), 0.9)
BACKGROUND = (0.05, 0.06, 0.08, 1.0)


def length(series):
    """The number of steps: the longest series."""
    if not isinstance(series, dict):
        return 0
    return max((len(v) for v in series.values() if hasattr(v, '__len__')), default=0)


def ordered(span, n):
    """`span` as an ordered (first, last) inside 0..n-1. None or anything unreadable is the whole."""
    try:
        first, last = sorted(int(s) for s in span)
    except (TypeError, ValueError, OverflowError):
        return 0, n - 1
    return min(max(first, 0), n - 1), min(max(last, 0), n - 1)


class Grip:
    """What a handle remembers of its drag. The handle moves with the drag, so the pointer is
    measured from the brush: `seen` is the handle's left there when the input was routed (its
    previous run's), `start` the step and pointer at the press."""
    def __init__(self):
        self.seen = None
        self.start = None


@gui(cursor=mouse_cursor.RESIZE_EW, no_save=('grip',))
def edge(input_value: int, grip: Grip, scale=1.0, low=0, high=0, origin=0.0, event=None):
    """A handle on one end of the band: dragging it moves that step within low..high.
    `origin` is the handle's left in the brush."""
    pressed = event.left_mouse_down()
    dragged = event.left_mouse_drag()
    pointer = (origin if grip.seen is None else grip.seen) + event.x
    grip.seen = origin
    if pressed:
        grip.start = (input_value, pointer)
    if not dragged or grip.start is None:
        return False, input_value
    step = min(max(grip.start[0] + round((pointer - grip.start[1]) / scale), low), high)
    return step != input_value, step


@gui(listen=())
def shade(input_value: tuple, width=0.0, height=0.0):
    """Over the curves: the veil outside the band (left, right) and its edges. A view of its own, as a
    parent draws under its children, so only this reruns while the band moves."""
    left, right = input_value
    draw_list = imgui.get_window_draw_list()
    draw_list.push_clip_rect(0.0, 0.0, width, height, True)
    draw_list.add_rect_filled(0.0, 0.0, left, height, VEIL)
    draw_list.add_rect_filled(right, 0.0, width, height, VEIL)
    draw_list.add_line(left, 0.0, left, height, EDGE, EDGE_WIDTH)
    draw_list.add_line(right, 0.0, right, height, EDGE, EDGE_WIDTH)
    draw_list.pop_clip_rect()


@gui(min_height=24.0, no_save=('anchor', 'grab', 'before', 'whole'))
def draw_brush(input_value=None, series=None, back=None, anchor=None, grab=None, before=None, whole=None,
               width=0.0, height=0.0, event=None, draw_state=None):
    """Brush an inclusive (first, last) interval of steps over the whole history of `series`
    ({name: floats}). Returns (changed, (first, last))."""
    pressed = event.left_mouse_down()
    dragged = event.left_mouse_drag()
    clicked = event.left_mouse_clicked()
    n = length(series)
    draw_list = imgui.get_window_draw_list()
    draw_list.add_rect_filled(0.0, 0.0, width, height, BACKGROUND, 4.0)
    if n == 0 or width <= 0.0:
        return False, input_value
    if whole is None or whole[1] != n - 1:
        whole = draw_state.whole = (0, n - 1)       # one tuple while n holds: the curves stay drawn
    first, last = shown = ordered(input_value, n)
    scale = width / n

    def at(x):
        return min(max(int(x // scale), 0), n - 1)

    if pressed:
        step = at(event.x)
        draw_state.anchor = step
        draw_state.grab = grab = shown if shown != whole and first <= step <= last else None
        if event.clicks == 1:
            draw_state.before = shown
        elif event.clicks == 2:
            if shown == whole:
                first, last = back or whole
            else:
                draw_state.back = before or shown
                first, last = whole
            draw_state.anchor = None
    elif dragged and anchor is not None:
        if grab is not None:
            shift = round(event.total_dx / scale)
            shift = min(max(shift, -grab[0]), n - 1 - grab[1])
            first, last = grab[0] + shift, grab[1] + shift
        elif abs(event.total_dx) >= SWEEP:
            first, last = sorted((anchor, at(event.x)))
    elif clicked and anchor is not None and grab is None and event.clicks == 1 and shown != whole:
        half = last - first
        first = min(max(at(event.x) - half // 2, 0), n - 1 - half)
        last = first + half

    ruler = row()
    plot = max(height - ruler, 0.0)
    draw_lines(series, span=whole, name='curves', left=0.0, top=0.0, width=width, height=plot)
    draw_axis(whole, name='axis', left=0.0, top=plot, width=width)

    # The veil before the handles: a later sibling is the one the pointer finds.
    shade((first * scale, (last + 1) * scale), name='shade', left=0.0, top=0.0, width=width, height=plot)

    # The handles take the band's outer thirds at most, so a narrow band can still be moved.
    left, right = first * scale, (last + 1) * scale
    reach = min(GRIP, (right - left) / 3.0)
    x = max(left - GRIP, 0.0)
    moved, first = edge(first, name='first', scale=scale, low=0, high=last, origin=x,
                        left=x, top=0.0, width=left + reach - x, height=plot)
    x = right - reach
    moved, last = edge(last, name='last', scale=scale, low=first, high=n - 1, origin=x,
                       left=x, top=0.0, width=min(right + GRIP, width) - x, height=plot)

    value = (first, last)
    if value == shown:
        return False, input_value if input_value is not None else value
    if isinstance(input_value, list):
        input_value[:] = value
        return True, input_value
    return True, value
