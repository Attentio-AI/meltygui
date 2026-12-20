"""A compact inspector: every value control wraps its content (`width=None`) in a small window.

    .venv/bin/python examples/compact_inspector.py

Each control is as wide as what it shows. Open Style: the list has more rows than the window has
room for, so it fits the room and the wheel scrolls it. The values are `Inspector`
(Inspector.pkl beside this file).
"""
from meltygui import imgui, os_window, save
from meltygui.rust import draw_bool, draw_button, draw_dropdown, draw_float, draw_int, draw_str

# Levers: sizes in logical pixels, the style list.
PAD = 8.0
STYLES = ('Flat', 'Soft', 'Glass', 'Paper', 'Ink', 'Neon', 'Dusk', 'Dawn', 'Mono', 'Sepia',
          'Blueprint', 'Halftone', 'Thermal')


@save
class Inspector:
    name = 'Probe'
    visible = True
    steps = 12
    gain = 0.75
    style = 'Dusk'


def field(label):
    imgui.set_cursor_pos_x(PAD)
    imgui.text(label)
    imgui.same_line()


@os_window(name='Compact inspector', app_id='meltygui-compact-inspector', width=300, height=240,
           min_width=160, min_height=120, use_cache=False)
def compact_inspector():
    imgui.set_cursor_pos_y(imgui.get_cursor_pos_y() + PAD)
    field('Name')
    _, Inspector.name = draw_str(Inspector.name, name='name', width=None, height=None)
    field('Visible')
    _, Inspector.visible = draw_bool(Inspector.visible, name='visible', width=None, height=None)
    field('Steps')
    _, Inspector.steps = draw_int(Inspector.steps, name='steps', width=None, height=None)
    field('Gain')
    _, Inspector.gain = draw_float(Inspector.gain, name='gain', width=None, height=None)
    field('Style')
    _, Inspector.style = draw_dropdown(Inspector.style, name='style', choices=STYLES, width=None, height=None)
    imgui.set_cursor_pos_x(PAD)
    if draw_button('Reset', name='reset', width=None, height=None)[0]:
        Inspector.name, Inspector.visible, Inspector.steps, Inspector.gain, Inspector.style = (
            'Probe', True, 12, 0.75, 'Dusk')
