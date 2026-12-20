"""A brush over an overview plot: pick an inclusive range of steps `(lo, hi)` inside `extent`.

    changed, span = draw_span(span, extent=(0, last), left=8.0, top=8.0, width=400.0, height=60.0)

Call it after the plot, at the same rectangle. Drag an edge to move it (crossing the other swaps them),
drag inside to move the whole span, drag outside to brush a new one, double-click for the whole extent.
Each drag frame is the span at the press plus `event.total_dx`, so going past a limit and back is
reversible before release. The levers are the constants below and `look` colours of value_view.py.
"""
import meltygui_imgui as imgui

from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.steps import to_step, to_x
from meltygui.view.common.value_view import SLATE, look

GRAB = 6.0                      # pixels from an edge that still take it
LINE = 2.0                      # width of an edge handle
SHADE = (0.0, 0.0, 0.0, .45)    # what lies outside the span


def clamp(span, extent):
    """`span` as ints inside `extent`, lo <= hi; the whole extent when it is missing."""
    lo, hi = extent
    if not span:
        return int(lo), int(hi)
    a, b = sorted(min(max(int(s), lo), hi) for s in span)
    return a, b


@gui(no_save=('grab',))
def draw_span(input_value: tuple = None, extent=(0, 0), width=0.0, height=0.0, grab=None, draw_state=None, event=None):
    """Return (changed, (lo, hi)). The gesture in progress is `grab`: (mode, lo, hi, x) at the press."""
    imgui.dummy(width, height)
    lo, hi = extent = (int(extent[0]), int(max(extent[1], extent[0])))
    span = clamp(input_value, extent)
    edited = False
    if event.left_mouse_double_clicked():
        draw_state.grab = grab = None
        span, edited = extent, True
    elif event.left_mouse_down():
        edges = [to_x(s, extent, width) for s in span]
        near = [abs(event.x - x) for x in edges]
        if min(near) <= GRAB:
            mode = 1 + (near[1] < near[0] or (near[0] == near[1] and event.x > edges[0]))    # 1: lo edge, 2: hi edge
        else:
            inside = edges[0] < event.x < edges[1] and span != extent                       # all of it cannot move
            mode = 0 if inside else 3                                                       # 0: whole span, 3: a new one
        draw_state.grab = grab = (mode, *span, event.x)
    elif grab and event.left_mouse_drag():
        mode, a, b, x = grab
        if mode == 0:                           # keep the length, stop at the extent
            shift = to_step(to_x(a, extent, width) + event.total_dx, extent, width) - a
            shift = max(lo - a, min(hi - b, shift))
            span = (a + shift, b + shift)
        elif mode == 3:                         # from the pressed step to the current one
            span = clamp((to_step(x, extent, width), to_step(x + event.total_dx, extent, width)), extent)
        else:                                   # the other edge stays; crossing it swaps them
            fixed, moved = (b, a) if mode == 1 else (a, b)
            span = clamp((fixed, to_step(to_x(moved, extent, width) + event.total_dx, extent, width)), extent)
        edited = True
    if grab and event.left_mouse_up():
        draw_state.grab = grab = None

    given = tuple(input_value) if input_value else None
    changed = edited and span != given
    value = span if changed or not (type(input_value) is tuple) else input_value

    table = look(SLATE)
    draw = imgui.get_window_draw_list()
    left, right = (min(max(to_x(s, extent, width), LINE * .5), width - LINE * .5) for s in span)
    draw.add_rect_filled(0.0, 0.0, left, height, SHADE)
    draw.add_rect_filled(right, 0.0, width, height, SHADE)
    held = grab[0] if grab else None
    for i, x in enumerate((left, right)):
        hot = held == i + 1 or (held is None and event.is_hovered() and abs(event.x - x) <= GRAB
                                and abs(event.x - x) <= abs(event.x - (right if i == 0 else left)))
        shade = table.caret if hot else (*table.text[:3], .6)
        draw.add_rect_filled(x - LINE * .5, 0.0, x + LINE * .5, height, shade)
    event.mouse_moved()                         # follow the pointer, for the hovered edge
    return changed, value
