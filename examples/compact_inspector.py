"""A small inspector whose controls wrap to their content, and a dropdown longer than its window.

    .venv/bin/python examples/compact_inspector.py

Each row puts wrapped controls (`width=None`) side by side with `imgui.same_line()`.
Open the palette dropdown and scroll: the list is taller than the window. Make the window
narrower or shorter to see the rows wrap and the list scroll.
"""
from meltygui import imgui, os_window, save
from meltygui.rust import draw_bool, draw_button, draw_dropdown, draw_float, draw_int, draw_str

PALETTES = (
    'Viridis', 'Magma', 'Inferno', 'Plasma', 'Cividis', 'Turbo', 'Twilight', 'Ice', 'Fire', 'Ocean',
    'Terrain', 'Rainbow', 'Spectral', 'Coolwarm', 'Seismic', 'Gray', 'Bone', 'Copper', 'Pink',
    'Spring', 'Summer', 'Autumn', 'Winter', 'Halftone', 'Thermal')
SIDES = ('North', 'East', 'South', 'West')


@save
class Inspector:
    name = 'probe'
    visible = True
    steps = 12
    gain = 0.75
    palette = 'Viridis'
    side = 'North'


@os_window(name='compact inspector', app_id='meltygui-compact-inspector', width=340, height=220)
def inspector():
    imgui.text('name')
    imgui.same_line()
    _, Inspector.name = draw_str(Inspector.name, name='name', width=None, height=None)
    imgui.same_line()
    _, Inspector.visible = draw_bool(Inspector.visible, name='visible', width=None, height=None)

    imgui.text('steps')
    imgui.same_line()
    _, Inspector.steps = draw_int(Inspector.steps, name='steps', width=None, height=None)
    imgui.same_line()
    imgui.text('gain')
    imgui.same_line()
    _, Inspector.gain = draw_float(Inspector.gain, name='gain', width=None, height=None)

    imgui.text('side')
    imgui.same_line()
    _, Inspector.side = draw_dropdown(Inspector.side, name='side', choices=SIDES, width=None, height=None)
    imgui.same_line()
    if draw_button('Reset', name='reset', width=None, height=None)[0]:
        Inspector.side, Inspector.palette = SIDES[0], PALETTES[0]

    imgui.text('palette')
    imgui.same_line()
    _, Inspector.palette = draw_dropdown(Inspector.palette, name='palette', choices=PALETTES, height=None)

