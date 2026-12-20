"""A compact inspector: wrapped value controls beside their labels, and a long dropdown in a short window.

    .venv/bin/python examples/compact_inspector.py

The fields are kept in Inspector.pkl beside this file: try it on a copy in a folder of its own.

Each control is called with `width=None`, so it takes its own size and the label column stays
put. Open Colormap and wheel down to the last entry: the list fits the window and scrolls.
The last row is the same gain with the default width: it fills the rest of its line.
"""
from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_bool, draw_dropdown, draw_float, draw_int, draw_str

LABEL = 96.                     # lever: where the controls start
GAP = 4.                        # between rows
COLORMAPS = tuple(f'{name} {n}' for name in ('viridis', 'magma', 'inferno', 'plasma', 'cividis') for n in range(1, 9))
SPACES = {'Rec. 2020': 'rec2020', 'Display P3': 'p3', 'Linear sRGB': 'srgb-linear',
          'Log': {'ACEScct': 'acescct', 'LogC': 'logc'}}


@save
class Inspector:
    name = 'gradient'
    steps = 3
    gain = 1.0
    visible = True
    colormap = COLORMAPS[0]
    space = 'rec2020'


@gui(height=None)
def fields(input_value: Inspector):
    """One labelled row per field. A wrapped control after its label, so the label decides nothing."""
    item = input_value
    changed = False
    for label, attr, draw, extra in (('Name', 'name', draw_str, {}),
                                     ('Steps', 'steps', draw_int, {}),
                                     ('Gain', 'gain', draw_float, {}),
                                     ('Visible', 'visible', draw_bool, {}),
                                     ('Colormap', 'colormap', draw_dropdown, {'choices': COLORMAPS}),
                                     ('Space', 'space', draw_dropdown, {'choices': SPACES})):
        imgui.text(label)
        imgui.same_line(LABEL)
        edited, value = draw(getattr(item, attr), key=attr, width=None, height=None, **extra)
        if edited:
            setattr(item, attr, value)
            changed = True
        imgui.dummy(0., GAP)
    imgui.text('Gain, fill')
    imgui.same_line(LABEL)
    edited, value = draw_float(item.gain, key='fill', height=None)
    if edited:
        item.gain = value
        changed = True
    return changed, item


@os_window(name='Compact inspector', app_id='meltygui-compact-inspector', width=340, height=250, min_width=200,
           min_height=120)
def compact_inspector():
    panel(Inspector)


@gui(scroll=True)
def panel(input_value: Inspector):
    """A short window scrolls the fields; the wheel over an open list scrolls the list."""
    fields(input_value, left=10., top=10.)

