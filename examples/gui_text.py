"""`draw_text`: a label and a paragraph in a pane you can resize, styled from the caller.

    .venv/bin/python examples/gui_text.py

Drag the divider: the paragraph rewraps at the pane's width and the label stays as wide as its text.
Drag a number in the style editor on the left: the text on the right takes the new font, size,
weight and margin. The colour picker beside it sets the paragraph's colour (HDR, above 1.0 is
brighter than white). The split, the colour and the style are kept between runs.
"""
from meltygui import columns, gui, os_window, save, style
from meltygui.rust import draw_color, draw_text, style_editor

PARAGRAPH = ('The river turns north at the old railway bridge, then runs through the valley to the lake. '
             'In spring the meadows on both banks flood, and the path along the water moves up the slope.')


@save
class Prose:
    """The look of the text pane: style keywords, read by `style(Prose)`."""
    font_size = 2
    weight = 0
    margin = 0


@save
class Page:
    split = []
    color = (1.0, 0.92, 0.80)


@gui
def controls():
    style_editor(Prose)
    _, Page.color = draw_color(Page.color, name='color', width=1e8)


@gui
def prose(color: tuple):
    with style(font_size=6, weight=200):
        draw_text('The valley')
    draw_text(PARAGRAPH, color=color, width=1e8)
    draw_text('A label after the paragraph')


@os_window
def gui_text():
    with columns(('controls', 'text'), sizes=Page.split or None, mins=120, padding=8) as panes:
        with panes.cell('controls'):
            controls()
        with panes.cell('text'):
            with style(Prose):
                prose(Page.color)
        Page.split[:] = panes.sizes()
