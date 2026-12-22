"""Links: one ordinary dict in two `draw_any` panes and a custom view between them.

    .venv/bin/python examples/gui_links.py

Hover a row or a slider: a ribbon joins every place that shows the same item. `gain`, `bias` and
`nested.gain` hold the same number and stay apart: a link is by the place, never by the value.
The dict views link their rows themselves. The custom view says what it shows in one line, `link(of)`.
"""
from meltygui import columns, gui, imgui, os_window
from meltygui.rust import draw_any, link, place

settings = {'gain': 0.5, 'bias': 0.5, 'steps': 12, 'mode': 'fast',
            'nested': {'gain': 0.5, 'tint': (0.2, 0.5, 0.9), 'sizes': [3, 3, 7]}}


@gui(height=34)
def slider(input_value: float, of=None, width=0.):
    """A custom view of one number. `of` is the token of what it shows."""
    link(of)
    imgui.push_item_width(width)
    changed, value = imgui.slider_float('##value', input_value, 0., 1.)
    imgui.pop_item_width()
    return changed, value


@gui
def sliders(input_value: dict):
    """Three of them in flow: two items of the dict and one of the dict inside it."""
    changed = False
    for at, (holder, key) in enumerate(((input_value, 'gain'), (input_value, 'bias'), (input_value['nested'], 'gain'))):
        edited, holder[key] = slider(holder[key], of=place(holder, key), key=at)
        changed |= edited
    return changed, input_value


@os_window(name='Links', app_id='meltygui-gui-links', width=1180, height=420)
def app(split: list):
    with columns(('left', 'custom', 'right'), sizes=split if len(split) == 3 else (420, 300, None)) as panes:
        with panes.cell('left'):
            draw_any(settings, name='left', expand=2)
        with panes.cell('custom'):
            sliders(settings)
        with panes.cell('right'):
            draw_any(settings, name='right', expand=2)
        split[:] = panes.sizes()
