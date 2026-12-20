"""A narrow inspector: each value wraps to its own width, and a long palette list scrolls.

    .venv/bin/python examples/compact_inspector.py

Open the palette and scroll to Thermal. Clear the name to see an empty field.
Levers: MARGIN and GAP space the rows, LABEL is the value column, PALETTES the list, the window size below.
"""
from meltygui import imgui, os_window, save
from meltygui.rust import draw_bool, draw_dropdown, draw_float, draw_int, draw_str

MARGIN, GAP, LABEL = 10.0, 3.0, 74.0
PALETTES = ('Ink', 'Slate', 'Dusk', 'Ember', 'Moss', 'Tide', 'Frost', 'Sand', 'Rust', 'Plum',
            'Neon', 'Pastel', 'Sepia', 'Mono', 'Halftone', 'Thermal')


@save
class Lamp:
    name = 'Desk lamp'
    on = True
    count = 3
    gain = 0.75
    palette = 'Dusk'


def label(text):
    imgui.dummy(0.0, GAP)
    imgui.set_cursor_pos_x(MARGIN)
    imgui.text_unformatted(text)
    imgui.same_line(LABEL)


@os_window(name='Compact inspector', app_id='meltygui-compact-inspector', width=300, height=240)
def compact_inspector():
    label('name')
    _, Lamp.name = draw_str(Lamp.name, name='name', width=None)
    label('on')
    _, Lamp.on = draw_bool(Lamp.on, name='on', width=None)
    label('count')
    _, Lamp.count = draw_int(Lamp.count, name='count', width=None)
    label('gain')
    _, Lamp.gain = draw_float(Lamp.gain, name='gain', width=None)
    label('palette')
    _, Lamp.palette = draw_dropdown(Lamp.palette, name='palette', choices=PALETTES, width=None)
