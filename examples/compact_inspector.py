"""A compact inspector: each property is a label and a control as wide as its value.

    .venv/bin/python examples/compact_inspector.py

Every control wraps (`width=None`). The colormap list is longer than the
window: open it and scroll to Thermal at the end. To try another width
mode, change WIDTH to FILL or a number of pixels.
"""
from meltygui import imgui, os_window, save
from meltygui.rust import draw_bool, draw_dropdown, draw_float, draw_int, draw_str

COLORMAPS = ('Viridis', 'Magma', 'Inferno', 'Plasma', 'Cividis', 'Turbo', 'Twilight', 'Ocean', 'Terrain',
             'Copper', 'Bone', 'Spring', 'Winter', 'Halftone', 'Thermal')
WIDTH = None                    # the lever: None wraps, FILL (1e8) fills, a number is fixed
LABEL = 92.0                    # where the controls start


@save
class Probe:
    name = 'density'
    colormap = 'Viridis'
    steps = 64
    exposure = 1.25
    shaded = True


def label(text):
    imgui.text(text)
    imgui.same_line(LABEL)


@os_window(name='Compact inspector', app_id='meltygui-compact-inspector', width=300, height=200)
def compact_inspector():
    label('Name')
    _, Probe.name = draw_str(Probe.name, width=WIDTH)
    label('Colormap')
    _, Probe.colormap = draw_dropdown(Probe.colormap, choices=COLORMAPS, width=WIDTH)
    label('Steps')
    _, Probe.steps = draw_int(Probe.steps, width=WIDTH)
    label('Exposure')
    _, Probe.exposure = draw_float(Probe.exposure, width=WIDTH)
    label('Shaded')
    _, Probe.shaded = draw_bool(Probe.shaded, width=WIDTH)
