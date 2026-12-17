"""A strip of tabs for one value or a list of selected values."""
import meltygui_imgui as imgui

from meltygui.core.input import mouse_cursor
from meltygui.core.rendering.gui_prototype import gui
from meltygui.view.common.choice_view import entries
from meltygui.view.common.value_view import PAD, ROUND, SLATE, box_row, look

GAP = 2.0
INSET = 1.5 * PAD
EXTRA_HEIGHT = 4.0


@gui(width=None, height=None, cursor=mouse_cursor.HAND, no_save=('shift',))
def draw_tab(input_value: str, selected=False, width=0.0, height=0.0, canvas=None, event=None,
             draw_state=None, shift=False):
    """One tab in draw_tabs. Returns (pressed, label). Style it with the (draw_tabs, draw_tab) selector."""
    pressed = event.left_mouse_down()
    if pressed:
        draw_state.shift = event.shift

    text = imgui.core._box_text(input_value)
    if canvas.width is None:
        width = min(width, text.x + 2 * INSET)
    if canvas.height is None:
        height = min(height, box_row() + EXTRA_HEIGHT)
    imgui.dummy(width, height)

    colors = look(SLATE)
    ink = imgui.get_window_draw_list()
    hot = event.is_hovered()
    fill = colors.on if hot else colors.field
    if selected:
        fill = colors.select
    ink.push_clip_rect(0.0, 0.0, width, height, True)
    ink.add_rect_filled(0.0, 0.0, width, height, fill, ROUND, imgui.DRAW_ROUND_CORNERS_TOP)
    ink.add_text(max(PAD, (width - text.x) * 0.5), (height - text.y) * 0.5, colors.caret, input_value)
    ink.pop_clip_rect()
    return pressed, input_value


def select(value, choice, shift):
    if not isinstance(value, list):
        if value == choice:
            return False, value
        return True, choice

    if shift:
        if choice in value:
            value.remove(choice)
        else:
            value.append(choice)
    elif value == [choice]:
        return False, value
    else:
        value[:] = [choice]
    return True, value


def fit(choices, width):
    """In a single fixed row, leave short tabs intact and divide the remaining space among long ones."""
    widths = [imgui.core._box_text(text).x + 2 * INSET for text, _ in choices]
    room = width - GAP * (len(widths) - 1)
    if sum(widths) <= room:
        return None
    for i, size in enumerate(sorted(widths)):
        share = room / (len(widths) - i)
        if size > share:
            return [max(1.0, min(w, share)) for w in widths]
        room -= size


@gui(height=None)
def draw_tabs(input_value: object = None, options=(), label=str, width=0.0, height=0.0, canvas=None):
    """Pick a value from a sequence or a {caption: value} mapping. Returns (changed, selection).
    Use label= to name sequence items. A list selection is edited in place. Shift-click toggles one item.
    A missing selection stays unchanged until a press. Use width=None to wrap the strip.
    Tabs flow onto new rows as needed. A fixed height keeps them on one row."""
    choices = entries(options, label)
    multiple = isinstance(input_value, list)
    changed, value = False, input_value
    tall = height if canvas.height is not None else None
    widths = fit(choices, width) if tall is not None else None
    seen = {}
    for i, (text, choice) in enumerate(choices):
        selected = choice in input_value if multiple else choice == input_value
        # Rebuilding equal options must keep the tab that received the press.
        key = choice if type(choice) in (str, int) else text
        count = seen.get(key, 0)
        seen[key] = count + 1

        if i:
            room = width - imgui.get_item_rect_max().x - GAP
            if tall is not None or imgui.core._box_text(text).x + 2 * INSET <= room:
                imgui.same_line(spacing=GAP)
        wide = widths[i] if widths else None
        pressed, _, tab = draw_tab(text, selected=selected, key=(key, count),
                                   width=wide, height=tall, return_extras=True)
        if pressed:
            changed, value = select(input_value, choice, tab.shift)
    return changed, value
