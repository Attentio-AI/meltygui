"""An interval editor drawn over a strip of steps (a curves overview): see-through except for its marks.

    changed, span = draw_span(span, count=n)       # span: inclusive (first, last) steps, None is the whole range

One left press-drag-release does one of: press near an edge and move it, press inside and move the
whole span (length kept, clamped), press outside and draw a new span from there. A double click is the
whole range again. Every drag frame is the state at the press plus the pointer now, so reversing
without releasing gives back exactly the start, and an edge dragged past the other swaps with it.
The pointer is kept when it leaves the view. A list input is edited in place.
Only the left button is claimed: right drags and the wheel stay the window's.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import SLATE, look

TINT = SLATE                     # the tint the outline and handles are made from
GRAB = 6.                        # pixels around an edge that take a press as an edge drag
DIM = (0., 0., 0., .45)          # what lies outside the span
RING = 1.                        # the span's outline
HANDLE = 2.                      # width of an edge handle
HANDLE_ON = 3.5                  # ... under the hover or a held press


def step_at(x, width, count):
    """The step under pixel x, clamped to 0..count-1."""
    return min(max(int(x / width * count // 1), 0), count - 1) if width > 0. else 0


def edit(start, x, width, count):
    """The span a press began as `start` = (mode, first, last, step) gives with the pointer at x."""
    mode, first, last, press = start
    step = step_at(x, width, count)
    if mode == 'move':
        shift = min(max(step - press, -first), count - 1 - last)
        return first + shift, last + shift
    if mode == 'first':
        return (min(step, last), max(step, last))
    if mode == 'last':
        return (min(first, step), max(first, step))
    return (min(press, step), max(press, step))


@gui(no_save=('start',))
def draw_span(input_value=None, count=0, start=None, width=0., height=0., draw_state=None, event=None):
    """Return (changed, (first, last)). `count` is the number of steps. `start` is the press in progress."""
    event.reach(0., 0., width, height)
    double = event.left_mouse_double_clicked()
    down = event.left_mouse_down()
    drag = event.left_mouse_drag()
    up = event.left_mouse_up()
    hover = event.is_hovered()
    if count <= 0 or width <= 0.:
        return False, input_value
    whole = (0, count - 1)
    shown = whole if input_value is None else tuple(min(max(int(i), 0), count - 1) for i in input_value)
    shown = (min(shown), max(shown))
    value = shown
    began = start
    if double:
        start, value = None, whole
    elif down:
        left, right = shown[0] / count * width, (shown[1] + 1) / count * width
        near_first, near_last = abs(event.x - left), abs(event.x - right)
        step = step_at(event.x, width, count)
        if min(near_first, near_last) <= GRAB:
            mode = 'first' if near_first < near_last or (near_first == near_last and event.x < left) else 'last'
        elif shown[0] <= step <= shown[1] and shown != whole:
            mode = 'move'
        else:
            mode = 'new'
        start = (mode, *shown, step)
    elif up:
        start = None
    edited = double
    if start is not None and drag and not down and not double:
        edited = True
        value = edit(start, event.x, width, count)
    if start is not began:
        draw_state.start = start
    # Draw
    x0, x1 = shown[0] / count * width, (shown[1] + 1) / count * width
    if value != shown:
        x0, x1 = value[0] / count * width, (value[1] + 1) / count * width
    table = look(TINT)
    draw_list = imgui.get_window_draw_list()
    draw_list.add_rect_filled(0., 0., x0, height, DIM)
    draw_list.add_rect_filled(x1, 0., width, height, DIM)
    draw_list.add_rect(x0, .5, x1, height - .5, table.outline, 0., 0, RING)
    thick = HANDLE_ON if hover or start is not None else HANDLE
    color = table.text if hover or start is not None else table.outline
    for x in (x0, x1):
        draw_list.add_rect_filled(x - thick * .5, 0., x + thick * .5, height, color)
    whole_input = whole if input_value is None else tuple(input_value)
    if not edited or value == whole_input:
        return False, input_value
    if isinstance(input_value, list):
        input_value[:] = value
        return True, input_value
    return True, value
