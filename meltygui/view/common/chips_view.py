"""Shortlisted values as small chips that wrap onto new rows.

    changed, picks = draw_chips(picks, label=str, color=ink)

A press on a chip's close mark removes its value from the list in place and returns (True, list).
The rest of a chip is the window's, so a left drag there still moves it. `color` is a function
value -> RGBA that puts a swatch dot before the caption. A None selection draws nothing and returns
(False, None); an empty one draws nothing and takes no height. The levers are the constants below.

`layout` is where every chip goes. A caller that lays out around the chips asks it for their height
before drawing (run_picker_view.py), so a new row of chips settles in the run that adds it.
"""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import PAD, ROUND, SLATE, box_row, look

GAP = 4.0                        # space between chips, across and down
DOT = 5.0                        # radius of the swatch dot
CLOSE = ''                 # Font Awesome xmark; use 'x' where the font has no icons
CLOSE_PAD = 5.0                  # space around the close mark: its press area is this wider than the glyph


def wide(caption, swatch):
    """The width of a chip: its padding, the swatch dot, the caption and the close mark."""
    dot = 2 * DOT + PAD * .5 if swatch else 0.0
    return PAD + dot + imgui.core._box_text(caption).x + PAD * .5 + imgui.core._box_text(CLOSE).x + 2 * CLOSE_PAD


def layout(selection, width, label=str, color=None, one_row=False):
    """([(x, y, chip width)] per value, height) of the chips of `selection` wrapped across `width`."""
    line = box_row()
    x = y = 0.0
    placed = []
    for value in selection or ():
        across = min(wide(label(value), color is not None), width)
        if placed and not one_row and x + across > width:
            x, y = 0.0, y + line + GAP
        placed.append((x, y, across))
        x += across + GAP
    return placed, y + line if placed else 0.0


@gui(width=None, height=None, cursor=mouse_cursor.HAND, no_save=('over',))
def draw_chip(input_value: object = None, caption='', swatch=None, width=0.0, height=0.0, canvas=None,
              event=None, draw_state=None, over=False):
    """One chip of draw_chips. Returns (closed, value). Only its close mark takes the left button."""
    text = imgui.core._box_text(caption)
    mark = imgui.core._box_text(CLOSE)
    dot = 2 * DOT + PAD * .5 if swatch else 0.0
    close = mark.x + 2 * CLOSE_PAD
    if canvas.width is None:
        width = min(width, wide(caption, swatch))
    if canvas.height is None:
        height = min(height, box_row())
    imgui.dummy(width, height)

    left = width - close
    event.reach(left, 0.0, width, height)
    closed = event.left_mouse_down() and event.x >= left
    event.mouse_moved()
    hot = event.is_hovered() and event.x >= left

    colors = look(SLATE)
    ink = imgui.get_window_draw_list()
    ink.add_rect_filled(0.0, 0.0, width, height, colors.on if hot else colors.field, ROUND)
    ink.push_clip_rect(0.0, 0.0, max(left, 0.0), height, True)
    if swatch:
        ink.add_circle_filled(PAD + DOT, height * .5, DOT, swatch)
    ink.add_text(PAD + dot, (height - text.y) * .5, colors.caret, caption)
    ink.pop_clip_rect()
    ink.add_text(left + CLOSE_PAD, (height - mark.y) * .5, colors.caret if hot else colors.dim, CLOSE)
    return closed, input_value


@gui(height=None)
def draw_chips(input_value: list = None, label=str, color=None, width=0.0, height=0.0, canvas=None):
    """Chips for the values in a list, wrapped across the width. Returns (changed, selection).
    A press on a close mark removes that value from the list in place. color= is a function
    value -> RGBA for a swatch dot. A fixed height keeps the chips on one row."""
    if input_value is None:
        return False, None
    one_row = canvas.height is not None
    placed, total = layout(input_value, width, label, color, one_row)
    if not one_row:
        imgui.dummy(width, total)       # the chips are placed: this is what a wrapping height measures
    tall = height if one_row else box_row()
    seen = {}
    gone = []
    for i, (value, (x, y, across)) in enumerate(zip(input_value, placed)):
        caption = label(value)
        # A stable key of the value, so removing a chip keeps the identity of the others.
        key = value if type(value) in (str, int) else caption
        count = seen.get(key, 0)
        seen[key] = count + 1
        closed, _ = draw_chip(value, caption=caption, swatch=color(value) if color else None,
                              key=(key, count), left=x, top=y, width=across, height=tall)
        if closed:
            gone.append(i)
    for i in reversed(gone):
        del input_value[i]
    return bool(gone), input_value
