"""Wish after examples/text.py: set a caption apart from the caller, without a new parameter.

    .venv/bin/python examples/text_dim.py

`tint=` (every `@gui` call has it) gives the text a background of its own; `style(effect=...)`
then reaches that fill. Text itself has no fill, so an effect alone leaves it as it was (the
first caption). Narrow the window: every block still rewraps.
"""
from meltygui import gui, os_window, style
from meltygui.rust import draw_text

CARD = (0.10, 0.16, 0.24)                       # the callout's fill, extended sRGB
FADE = style(effect='return color * 0.5;')      # any premultiplied colour formula

TEXT = ('The blocks below are the same view as this paragraph. Only the caller differs: '
        'a tint, a style effect, or both.')


@gui(scroll=True)
def page():
    draw_text(TEXT, name='paragraph')
    with FADE:
        draw_text('Effect alone: text has no fill to reach.', name='effect')
    draw_text('Tint: a callout behind wrapped text, as high as its lines.', name='tint', tint=CARD)
    with FADE:
        draw_text('Tint and effect: the card fades, the text stays.', name='both', tint=CARD)


@os_window(name='draw_text callout', width=520, height=300, app_id='meltygui-text-dim')
def app():
    page()
