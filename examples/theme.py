"""Edit the theme on the left. Open the album's color chip and drag above white."""
from meltygui import columns, effects, gui, imgui, os_window, style
from meltygui.rust import draw_any


class Dusk:
    radius = 12
    margin = 4
    font_size = 2.0
    background = (0.04, 0.08, 0.16)
    effect = effects.shadow(blur=6, strength=0.4)


album = {"Title": "Night radio", "Artist": "West End", "Year": 2025,
         "Favorite": True, "Color": (1.22, 0.46, 0.13)}


@gui(height=None)
def cover(input_value: dict, width=0.):
    ink = imgui.get_window_draw_list()
    ink.add_rect_filled(0, 0, width, 168, (0.05, 0.06, 0.10), 8)
    for i in range(6):
        ink.add_circle(width / 2 + (i - 2.5) * 16, 68, 44, input_value["Color"], 64, 3)
    ink.add_text(16, 130, (1., 1., 1.), input_value["Title"])
    imgui.dummy(width, 168)


@os_window
def theme():
    controls, preview = columns(2, mins=(200, 250))
    with controls:
        draw_any(Dusk)
    with preview, style(Dusk):
        cover(album)
        draw_any(album)
