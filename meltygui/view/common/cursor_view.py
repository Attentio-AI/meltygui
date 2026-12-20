"""A scrub cursor: a transparent overlay for a plot, called after it at the same rectangle.

    changed, step = draw_cursor(step, span=(lo, hi), left=0.0, top=0.0, width=w, height=h)

A press or drag sets the step under the pointer (clamped to `span`). After a press the arrow keys
move one step, with Shift ten, Home and End jump to the ends. A step outside the span is drawn as
nothing and left alone until a press. The colours are `look(SLATE)`; the sizes are the levers below.
"""
import meltygui_imgui as imgui

import meltygui.core.windowing.window_constants as glfw
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.steps import to_step, to_x
from meltygui.view.common.value_view import PAD, SLATE, look

BIG = 10                        # steps a Shift arrow moves
HOVER_ALPHA = .35               # strength of the line where a press would land
THICK = 1.5                     # width of the lines


def moved(step, key, mods, span):
    """The step after `key`, or None when it is no cursor key."""
    lo, hi = span
    if key == glfw.KEY_HOME:
        return lo
    if key == glfw.KEY_END:
        return hi
    way = {glfw.KEY_LEFT: -1, glfw.KEY_RIGHT: 1}.get(key)
    if way is None:
        return None
    return int(min(max(step + way * (BIG if mods & glfw.MOD_SHIFT else 1), lo), hi))


def tag(ink, colors, x, width, text, ink_color):
    """The step number in a small box at the top, centred on `x` and kept inside the view."""
    size = imgui.core._box_text(text)
    left = min(max(x - size.x * .5, 0.0), max(width - size.x - 2 * PAD, 0.0))
    ink.add_rect_filled(left, 0.0, left + size.x + 2 * PAD, size.y + 2.0, colors.field, 3.0)
    ink.add_text(left + PAD, 1.0, ink_color, text)


@gui
def draw_cursor(input_value: int = 0, span=(0, 0), probe=None, width=0.0, height=0.0, cache=None, event=None):
    """Return (changed, step). `span` is the inclusive (lo, hi) the plot beneath shows. `probe`, any
    object, gets `probe.step`: the hovered step, None while the pointer is away or a button is held;
    views that receive the probe run when it changes."""
    # Every question is asked each run, before anything returns.
    down, drag, held = event.left_mouse_down(), event.left_mouse_drag(), event.is_left_mouse_held()
    hovered, _ = event.is_hovered(), event.mouse_moved()
    pressed = event.keys()
    step, lo, hi = input_value, int(span[0]), int(span[1])
    here = to_step(event.x, (lo, hi), width)
    if down or drag:
        step = here
    for key, mods in pressed:
        near = moved(min(max(step, lo), hi) if isinstance(step, (int, float)) else lo, key, mods, (lo, hi))
        if near is not None:
            step = near
    changed = step != input_value or type(step) is not type(input_value)
    changed = changed and isinstance(step, int)

    imgui.dummy(width, height)
    colors, ink = look(SLATE), imgui.get_window_draw_list()
    seen = here if hovered and not held and not (down or drag) else None
    if probe is not None and getattr(probe, 'step', None) != seen:
        probe.step = seen
        cache.invalidate(probe)
    faint = (*colors.caret[:3], HOVER_ALPHA)
    if seen is not None and seen != step:
        x = to_x(seen, (lo, hi), width)
        ink.add_line(x, 0.0, x, height, faint, THICK)
        tag(ink, colors, x, width, str(seen), colors.dim)
    if isinstance(step, (int, float)) and lo <= step <= hi:
        x = to_x(step, (lo, hi), width)
        ink.add_line(x, 0.0, x, height, colors.caret, THICK)
        tag(ink, colors, x, width, str(int(step)), colors.text)
    return changed, (int(step) if changed else input_value)
