"""A compact inspector: every control wraps to its content, and a long dropdown scrolls in a short window.

    .venv/bin/python examples/compact_inspector.py

Each row is a label and a control at `width=None`. Edit a value and the control grows or shrinks with
it. Open `palette` near the bottom of the window: the list fits the room left and the wheel scrolls it.
Shrink the window to make the room smaller. The values persist in `Inspect.pkl` beside this file.
"""
from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_bool, draw_button, draw_dropdown, draw_float, draw_int, draw_str

PALETTES = ('Dusk', 'Dawn', 'Ember', 'Glacier', 'Moss', 'Ink', 'Neon', 'Sepia', 'Slate', 'Coral', 'Aurora',
            'Ash', 'Plasma', 'Viridis', 'Magma', 'Halftone', 'Thermal')
MODES = ('Fit', 'Fill')
LABEL = 76.0                    # the column the controls start at


@save
class Inspect:
    name = 'sample'
    visible = True
    steps = 12
    gain = 0.75
    mode = 'Fit'
    palette = 'Dusk'


def field(text):
    """A label, then the next call on the same line at the control column."""
    imgui.align_text_to_frame_padding()
    imgui.text(text)
    imgui.same_line(LABEL)


@gui
def inspector(width=0.0, height=0.0):
    field('name')
    _, Inspect.name = draw_str(Inspect.name, name='name', width=None)
    field('visible')
    _, Inspect.visible = draw_bool(Inspect.visible, name='visible', width=None)
    field('steps')
    _, Inspect.steps = draw_int(Inspect.steps, name='steps', width=None)
    field('gain')
    _, Inspect.gain = draw_float(Inspect.gain, name='gain', width=None)
    field('mode')
    _, Inspect.mode = draw_dropdown(Inspect.mode, name='mode', choices=MODES, width=None)
    field('palette')
    _, Inspect.palette = draw_dropdown(Inspect.palette, name='palette', choices=PALETTES, width=None)
    field('')
    reset, _ = draw_button('Reset', name='reset', width=None)
    if reset:
        Inspect.name, Inspect.steps, Inspect.gain = 'sample', 12, 0.75


@os_window(name='compact inspector', app_id='meltygui-compact-inspector', width=280, height=260, use_cache=False)
def app(width=None, height=None):
    inspector(name='inspector', left=8.0, top=8.0, width=width - 16.0, height=height - 16.0)
