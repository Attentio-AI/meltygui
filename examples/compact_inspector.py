"""A compact inspector: each property is a label and a control sized to its value.

    .venv/bin/python examples/compact_inspector.py

Every control wraps (`width=None, height=None`), so each row is as wide as what it shows.
Type a longer name and its field grows. Open Palette: the window is shorter than its
choices, so wheel down to reach the last ones. Values are kept in Inspected.pkl beside this file.
"""
from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_bool, draw_button, draw_dropdown, draw_float, draw_int, draw_str

# Levers: label column and spacing in logical pixels, the palette's length.
LABEL = 84.0
GAP = 6.0
PALETTES = ('Dusk', 'Ember', 'Glacier', 'Moss', 'Ink', 'Neon', 'Sepia', 'Tide', 'Aurora', 'Clay',
            'Slate', 'Coral', 'Graphite', 'Saffron', 'Halftone', 'Thermal')


START = dict(name='probe', visible=True, steps=12, gain=0.75, axis='x', palette='Dusk')


@save
class Inspected:
    name = START['name']
    visible = START['visible']
    steps = START['steps']
    gain = START['gain']
    axis = START['axis']
    palette = START['palette']


def field(label):
    imgui.dummy(0.0, GAP)
    imgui.text(label)
    imgui.same_line(LABEL)


@gui(height=None)
def inspector():
    wrap = dict(width=None, height=None)
    field('Name')
    _, Inspected.name = draw_str(Inspected.name, **wrap)
    field('Visible')
    _, Inspected.visible = draw_bool(Inspected.visible, **wrap)
    field('Steps')
    _, Inspected.steps = draw_int(Inspected.steps, **wrap)
    field('Gain')
    _, Inspected.gain = draw_float(Inspected.gain, **wrap)
    field('Axis')
    _, Inspected.axis = draw_dropdown(Inspected.axis, choices=('x', 'y', 'z'), key='axis', **wrap)
    field('Palette')
    _, Inspected.palette = draw_dropdown(Inspected.palette, choices=PALETTES, key='palette', **wrap)
    imgui.dummy(0.0, GAP)
    reset, _ = draw_button('Reset', **wrap)
    if reset:
        for key, value in START.items():
            setattr(Inspected, key, value)


@os_window(name='Compact inspector', app_id='meltygui-compact-inspector', width=300, height=300)
def app():
    inspector(left=8.0, top=8.0)

