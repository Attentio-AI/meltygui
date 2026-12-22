"""Running views joined to the code that draws them.

    .venv/bin/python examples/gui_views_and_code.py

Hover a view on the left: a ribbon runs to its `def` in the editor. Hover a `def` in the editor: it
runs to every view that function draws. Nothing here asks for it: a function is its `def`
(meltygui/model/link_model.py), and the editor shows this file read only.
"""
import meltygui_imgui as imgui

from meltygui import Source, columns, gui, os_window
from meltygui.rust import draw_editor, draw_float

source = Source(__file__)
LEVELS = [0.2, 0.55, 0.9]
TINTS = ((0.9, 0.45, 0.15), (0.2, 0.55, 0.9), (0.35, 0.8, 0.45))


@gui(height=34)
def swatch(input_value: tuple, width=0., height=0.):
    imgui.get_window_draw_list().add_rect_filled(4., 4., width - 4., height - 4., (*input_value, 1.), 6.)


@gui(height=30)
def meter(input_value: float, width=0., height=0.):
    draw_list = imgui.get_window_draw_list()
    draw_list.add_rect_filled(4., 10., width - 4., height - 10., (.2, .2, .22, 1.), 4.)
    draw_list.add_rect_filled(4., 10., 4. + (width - 8.) * min(max(input_value, 0.), 1.), height - 10., (.3, .72, 1., 1.), 4.)


@gui
def panel(input_value: list):
    for index, tint in enumerate(TINTS):
        swatch(tint, key=index)
    changed = False
    for index, level in enumerate(input_value):
        meter(level, key=index)
        edited, level = draw_float(level, key=index, height=26)
        if edited:
            input_value[index], changed = level, True
    return changed, input_value


@os_window(name='Views and their code', app_id='meltygui-gui-views-and-code', width=1180, height=640)
def app(split: list):
    with columns(('views', 'code'), sizes=split or (300, None)) as panes:
        with panes.cell('views'):
            panel(LEVELS)
        with panes.cell('code'):
            draw_editor(source, editable=False)
        split[:] = panes.sizes()
