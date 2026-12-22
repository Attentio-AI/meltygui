"""Numbers by name as bars: drag one sideways to change its number.

    .venv/bin/python examples/pairs_author_a.py
"""
from meltygui import gui, imgui, os_window, part
from meltygui.core.input import mouse_cursor

# Levers: sizes in logical pixels, colours.
PAD = 9.0       # beside the name and the number
SPACE = 9.0     # added to a line of text for the height of a bar
GAP = 3.0       # between bars
ROUND = 4.0
TRACK = (0.13, 0.15, 0.18)
BAR = (0.15, 0.35, 0.42)
HELD = (0.18, 0.50, 0.58)       # the bar being dragged
TEXT = (0.92, 0.95, 0.97)
DIM = (0.55, 0.60, 0.66)


def room(largest):
    """The number a full bar stands for: ten, doubled until the largest one fits."""
    return 10.0 if largest <= 10.0 else 2.0 * room(largest / 2.0)


@gui(cursor=mouse_cursor.RESIZE_EW, height=None, no_save=('grip',))
def shelf(input_value: dict, grip=None, width=0.0, draw_state=None, event=None):
    """One bar per item. `grip` is the held bar: its key, its number at the press and the scale then."""
    pressed, dragged = event.left_mouse_down(), event.left_mouse_drag()
    tall = imgui.get_text_line_height() + SPACE
    step, items = tall + GAP, input_value or {}
    high = max(len(items), 1) * step - GAP
    event.reach(0.0, 0.0, width if items else 0.0, high)
    held, changed = grip, False
    if pressed and items:
        key = list(items)[min(int(event.start_y // step), len(items) - 1)]
        held = key, items[key], room(max(items.values()))
    if dragged and held and held[0] in items:
        key, start, full = held
        value = max(0, round(start + event.total_dx * full / width))
        changed = value != items[key]
        items[key] = value
    held = held if event.is_left_mouse_held() else None
    if held is not grip:
        draw_state.grip = held
    draw_list = imgui.get_window_draw_list()
    imgui.dummy(width, high)
    if not items:
        draw_list.add_text(PAD, SPACE * 0.5, DIM, 'Empty')
    largest = max(items.values(), default=0)
    full = max(held[2], largest) if held else room(largest)     # steady under the pointer
    for at, (key, value) in enumerate(items.items()):
        top, number = at * step, str(value)
        part(key, 0.0, top, width, tall)
        right = width - PAD - imgui.calc_text_size(number).x
        draw_list.add_rect_filled(0.0, top, width, top + tall, TRACK, ROUND)
        if value > 0:
            face = HELD if held and held[0] == key else BAR
            draw_list.add_rect_filled(0.0, top, width * value / full, top + tall, face, ROUND)
        draw_list.push_clip_rect(0.0, top, right - PAD, top + tall, True)
        draw_list.add_text(PAD, top + SPACE * 0.5, TEXT, str(key))
        draw_list.pop_clip_rect()
        draw_list.add_text(right, top + SPACE * 0.5, TEXT, number)
    return changed, input_value


if __name__ == '__main__':
    STOCK = {'bolts': 12, 'nuts': 12, 'gears': 7, 'belts': 12, 'pins': 3}

    @os_window(name='Shelf', app_id='meltygui-pairs-author-a', width=320, height=200, min_width=160, min_height=80)
    def app(width=None):
        shelf(STOCK, left=PAD, top=PAD, width=width - 2.0 * PAD)
