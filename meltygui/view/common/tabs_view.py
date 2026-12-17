"""Tabs: the selected option underlined in a row of `options`.

    changed, path = draw_tabs(path, options=PATHS, label=basename)       # one path
    changed, paths = draw_tabs(paths, options=PATHS, label=basename)     # a list: several

The same call as `draw_radio` and `draw_dropdown`. A list as `input_value` selects several: a
press replaces the selection, Shift-press adds or removes one, and the caller's list is edited in
place and returned. The value is the option itself, so two files with the same basename stay
apart. Picking what is already selected returns (False, input_value). A tab's size and ink are in
`draw_tab`, styled through `(draw_tabs, draw_tab)`; `select` is the selection rule.
"""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.choice_view import entries
from meltygui.view.common.value_view import PAD, SLATE, box, box_row, look

TINT = SLATE                    # the tint a tab's colours are made from
LINE = 2.0                      # the selected tab's underline


def select(value, option, shift=False):
    """(changed, value) after pressing `option`: a list toggles it with Shift and is replaced by it
    without; a single value becomes it."""
    if not isinstance(value, list):
        return option != value, option
    if shift:
        if option in value:
            value.remove(option)
        else:
            value.append(option)
        return True, value
    if value == [option]:
        return False, value
    value[:] = [option]
    return True, value


@gui(cursor=mouse_cursor.HAND, width=None, height=None, no_save=('shift',))
def draw_tab(input_value: str, selected=False, shift=False, draw_state=None,
             width=0.0, height=0.0, canvas=None, event=None):
    """One tab: its label, underlined when `selected`. Returns (True, label) on a press; `shift`
    (return_extras) says whether Shift was held."""
    pressed = event.left_mouse_down()
    if pressed:
        draw_state.shift = event.shift
    if canvas.width is None:
        width = min(width, imgui.core._box_text(input_value).x + 2.0 * PAD)
    if canvas.height is None:
        height = min(height, box_row())
    imgui.dummy(width, height)
    table = look(TINT)
    ink = imgui.get_window_draw_list()
    y = box(ink, table, width, height, table.on if event.is_hovered() else table.field)
    ink.push_clip_rect(0.0, 0.0, width, height, True)
    ink.add_text(PAD, y, table.text, input_value)
    if selected:
        ink.add_rect_filled(0.0, height - LINE, width, height, table.text)
    ink.pop_clip_rect()
    return pressed, input_value


@gui(height=None)
def draw_tabs(input_value: object, options=(), label=str):
    """Returns (True, value) in the run the selection changes. Keys are positions in `options`."""
    several = isinstance(input_value, list)
    changed, value = False, input_value
    for at, (text, option) in enumerate(entries(options, label)):
        if at:
            imgui.same_line()
        on = option in value if several else option == value
        pressed, _, tab = draw_tab(text, key=at, selected=on, return_extras=True)
        if pressed:
            moved, value = select(value, option, tab.shift)
            changed = changed or moved
    return changed, value
