"""A compact layer inspector: wrapped value views packed on lines, in a window too short for its lists.

    .venv/bin/python examples/compact_inspector.py

Each control takes its own width (`width=None`) and the next one follows with `imgui.same_line()`;
the last control on a line fills the rest. Open `colormap`: its 24 choices do not fit under the box,
so the list scrolls with the wheel and the pointer picks at any position. Arrows and Enter too.
Edits persist in Layer.pkl beside this file.
"""
from meltygui import imgui, os_window, save
from meltygui.rust import draw_bool, draw_dropdown, draw_float, draw_int, draw_str

COLORMAPS = ('Viridis', 'Magma', 'Inferno', 'Plasma', 'Cividis', 'Turbo', 'Gray', 'Bone', 'Copper', 'Pink',
             'Hot', 'Cool', 'Spring', 'Summer', 'Autumn', 'Winter', 'Ocean', 'Terrain', 'Rainbow', 'Jet',
             'Twilight', 'Seismic', 'Halftone', 'Thermal')
BLENDS = ('Over', 'Add', 'Multiply', 'Screen')


@save
class Layer:
    name = 'density'
    visible = True
    steps = 64
    opacity = 0.8
    colormap = 'Viridis'
    blend = 'Over'
    note = ''


@os_window(name='compact inspector', app_id='meltygui-compact-inspector', width=380, height=220)
def inspector():
    # One line, every control wrapped: each is as wide as what it shows.
    _, Layer.visible = draw_bool(Layer.visible, width=None)
    imgui.same_line()
    _, Layer.name = draw_str(Layer.name, width=None)
    imgui.same_line()
    _, Layer.steps = draw_int(Layer.steps, width=None)
    imgui.same_line()
    _, Layer.opacity = draw_float(Layer.opacity, width=None)
    imgui.same_line()
    _, Layer.blend = draw_dropdown(Layer.blend, choices=BLENDS, width=None)
    # Caption first, then the control: wrapped, or filling what is left of the line.
    imgui.text('colormap')
    imgui.same_line()
    _, Layer.colormap = draw_dropdown(Layer.colormap, choices=COLORMAPS, width=None)
    imgui.text('note')
    imgui.same_line()
    _, Layer.note = draw_str(Layer.note)
