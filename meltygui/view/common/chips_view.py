"""A shortlist of removable chips: each item with a close mark that takes it out of the list."""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import PAD, ROUND, SLATE, box_row, look

MARK = ''                  # Font Awesome xmark, the close mark
GAP = 4.0                       # space between chips, across and down
EXTRA_HEIGHT = 4.0              # a chip is a little taller than a text row
MARK_ROOM = 2 * PAD             # width the mark takes beyond its glyph, pressable and hoverable


@gui(width=None, height=None, cursor=mouse_cursor.HAND)
def draw_chip(input_value: str, width=0.0, height=0.0, canvas=None, event=None):
    """One chip in draw_chips. Returns (closed, text). Only a left press on the mark closes it."""
    text = imgui.core._box_text(input_value)
    cross = imgui.core._box_text(MARK)
    room = cross.x + MARK_ROOM
    if canvas.width is None:
        width = min(width, PAD + text.x + room)
    if canvas.height is None:
        height = min(height, box_row() + EXTRA_HEIGHT)
    imgui.dummy(width, height)

    left = width - room
    event.reach(left, 0.0, width, height)
    closed = event.left_mouse_down()
    event.mouse_moved()
    hot = event.is_hovered() and event.x >= left

    colors = look(SLATE)
    ink = imgui.get_window_draw_list()
    ink.push_clip_rect(0.0, 0.0, width, height, True)
    ink.add_rect_filled(0.0, 0.0, width, height, colors.field, ROUND)
    ink.add_text(PAD, (height - text.y) * 0.5, colors.caret, input_value)
    ink.add_text(left + PAD, (height - cross.y) * 0.5, colors.caret if hot else colors.dim, MARK)
    ink.pop_clip_rect()
    return closed, input_value


@gui(height=None)
def draw_chips(input_value: list, label=str, width=0.0, height=0.0, canvas=None):
    """Chips for the items of a list. Returns (changed, selection). Pressing a chip's close mark removes
    its item from the same list. Chips flow onto new rows as the width runs out. An empty list takes no height."""
    changed = False
    for i, item in enumerate(list(input_value)):
        text = label(item)
        if i:
            room = width - imgui.get_item_rect_max().x - GAP
            need = imgui.core._box_text(text).x + imgui.core._box_text(MARK).x + PAD + MARK_ROOM
            if need <= room:
                imgui.same_line(spacing=GAP)
        closed, _ = draw_chip(text, key=item)
        if closed:
            input_value.remove(item)
            changed = True
    return changed, input_value
