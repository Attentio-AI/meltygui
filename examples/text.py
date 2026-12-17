"""draw_text in a stack of controls: drag the divider and the paragraphs rewrap, pushing what is under them down.

    .venv/bin/python examples/text.py

The left pane is the plain view; the right pane styles the same calls from the caller (font, size,
weight, an HDR colour). `Reflow` keeps the divider and the gain in Reflow.pkl beside this file.
"""
from meltygui import columns, gui, os_window, save, style
from meltygui.rust import draw_button, draw_float, draw_text

PARAGRAPH = ('Long text wraps at the width of its pane. Narrow the pane and the lines rewrap; '
             'the view grows taller and the controls stacked under it move down with it.')
GLOW = (1.6, .75, .25, 1.)                  # an HDR orange: above 1.0 on a wide gamut display
QUIET = (.6, .65, .72, 1.)                  # a caption


@save
class Reflow:
    split = []                              # the pane widths, kept across runs
    gain = .5


@gui(scroll=True)
def pane(input_value: str):
    draw_text('Reflow', name='title')
    draw_text(input_value, name='body')
    reset, _ = draw_button('Reset gain', name='reset', width=None)
    changed, gain = draw_float(Reflow.gain, name='gain')
    Reflow.gain = 0. if reset else gain
    draw_text('A caption under the field, as long as it needs to be to wrap twice in a narrow pane.',
              name='caption', color=QUIET)


@gui(scroll=True)
def styled(input_value: str):
    with style(font_size=6, weight=700):
        draw_text('Reflow', name='title', color=GLOW)
    with style(font='JetBrains Mono', font_size=-1, margin=(8, 4, 8, 4), background=(.05, .05, .1, 0.)):
        draw_text(input_value, name='body')
    draw_button('Reset gain', name='reset', width=None)
    draw_text(input_value, name='nowrap', wrap=False, color=QUIET)


def text():
    with columns(('plain', 'styled'), sizes=Reflow.split or None, mins=80, padding=8) as panes:
        with panes.cell('plain'):
            pane(PARAGRAPH, name='plain')
        with panes.cell('styled'):
            styled(PARAGRAPH, name='styled')
        Reflow.split = list(panes.sizes())


if __name__ == "__main__":
    os_window(text, min_width=240, min_height=200)
