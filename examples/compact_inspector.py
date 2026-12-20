"""A compact inspector: every control wraps to what it shows, in a window shorter than its lists.

    .venv/bin/python examples/compact_inspector.py

Each row is a label and a value view called with `width=None`, so it is as wide as its value.
The colormap list has more rows than the window: open it and scroll to the last ones. The
values are kept in Inspector.pkl beside this file.
"""
from meltygui import imgui, os_window, save
from meltygui.rust import draw_bool, draw_dropdown, draw_float, draw_int, draw_str

# Levers: the choices and the window size.
COLORMAPS = ('Viridis', 'Magma', 'Inferno', 'Plasma', 'Cividis', 'Turbo', 'Twilight', 'Rocket', 'Mako',
             'Flare', 'Crest', 'Icefire', 'Vlag', 'Coolwarm', 'Spectral', 'Halftone', 'Thermal')
AXES = ('x', 'y', 'z', 'time')


@save
class Inspector:
    name = 'density'
    axis = 'x'
    colormap = 'Viridis'
    steps = 64
    gain = 1.5
    log = False


def field(label):
    imgui.text(label)
    imgui.same_line(64.0)


@os_window(name='Compact inspector', app_id='meltygui-compact-inspector', width=260, height=220)
def compact_inspector():
    field('name')
    _, Inspector.name = draw_str(Inspector.name, name='name', width=None)
    field('axis')
    _, Inspector.axis = draw_dropdown(Inspector.axis, choices=AXES, name='axis', width=None)
    field('colors')
    _, Inspector.colormap = draw_dropdown(Inspector.colormap, choices=COLORMAPS, name='colors', width=None)
    field('steps')
    _, Inspector.steps = draw_int(Inspector.steps, name='steps', width=None)
    field('gain')
    _, Inspector.gain = draw_float(Inspector.gain, name='gain', width=None)
    field('log')
    _, Inspector.log = draw_bool(Inspector.log, name='log', width=None)

