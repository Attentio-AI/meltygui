"""A compact inspector: each setting is a caption and a control as wide as its value.

    .venv/bin/python examples/compact_inspector.py

Every control wraps (`width=None`), so a row is as long as what it shows. Open `month` or
`palette`: the list is taller than the window. Scroll it with the wheel or walk it with the
arrow keys, and pick a row near the bottom. Resize the window shorter to make it scroll more.
"""
from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_bool, draw_dropdown, draw_float, draw_int, draw_str

MONTHS = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September',
          'October', 'November', 'December')
PALETTES = ('Slate', 'Dusk', 'Ember', 'Moss', 'Tide', 'Paper', 'Ink', 'Neon', 'Sepia', 'Frost',
            'Halftone', 'Thermal')


@save
class Inspector:
    name = 'melty'
    enabled = True
    retries = 3
    gain = 0.25
    month = 'November'
    palette = 'Slate'


def caption(text):
    imgui.text(text)
    imgui.same_line()


@os_window(name='compact inspector', app_id='meltygui-compact-inspector', width=300, height=240)
def app():
    caption('name')
    _, Inspector.name = draw_str(Inspector.name, width=None, name='name')
    caption('enabled')
    _, Inspector.enabled = draw_bool(Inspector.enabled, width=None, name='enabled')
    caption('retries')
    _, Inspector.retries = draw_int(Inspector.retries, width=None, name='retries')
    caption('gain')
    _, Inspector.gain = draw_float(Inspector.gain, width=None, name='gain')
    caption('month')
    _, Inspector.month = draw_dropdown(Inspector.month, choices=MONTHS, width=None, name='month')
    caption('palette')
    _, Inspector.palette = draw_dropdown(Inspector.palette, choices=PALETTES, width=None, name='palette')

