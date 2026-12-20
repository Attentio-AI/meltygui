"""The shortlist as chips: a swatch, the label and an x. A press on a chip removes that item.

    changed, selection = draw_chips(selection, label=str)

The list is edited in place. Chips flow left to right onto new rows and the height wraps to the
rows used (an empty list is one empty row). The swatch is `tone(label(item))`.
"""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.steps import tone
from meltygui.view.common.value_view import PAD, ROUND, SLATE, box_row, look

GAP = 4.0                       # between chips and between rows
SWATCH = 8.0                    # side of the colour square
CLOSE = 'x'                     # the remove glyph


def flow(texts, width, tall):
    """The (x, y, w, h) of each chip and the height used: left to right, a new row when one does not fit."""
    extra = 2 * PAD + SWATCH + 4.0 + imgui.core._box_text(CLOSE).x + 4.0
    boxes, x, y = [], 0.0, 0.0
    for text in texts:
        size = min(imgui.core._box_text(text).x + extra, width)
        if x and x + size > width:
            x, y = 0.0, y + tall + GAP
        boxes.append((x, y, size, tall))
        x += size + GAP
    return boxes, y + tall


@gui(height=None, cursor=mouse_cursor.HAND)
def draw_chips(input_value: list = None, label=str, width=0.0, height=0.0, canvas=None, event=None):
    """Returns (changed, selection). A left press on a chip removes its item from the list in place.
    A press between chips does nothing. Height wraps to the rows used."""
    items = input_value if input_value is not None else []
    texts = [str(label(item)) for item in items]
    tall = box_row()
    boxes, used = flow(texts, width, tall)
    if canvas.height is None:
        height = min(height, used)
    imgui.dummy(width, height)

    def chip_at(x, y):
        return next((i for i, (bx, by, bw, bh) in enumerate(boxes) if bx <= x < bx + bw and by <= y < by + bh), -1)

    pressed = event.left_mouse_down()
    event.mouse_moved()
    hot = chip_at(event.x, event.y) if event.is_hovered() else -1
    hit = chip_at(event.x, event.y) if pressed else -1

    colors = look(SLATE)
    ink = imgui.get_window_draw_list()
    close = imgui.core._box_text(CLOSE).x
    for i, ((x, y, w, h), text) in enumerate(zip(boxes, texts)):
        ink.add_rect_filled(x, y, x + w, y + h, colors.on if i == hot else colors.field, ROUND)
        ink.add_rect_filled(x + PAD, y + (h - SWATCH) * 0.5, x + PAD + SWATCH, y + (h + SWATCH) * 0.5,
                            tone(text), 2.0)
        left = x + PAD + SWATCH + 4.0
        ink.push_clip_rect(left, y, x + w - PAD - close - 4.0, y + h, True)
        ink.add_text(left, y + (h - imgui.core._box_text(text).y) * 0.5, colors.text, text)
        ink.pop_clip_rect()
        ink.add_text(x + w - PAD - close, y + (h - imgui.core._box_text(CLOSE).y) * 0.5, colors.dim, CLOSE)

    if hit < 0:
        return False, input_value
    del items[hit]
    return True, items
