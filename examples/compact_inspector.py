"""A compact inspector: each row is a name and a control that wraps to its value.

    .venv/bin/python examples/compact_inspector.py

The window is short on purpose: open `colormap`, wheel down the list and pick the last one.
`Probe` is kept in Probe.pkl beside this file. Levers: LABEL is the name column, the window's
starting size is on `@os_window`.
"""
from meltygui import imgui, os_window, save
from meltygui.rust import draw_bool, draw_dropdown, draw_float, draw_int, draw_str

LABEL = 84.0
COLORMAPS = ['viridis', 'plasma', 'inferno', 'magma', 'cividis', 'twilight', 'turbo', 'gray', 'bone', 'pink',
             'spring', 'summer', 'autumn', 'winter', 'cool', 'hot', 'copper', 'ocean', 'terrain', 'rainbow',
             'jet', 'hsv', 'cubehelix', 'gnuplot', 'brg', 'flag', 'prism', 'Spectral', 'coolwarm',
             'RdYlBu (diverging, red to blue)']
DEVICES = ['cpu', 'cuda:0', 'cuda:1']


@save
class Probe:
    name = 'probe'
    enabled = True
    steps = 64
    gain = 0.75
    device = 'cpu'
    colormap = 'viridis'


def label(text):
    imgui.text(text)
    imgui.same_line(LABEL)


@os_window(name='Compact inspector', app_id='meltygui-compact-inspector', width=300, height=200)
def compact_inspector():
    label('name')
    _, Probe.name = draw_str(Probe.name, key='name', width=None)
    label('enabled')
    _, Probe.enabled = draw_bool(Probe.enabled, key='enabled', width=None)
    label('steps')
    _, Probe.steps = draw_int(Probe.steps, key='steps', width=None)
    label('gain')
    _, Probe.gain = draw_float(Probe.gain, key='gain', width=None)
    label('device')
    _, Probe.device = draw_dropdown(Probe.device, key='device', choices=DEVICES, width=None)
    label('colormap')
    _, Probe.colormap = draw_dropdown(Probe.colormap, key='colormap', choices=COLORMAPS, width=None)
