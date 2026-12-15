"""`draw_fold`: the header of a branch a style made of sibling calls. Trial F10, private.

    changed, opened = draw_fold(name='lens', label='Lens')      # its own choice, kept with the session
    changed, Panel.open = draw_fold(Panel.open, label='Lens')   # or the caller's

A chevron and a label; a press on them flips the value. `style(branches={'Lens': (...)})` calls
it for the named calls of a body (core/styling/style_calls.py: `fold`), with no value: the choice
is the header's own state, by its place in the parent, and no application value knows of it.

The pointer: only the chevron and the label take the left button (`event.reach`); the rest of
the row moves the window, as beside a branch of `draw_collection`.

Levers: `ARROW`, the room kept for the chevron; the chevron is drawn as dict_view.py's `branch` draws it.
"""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import PAD, ROW, SLATE, box_row, high, look

ARROW = 14.                      # width kept for the chevron, at the UI font


def tall():
    """The height of a header at the font in force: what a caller that places one by hand leaves for it."""
    return box_row()


@gui(cursor=mouse_cursor.HAND, height=None)
def draw_fold(input_value: bool = True, label='', width=0.0, height=0.0, canvas=None, event=None):
    """The header of a branch: `input_value` is whether it is open, a press flips it."""
    height = high(height, canvas)
    unit = height / ROW
    size = imgui.core._box_text(label, 0)
    event.reach(0.0, 0.0, min(ARROW * unit + size.x + PAD, width), height)
    pressed = event.left_mouse_down()
    opened = bool(input_value)
    if pressed:
        opened = not opened
    table, draw_list, middle = look(SLATE), imgui.get_window_draw_list(), height * 0.5
    if opened:
        draw_list.add_triangle_filled(0.0, middle - 3.0 * unit, 9.0 * unit, middle - 3.0 * unit, 4.5 * unit, middle + 4.0 * unit, table.dim)
    else:
        draw_list.add_triangle_filled(unit, middle - 5.0 * unit, 8.0 * unit, middle, unit, middle + 5.0 * unit, table.dim)
    draw_list.push_clip_rect(0.0, 0.0, width, height, True)
    draw_list.add_text(ARROW * unit, (height - size.y) * 0.5, table.text, label)
    draw_list.pop_clip_rect()
    return pressed, opened
