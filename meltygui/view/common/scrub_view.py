"""Steps across a width: the axis `draw_scrub` and `draw_plot` share.

An inclusive span (lo, hi) of integer steps divides the width into hi - lo + 1 equal bins, and a step
sits at the middle of its bin. `column` and `step_at` are the two directions of that mapping; change
them together.

    changed, state.step = draw_scrub(state.step, span=(0, 999), width=400.0)   # press or drag; arrows, Home, End

Transparent, so it can lie over a plot. The colours are `look(TINT)` of value_view.py.
"""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.core.windowing.window_constants import KEY_END, KEY_HOME, KEY_LEFT, KEY_RIGHT, MOD_SHIFT
from meltygui.view.common.value_view import SLATE, box_row, look

TINT = SLATE                    # the tint of the marker and its tag
LINE = 1.5                      # width of the marker line
GAP = 3.0                       # space between the line and its tag
TAG_PAD = 4.0                   # space left and right of the number in its tag
JUMP = 10                       # arrow steps with Shift


def column(step, lo, hi, width):
    """x of a step's middle, in the view's own coordinates."""
    return (step - lo + 0.5) * width / (hi - lo + 1)


def step_at(x, lo, hi, width):
    """The step whose bin holds x, clamped to the span."""
    if width <= 0.0:
        return lo
    return min(hi, max(lo, lo + int(x * (hi - lo + 1) // width)))


@gui(cursor=mouse_cursor.HAND, height=None)
def draw_scrub(input_value: int, span=(0, 0), width=0.0, height=0.0, canvas=None, event=None):
    """Point across the width to pick a step in the inclusive span=(lo, hi). Returns (changed, step)."""
    lo, hi = span
    pressed = event.keys()                       # asked on every run, before any early return
    if lo > hi:
        event.reach(0.0, 0.0, 0.0, 0.0)
        return False, input_value
    if canvas.height is None:
        height = min(height, box_row())
    event.reach(0.0, 0.0, width, height)
    imgui.dummy(width, height)                   # what a wrapping size measures
    step = min(hi, max(lo, int(input_value))) if input_value is not None else lo
    new = step
    point = event.left_mouse_down() or event.left_mouse_drag()
    if point:
        new = step_at(event.x, lo, hi, width)
    for key, mods in pressed:
        jump = JUMP if mods & MOD_SHIFT else 1
        new = (lo if key == KEY_HOME else hi if key == KEY_END
               else new - jump if key == KEY_LEFT else new + jump if key == KEY_RIGHT else new)
        new = min(hi, max(lo, new))
    edited = point or new != step
    step = new
    # Draw: the marker over the full height, its tag on the side with room.
    table = look(TINT)
    draw_list = imgui.get_window_draw_list()
    x = column(step, lo, hi, width)
    draw_list.push_clip_rect(0.0, 0.0, width, height, True)
    draw_list.add_line(x, 0.0, x, height, table.text, LINE)
    label = str(step)
    size = imgui.core._box_text(label)
    tag = size.x + 2.0 * TAG_PAD
    left = x + GAP if x + GAP + tag <= width else x - GAP - tag
    draw_list.add_rect_filled(left, 0.0, left + tag, min(height, size.y), table.field, 2.0)
    draw_list.add_text(left + TAG_PAD, 0.0, table.text, label)
    draw_list.pop_clip_rect()
    changed = edited and step != input_value
    return changed, step
