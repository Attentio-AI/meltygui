"""One dict in three views that were not written for each other.

    .venv/bin/python examples/links_values.py

`draw_any(DATA)` shows all of it, `draw_any(DATA["training"])` one part, and `bars` is a view of
this file that draws the numbers of the schedule. None of them has code for links: each view
call already says which item of which container it shows (core/rendering/places.py). Move over
a row or a bar to see the same number in the other views. Close `training` on the left: the
link then ends on the closed row. Hold Alt or the middle button to bring the other rows level.
"""
from meltygui import columns, gui, imgui, os_window, rows
from meltygui.rust import draw_any

DATA = {
    "name": "melty",
    "enabled": True,
    "gain": 0.25,
    "window": {"width": 1280, "height": 720, "fullscreen": False},
    "training": {
        "rate": 0.5, "epochs": 12, "optimizer": "adamw",
        "schedule": {"warmup": 0.5, "decay": 0.98, "floor": 0.05, "cosine": True},
    },
    "notes": [0.5, 0.25, 0.125],
}
FILL = (0.16, 0.5, 0.86)         # a bar
TEXT = (0.86, 0.9, 0.95)         # its number
ROW = 28.0                       # height of a bar


@gui(listen=())
def bar(input_value: float, peak=1.0, width=0.0, height=0.0):
    """One number as a bar."""
    draw_list = imgui.get_window_draw_list()
    draw_list.add_rect_filled(0.0, 3.0, max(width * min(abs(input_value) / peak, 1.0), 3.0), height - 3.0, FILL, 3.0)
    draw_list.add_text(8.0, (height - imgui.get_text_line_height()) * 0.5, TEXT, f"{input_value:g}")


@gui
def bars(input_value: dict):
    """The numbers of a dict as bars, one view each."""
    numbers = {key: value for key, value in input_value.items() if type(value) in (int, float)}
    peak = max(map(abs, numbers.values()), default=1.0) or 1.0
    for key, value in numbers.items():
        bar(value, key=key, peak=peak, height=ROW)


@os_window(name="One dict, three views", app_id="meltygui-links-values", width=1100, height=640)
def app(split: list):
    with columns(("all", "parts"), sizes=split or None) as panes:
        with panes.cell("all"):
            draw_any(DATA, name="all", expand=3)
        with panes.cell("parts"):
            with rows(("training", "schedule")) as parts:
                with parts.cell("training"):
                    draw_any(DATA["training"], name="training", expand=1)
                with parts.cell("schedule"):
                    bars(DATA["training"]["schedule"])
        split[:] = panes.sizes()
