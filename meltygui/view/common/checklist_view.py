"""A tall scrolling list of toggles, to shortlist among many options.

    changed, selection = draw_checklist(selection, options=names, label=str)

One row per option: a check box, the colour swatch of its label (steps.tone) and the label. A press
toggles the option in `selection` in place; shift-press sets the range from the last pressed row to
this row's new state. Members of `selection` that are not in `options` stay untouched. The wheel
scrolls, only the visible rows are drawn. The sizes are `PAD`, `BOX` and `SWATCH`; colours `look(SLATE)`.
"""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.steps import tone
from meltygui.view.common.value_view import PAD, ROUND, SLATE, box_row, look

BOX = 12.0                      # side of the check box
SWATCH = 8.0                    # side of the colour swatch
NOTCH = 3.0                     # rows per wheel step


@gui(cursor=mouse_cursor.HAND, no_save=('last',))
def draw_checklist(input_value: object = None, options=(), label=str, offset: float = 0.0, last=None,
                   width=0.0, height=0.0, event=None, draw_state=None):
    """Return (changed, selection). `selection` is edited in place; None counts as empty and is
    returned unedited until a press."""
    wheel = event.mouse_wheel()
    pressed = event.left_mouse_down()
    options = options if isinstance(options, (list, tuple)) else list(options)
    chosen = input_value if input_value is not None else []
    step = box_row()
    # Offset follows the wheel and is clamped to the content, also when the options shrank.
    top = min(max(offset - wheel * NOTCH * step, 0.0), max(len(options) * step - height, 0.0))
    if top != offset:
        draw_state.offset = offset = top

    changed, value = False, input_value
    if pressed and options:
        row = int((event.y + offset) // step)
        if 0 <= row < len(options):
            now = options[row] not in chosen
            span = range(min(last, row), max(last, row) + 1) if event.shift and last is not None and last < len(options) else (row,)
            for i in span:
                if (options[i] in chosen) != now:
                    chosen.append(options[i]) if now else chosen.remove(options[i])
                    changed, value = True, chosen
            draw_state.last = row

    colors = look(SLATE)
    ink = imgui.get_window_draw_list()
    ink.push_clip_rect(0.0, 0.0, width, height, True)
    hovered = int((event.y + offset) // step) if event.is_hovered() else -1
    first = int(offset // step)
    for i in range(first, min(len(options), first + int(height // step) + 2)):
        option = options[i]
        y = i * step - offset
        on = option in chosen
        if on:
            ink.add_rect_filled(0.0, y, width, y + step, colors.select)
        elif i == hovered:
            ink.add_rect_filled(0.0, y, width, y + step, colors.field)
        mid = y + step * 0.5
        ink.add_rect_filled(PAD, mid - BOX * 0.5, PAD + BOX, mid + BOX * 0.5, colors.text if on else colors.field, ROUND * 0.5)
        ink.add_rect(PAD, mid - BOX * 0.5, PAD + BOX, mid + BOX * 0.5, colors.outline, ROUND * 0.5)
        name = label(option)
        left = 2.0 * PAD + BOX
        ink.add_rect_filled(left, mid - SWATCH * 0.5, left + SWATCH, mid + SWATCH * 0.5, tone(name), 2.0)
        text = left + SWATCH + PAD
        ink.push_clip_rect(text, y, width, y + step, True)
        ink.add_text(text, mid - imgui.core._box_text(name).y * 0.5, colors.caret, str(name))
        ink.pop_clip_rect()
    ink.pop_clip_rect()
    return changed, value
