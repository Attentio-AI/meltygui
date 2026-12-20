"""A wrapped row of removable chips for a list of items, such as a shortlist.

    changed, picks = draw_chips(picks, label=str, width=300.0)

Each item is a chip: a dot in its series colour, its label and an x. A left press on the x removes
the item from the list in place. The rest of a chip is not a gesture, so a drag there moves the window.
`draw_chip(item)` is the per-item child and returns (pressed, item); style it with (draw_chips, draw_chip).
"""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.lines_view import hue
from meltygui.view.common.readout_view import cut
from meltygui.view.common.value_view import PAD, SLATE, box_row, look

GAP = 4.0                       # between chips, on a row and between rows
INSET = 1.5 * PAD               # space left of the dot and right of the x
DOT = 4.0                       # radius of the colour dot
CLOSE = ''                     # Font Awesome xmark, at the chip's right end
EXTRA_HEIGHT = 4.0              # a chip is this much higher than a text row
HOT = 1.0                       # the x at rest is this bright, as a share of its colour
DIM = 0.55                      # the x while the pointer is elsewhere


def parts(text):
    """(text size, x size) of a chip's label and its x glyph."""
    return imgui.core._box_text(text), imgui.core._box_text(CLOSE)


@gui(width=None, height=None, cursor=mouse_cursor.HAND)
def draw_chip(input_value: object, label=str, width=0.0, height=0.0, canvas=None, event=None):
    """One chip in draw_chips. Returns (pressed, item): pressed when its x went down."""
    words, mark = label(input_value), imgui.core._box_text(CLOSE)
    if canvas.width is None:
        width = min(width, INSET + 2 * DOT + PAD + imgui.core._box_text(words).x + PAD + mark.x + INSET)
    words = cut(words, width - INSET - 2 * DOT - PAD - PAD - mark.x - INSET)     # a chip wider than its row
    text = imgui.core._box_text(words)
    if canvas.height is None:
        height = min(height, box_row() + EXTRA_HEIGHT)
    imgui.dummy(width, height)

    left = width - INSET - mark.x - PAD * 0.5      # the x's part of the chip: the only part that takes the left button
    event.reach(left, 0.0, width, height)
    pressed = event.left_mouse_down()
    hot = event.is_hovered()
    near = hot and event.x >= left

    colors = look(SLATE)
    ink = imgui.get_window_draw_list()
    ink.push_clip_rect(0.0, 0.0, width, height, True)
    ink.add_rect_filled(0.0, 0.0, width, height, colors.on if hot else colors.field, height * 0.5)
    ink.add_circle_filled(INSET + DOT, height * 0.5, DOT, hue(input_value))
    ink.add_text(INSET + 2 * DOT + PAD, (height - text.y) * 0.5, colors.caret, words)
    shade = colors.caret if near else (*colors.caret[:3], DIM)
    ink.add_text(width - INSET - mark.x, (height - mark.y) * 0.5, shade, CLOSE)
    ink.pop_clip_rect()
    return pressed, input_value


@gui(height=None)
def draw_chips(input_value: list, label=str, width=0.0, height=0.0, canvas=None):
    """Chips for the items of a list. Returns (changed, list): a press on a chip's x removes its item in place.
    Chips flow left to right and wrap onto new rows inside width. An empty list takes no height."""
    seen = {}
    gone = None
    for i, item in enumerate(input_value):
        # Removing an item must keep the chips of the others: key by the item, counted when equal.
        key = item if type(item) in (str, int) else label(item)
        count = seen.get(key, 0)
        seen[key] = count + 1
        if i:
            room = width - imgui.get_item_rect_max().x - GAP
            text, mark = parts(label(item))
            if INSET + 2 * DOT + PAD + text.x + PAD + mark.x + INSET <= room:
                imgui.same_line(spacing=GAP)
        pressed, _ = draw_chip(item, label=label, key=(key, count))
        if pressed and gone is None:
            gone = i
    if gone is None:
        return False, input_value
    del input_value[gone]
    return True, input_value
