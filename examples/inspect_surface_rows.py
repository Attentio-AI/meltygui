"""Right-click a row: its inputs come from a loop, a helper with a clamp and a nested dict.

    .venv/bin/python examples/inspect_surface_rows.py

The surface-owned inspection (meltygui/core/input/inspection.py) on code it cannot read in full.
Try: drag `top=at * step` of the third row. The loop's `at` is not read from the code, so the
value is solved by what the app does: `LEAST` is nudged first, seen to change nothing while the
scaled height is larger, put back, and `Look.scale` is moved until the row stands where the drag
says. Open `top from` for the places and the rates that were seen. `tint=Look.tint` is shared by
every row; `height=step - space()` is read in full and solved on the layout tape.
Edits are written into this file.
"""
import meltygui
from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_any


@save(to_code=True)
class Look:
    metrics = {'row': {'space': 6.0}}
    scale = 1.25
    tint = (0.2, 0.5, 0.95)


LEAST = 20.0                    # a row is never lower than this
NAMES = ['Kick', 'Snare', 'Hat', 'Clap']


@gui(width=None, height=None)
def draw_inspection_popover_fintents(input_value: dict):
    return draw_any(input_value, expand=1, width=None, height=None)


meltygui.inspection_gui(draw_inspection_popover_fintents)


def space():
    return Look.metrics['row']['space']


def pitch():
    return max(LEAST, 24.0 * Look.scale) + space()


@gui
def row(input_value: str, tint: tuple = (1.0, 1.0, 1.0), width=0.0, height=0.0):
    paint = imgui.get_window_draw_list()
    paint.add_rect_filled(0, 0, width, height, (0.07, 0.08, 0.1), 5)
    paint.add_text(10, (height - imgui.get_text_line_height()) * 0.5, tint, input_value)


@gui(height=220)
def rows(input_value: list, width=0.0):
    step = pitch()
    for at, name in enumerate(input_value):
        row(name, key=name, tint=Look.tint, left=0.0, top=at * step, width=width, height=step - space())


@os_window(width=560, height=420)
def drums():
    rows(NAMES)
