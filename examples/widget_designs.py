"""Review sketches for radio buttons, tabs and menus on MeltyGUI.

Run with Melty's Python. Start at review() for the caller.
Try Shift-click on the lower tabs.
"""
from os.path import basename

from meltygui import gui, imgui, os_window, save, style
from meltygui.rust import draw_button, draw_tab, draw_tabs
from meltygui.view.common.choice_view import entries, extent, options


@gui(height=None)
def draw_radio(input_value: object, choices=(), label=str, horizontal=False):
    value = input_value
    for i, (text, choice) in enumerate(entries(choices, label)):
        if horizontal and i:
            imgui.same_line()
        caption = f"●  {text}" if choice == input_value else f"○  {text}"
        pressed, _ = draw_button(caption, key=str(choice), width=None)
        if pressed:
            value = choice
    return value != input_value, value


@gui(width=None, height=None)
def menu(input_value: dict, title=""):
    pressed, _ = draw_button(title, width=None)
    if not input_value:
        return False, input_value

    initial = {}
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


# @os_window(width=488, height=300)
def review():
    picked, command = draw_menu_bar(MENUS)
    if picked and isinstance(command, str):
        Review.path = command

    imgui.dummy(0.0, 12.0)
    _, Review.mode = draw_radio(Review.mode, choices=MODES, horizontal=True)
    imgui.text(f"Mode    {Review.mode}")

    imgui.dummy(0.0, 12.0)
    _, Review.path = draw_tabs(Review.path, options=FILES, label=basename, name="file")
    imgui.text(f"File    {Review.path}")

    imgui.dummy(0.0, 12.0)
    imgui.text("Compare")
    with style(inside={(draw_tabs, draw_tab): style(font_size=3, radius=4)}):
        draw_tabs(Review.compare, options=FILES, name="compare")
    imgui.text(f"{Review.compare}")

    imgui.dummy(0.0, 12.0)
    imgui.text(f"Runs    {Review.runs}")
