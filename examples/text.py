"""`draw_text` in a stack of controls: labels and a paragraph that wrap as the pane narrows.

    .venv/bin/python examples/text.py

Drag the divider left: the paragraph and the notes wrap and push the controls under them down.
Pick a colour on the right (above white keeps its brightness) and drag the size: both restyle the
text from this caller, the view is unchanged.
"""
from meltygui import columns, gui, os_window, save, style
from meltygui.rust import draw_button, draw_color_picker, draw_float
from meltygui.view.common.text_view import draw_text

PARAGRAPH = ('The PyTorch you would have written anyway should be enough to ask the question. '
             'This paragraph is one draw_text call that fills its pane: narrow the pane and it wraps, '
             'and everything below it moves down to make room.')


@save
class Page:
    split = [420.0, 300.0]
    gain = 0.5
    color = [1.4, 1.1, 0.5]          # extended Rec. 2020, above white
    size = 8.0


@gui
def page():
    """The stack: each call flows under the one before."""
    with style(font_size=lambda parent: parent + Page.size, weight=lambda: 700):
        draw_text('Text that wraps', name='heading')
    draw_text(PARAGRAPH, name='paragraph', color=tuple(Page.color))
    draw_text('Gain', name='gain label', width=None)
    _, Page.gain = draw_float(Page.gain, name='gain')
    reset, _ = draw_button('Reset gain', width=None)
    if reset:
        Page.gain = 0.5
    draw_text(f'Gain is {Page.gain:.3f}. A label under a control wraps too, '
              'so a long caption never clips at the edge.', name='notes')


@gui
def look():
    draw_text('Paragraph colour', name='colour label')
    _, Page.color = draw_color_picker(Page.color, name='colour', height=None)
    draw_text('Heading size', name='size label')
    _, Page.size = draw_float(Page.size, name='size')


@os_window
def text():
    with columns(('page', 'look'), sizes=Page.split or None, padding=8) as panes:
        with panes.cell('page'):
            page()
        with panes.cell('look'):
            look()
        Page.split[:] = panes.sizes()
