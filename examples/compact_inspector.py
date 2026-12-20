"""A compact inspector: each value in a wrapped control beside its label, and a long dropdown.

    .venv/bin/python examples/compact_inspector.py

Every control is called with `width=None`, so it is as wide as what it shows. The window is short
on purpose: open Colormap, wheel down the list and pick the last one. The values are kept in
Probe.pkl beside this file.
"""
from meltygui import imgui, os_window, save
from meltygui.rust import draw_bool, draw_dropdown, draw_float, draw_int, draw_str

# Levers: the label column and the window.
LABEL = 96.0
COLORMAPS = tuple(f'{name} {kind}' for kind in ('linear', 'diverging', 'cyclic', 'isoluminant')
                  for name in ('Fire', 'Ice', 'Moss', 'Dusk', 'Ink', 'Rust', 'Tide', 'Haze', 'Glow', 'Ash'))


@save
class Probe:
    name = 'gradient'
    visible = True
    steps = 32
    gain = 0.75
    colormap = COLORMAPS[0]


def label(text):
    imgui.text(text)
    imgui.same_line(LABEL)


@os_window(name='Compact inspector', app_id='meltygui-compact-inspector', width=300, height=200)
def compact_inspector():
    label('Name')
    _, Probe.name = draw_str(Probe.name, name='name', width=None)
    label('Visible')
    _, Probe.visible = draw_bool(Probe.visible, name='visible', width=None)
    label('Steps')
    _, Probe.steps = draw_int(Probe.steps, name='steps', width=None)
    label('Gain')
    _, Probe.gain = draw_float(Probe.gain, name='gain', width=None)
    label('Colormap')
    _, Probe.colormap = draw_dropdown(Probe.colormap, choices=COLORMAPS, name='colormap', width=None)
