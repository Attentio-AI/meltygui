"""A strip of chips, one per list item. A press on a chip removes its item from the list.

    changed, items = draw_chips(items, label=str, width=None)

The list is edited in place and returned. Chips flow onto new rows like the tabs of draw_tabs.
"""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.value_view import PAD, SLATE, box, box_row, look

GAP = 2.0                       # between chips
CLOSE = ''                # Font Awesome's xmark, at the chip's right end
HEAD = 1 / 3                    # share of a squeezed label kept from its start: names differ most at the end


def squeeze(text, room):
    """`text`, or as much of its start and end around an ellipsis as fits in `room` pixels."""
    if imgui.core._box_text(text).x <= room:
        return text

    def cut(kept):
        head = int(kept * HEAD)
        return text[:head] + '…' + text[len(text) - (kept - head):]
    low, high = 0, len(text) - 1
    while low < high:
        middle = (low + high + 1) // 2
        if imgui.core._box_text(cut(middle)).x <= room:
            low = middle
        else:
            high = middle - 1
    return cut(low)


@gui(width=None, height=None, cursor=mouse_cursor.HAND)
def draw_chip(input_value: str, width=0.0, height=0.0, canvas=None, event=None):
    """One chip in draw_chips. Returns (pressed, label). Style it with the (draw_chips, draw_chip) selector."""
    pressed = event.left_mouse_down()
    text = imgui.core._box_text(input_value)
    mark = imgui.core._box_text(CLOSE)
    if canvas.width is None:
        width = min(width, text.x + mark.x + 3 * PAD)
    if canvas.height is None:
        height = min(height, box_row())
    imgui.dummy(width, height)

    colors = look(SLATE)
    ink = imgui.get_window_draw_list()
    y = box(ink, colors, width, height, colors.on if event.is_hovered() else colors.field)
    close = max(PAD, width - PAD - mark.x)
    ink.push_clip_rect(0.0, 0.0, close - PAD * .5, height, True)
    ink.add_text(PAD, y, colors.text, squeeze(input_value, close - 1.5 * PAD))
    ink.pop_clip_rect()
    ink.push_clip_rect(0.0, 0.0, width, height, True)
    ink.add_text(close, y, colors.dim, CLOSE)
    ink.pop_clip_rect()
    return pressed, input_value


@gui(height=None)
def draw_chips(input_value: list, label=str, width=0.0, height=0.0, canvas=None):
    """Show each item of the list as a chip. A press removes that item in place.
    Returns (changed, list). label= names items that are not strings."""
    removed = None
    seen = {}
    for i, item in enumerate(list(input_value)):
        text = label(item)
        # Removing one chip must keep the others' identity, so key by item and count repeats.
        key = item if type(item) in (str, int) else text
        count = seen.get(key, 0)
        seen[key] = count + 1

        if i:
            room = width - imgui.get_item_rect_max().x - GAP
            if imgui.core._box_text(text).x + imgui.core._box_text(CLOSE).x + 3 * PAD <= room:
                imgui.same_line(spacing=GAP)
        pressed, _ = draw_chip(text, key=(key, count))
        if pressed and removed is None:
            removed = i
    if removed is None:
        return False, input_value
    del input_value[removed]
    return True, input_value
