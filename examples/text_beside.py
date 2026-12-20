"""Labels beside their controls: `draw_text(width=None)` first, then the control that fills the row.

    .venv/bin/python examples/text_beside.py

Narrow the window: each label keeps its width and the field gives up the room.
examples/text.py is the stacked version.
"""
from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_bool, draw_float, draw_str
from meltygui.view.common.text_view import draw_text


@save
class Form:
    gain = 0.5
    title = 'melty'
    live = True


@gui
def form():
    draw_text('Gain', width=None)
    imgui.same_line()
    _, Form.gain = draw_float(Form.gain, name='gain')
    draw_text('Title', width=None)
    imgui.same_line()
    _, Form.title = draw_str(Form.title, name='title')
    draw_text('Live', width=None)
    imgui.same_line()
    _, Form.live = draw_bool(Form.live, name='live')
    draw_text('A paragraph under the rows still fills and wraps at the window edge when it narrows.')


@os_window
def text_beside():
    form()
