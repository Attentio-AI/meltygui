"""A strip of removable chips, one per chosen item.

    removed, chosen = draw_chips(chosen, name='chosen', label=str)

A press on a chip removes that item from the list, in place. Chips flow onto new rows as the width
runs out, and one wider than the whole width is cut to it. Levers: GAP between chips, INSET beside
the text, CLOSE the glyph, EXTRA_HEIGHT above the text. Style it with the (draw_chips, draw_chip) selector.
"""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import PAD, ROUND, SLATE, box_row, look

CLOSE = ''                    # Font Awesome's xmark, at the chip's right end
GAP = 4.0
INSET = 1.5 * PAD
EXTRA_HEIGHT = 2.0


@gui(width=None, height=None, cursor=mouse_cursor.HAND)
def draw_chip(input_value: str, width=0.0, height=0.0, canvas=None, event=None):
    """One chip in draw_chips. Returns (pressed, label)."""
    text = imgui.core._box_text(input_value)
    close = imgui.core._box_text(CLOSE)
    if canvas.width is None:
        width = min(width, text.x + close.x + PAD + 2 * INSET)
    if canvas.height is None:
        height = min(height, box_row() + EXTRA_HEIGHT)
    imgui.dummy(width, height)

    colors = look(SLATE)
    ink = imgui.get_window_draw_list()
    hot = event.is_hovered()
    ink.add_rect_filled(0.0, 0.0, width, height, colors.on if hot else colors.select, ROUND)
    # The label is clipped before the glyph, which stays visible; it is dim until hovered.
    room = max(0.0, width - close.x - PAD - INSET)
    ink.push_clip_rect(0.0, 0.0, room, height, True)
    ink.add_text(PAD, (height - text.y) * 0.5, colors.caret, input_value)
    ink.pop_clip_rect()
    ink.add_text(max(0.0, width - close.x - PAD), (height - close.y) * 0.5,
                 colors.caret if hot else colors.dim, CLOSE)
    return event.left_mouse_down(), input_value


@gui(height=None)
def draw_chips(input_value: list = None, label=str, width=0.0, height=0.0, canvas=None):
    """Shows the items of a list as chips. A press removes that item in place.
    Returns (removed, list). An empty list or None draws nothing."""
    if not input_value:
        return False, input_value
    removed = None
    seen = {}
    for i, item in enumerate(input_value):
        text = label(item)
        # Removing one chip must keep the others' keys, so a press lands on the right item.
        key = item if type(item) in (str, int) else text
        count = seen.get(key, 0)
        seen[key] = count + 1

        if i:
            room = width - imgui.get_item_rect_max().x - GAP
            size = imgui.core._box_text(text).x + imgui.core._box_text(CLOSE).x + PAD + 2 * INSET
            if size <= room:
                imgui.same_line(spacing=GAP)
        pressed, _ = draw_chip(text, key=(key, count))
        if pressed and removed is None:
            removed = item
    if removed is None:
        return False, input_value
    input_value.remove(removed)
    return True, input_value
