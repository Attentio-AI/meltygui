"""`draw_text`: labels and paragraphs that rewrap as their pane narrows.

    .venv/bin/python examples/text.py

Drag the divider left: the paragraphs rewrap and the button and slider below them move with
the lines. Edit `Heading` and `Body` in the right pane: each is a style the caller wraps
around its text (`with style(Heading):`), written back into this file.
"""
from meltygui import Source, columns, gui, os_window, save, style
from meltygui.rust import draw_any, draw_button, draw_float, draw_text

INTRO = ('A paragraph fills its pane across and is as high as its lines. Narrow the pane and the '
         'words flow onto more lines; everything stacked below moves down to make room.')
NOTE = ('Labels pass width=None and stay as wide as their text until the pane is narrower than '
        'that, then they wrap too.')


@save(to_code=True)
class Heading:
    font_size = 8
    weight = 300


@save(to_code=True)
class Body:
    font_size = 0
    weight = 0


@save
class Mixer:
    gain = 0.5
    split = []


heading, body = Source(Heading), Source(Body)


@gui(scroll=True)
def page():
    with style(Heading):
        draw_text('Reflowing text', width=None)
    with style(Body):
        draw_text(INTRO, name='intro')
    if draw_button('Reset gain', width=None)[0]:
        Mixer.gain = 0.5
    draw_text('Gain', name='gain label', width=None)
    _, Mixer.gain = draw_float(Mixer.gain)
    with style(Body):
        draw_text(NOTE, name='note')


@gui(scroll=True)
def looks():
    draw_any(heading, name='heading', height=None)
    draw_any(body, name='body', height=None)


@os_window(name='draw_text', width=900, height=560, app_id='meltygui-text')
def app():
    with columns(('text', 'look'), sizes=Mixer.split or None, padding=8) as panes:
        with panes.cell('text'):
            page()
        with panes.cell('look'):
            looks()
        Mixer.split = panes.sizes()
