"""Review sketches for radio buttons, tabs and menus on MeltyGUI.

Run with Melty's Python. Start at review() for the caller.
These views are local to this example. Try Shift-click on the lower tabs.
"""
from os.path import basename

from meltygui import gui, imgui, os_window, save, style
from meltygui.core.input import mouse_cursor
from meltygui.rust import draw_button
from meltygui.view.common.choice_view import entries, extent, options
from meltygui.view.common.value_view import PAD, SLATE, box, box_row, look


@gui(height=None)
def draw_radio(input_value: object, choices=(), label=str, horizontal=False, cache=None):
    value = input_value
    for i, (text, choice) in enumerate(entries(choices, label)):
        if horizontal and i:
            imgui.same_line()
        caption = f"●  {text}" if choice == input_value else f"○  {text}"
        pressed, _ = draw_button(caption, key=str(choice), width=None)
        if pressed:
            value = choice
    if value == input_value:
        return False, input_value
    cache.wake_next(cache.current)
    return True, value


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


@gui(cursor=mouse_cursor.HAND, width=None, height=None, no_save=("shift",))
def draw_tab(input_value: str, selected=False, shift=False, draw_state=None,
             width=0.0, height=0.0, canvas=None, event=None):
    pressed = event.left_mouse_down()
    if pressed:
        draw_state.shift = event.shift

    if canvas.width is None:
        width = min(width, imgui.core._box_text(input_value).x + 2.0 * PAD)
    if canvas.height is None:
        height = min(height, box_row())
    imgui.dummy(width, height)

    colors = look(SLATE)
    face = colors.on if event.is_hovered() else colors.field
    ink = imgui.get_window_draw_list()
    y = box(ink, colors, width, height, face)
    ink.push_clip_rect(0.0, 0.0, width, height, True)
    ink.add_text(PAD, y, colors.text, input_value)
    if selected:
        ink.add_rect_filled(0.0, height - 2.0, width, height, colors.text)
    ink.pop_clip_rect()
    return pressed, input_value


@gui(height=None)
def draw_tabs(input_value: object, choices=(), label=str, cache=None):
    multiple = isinstance(input_value, list)
    changed = False
    value = input_value
    for i, (text, choice) in enumerate(entries(choices, label)):
        if i:
            imgui.same_line()
        active = choice in value if multiple else choice == value
        pressed, _, tab = draw_tab(text, key=str(choice), selected=active, return_extras=True)
        if pressed:
            changed, value = select(value, choice, tab.shift)

    if changed:
        # Earlier tabs drew the old selection. Refresh the strip once.
        cache.wake_next(cache.current)
    return changed, value


@gui(width=None, height=None)
def menu(input_value: dict, title=""):
    pressed, _ = draw_button(title, width=None)
    if not input_value:
        return False, input_value

    initial = None
    if pressed:
        width, height = extent(input_value)
        initial = {"left": 0.0, "top": imgui.get_cursor_pos_y(), "width": width, "height": height}
    return options(None, name="items", choices=input_value, popup=pressed,
                   initial=initial, movable=True, resizable=True, tint=(0.05, 0.07, 0.10, 1.0))


@gui(height=None)
def draw_menu_bar(input_value: dict):
    picked = False
    command = None
    for i, (title, items) in enumerate(input_value.items()):
        if i:
            imgui.same_line()
        chosen, leaf = menu(items, title=title, key=title)
        if chosen:
            picked = True
            command = leaf

    if not picked:
        return False, input_value
    if callable(command):
        command()
    return True, command


FILES = ("src/main.py", "tests/main.py", "README.md")
MODES = {"Source": "code", "Preview": "preview", "Both": "both"}


@save
class Review:
    mode = "code"
    path = FILES[0]
    compare = list(FILES[:2])  # noqa: RUF012 - @save keeps this list on the class.
    runs = 0


def run():
    Review.runs += 1


MENUS = {"File": {"Recent": {path: path for path in FILES}}, "Run": {"Run again": run}}


@os_window(width=488, height=300)
def review():
    picked, command = draw_menu_bar(MENUS)
    if picked and isinstance(command, str):
        Review.path = command

    imgui.dummy(0.0, 12.0)
    _, Review.mode = draw_radio(Review.mode, choices=MODES, horizontal=True)
    imgui.text(f"Mode    {Review.mode}")

    imgui.dummy(0.0, 12.0)
    _, Review.path = draw_tabs(Review.path, choices=FILES, label=basename, name="file")
    imgui.text(f"File    {Review.path}")

    imgui.dummy(0.0, 12.0)
    imgui.text("Compare")
    with style(inside={(draw_tabs, draw_tab): style(font_size=3, radius=4)}):
        draw_tabs(Review.compare, choices=FILES, name="compare")
    imgui.text(f"{Review.compare}")

    imgui.dummy(0.0, 12.0)
    imgui.text(f"Runs    {Review.runs}")
