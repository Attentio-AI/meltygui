"""The trial's next idea: notes whose long lines wrap at the pane's width, as prose reads.

    .venv/bin/python examples/documents_wrapped.py

Same notes and call as examples/documents.py (the comparison, unchanged): here the text is
`draw_text` paragraphs in a scroll view instead of the read-only editor. Narrow the window and
'A note with a long title' rewraps. The cost: every paragraph is a view, so the 20 000 line log
declares 20 000 of them (the editor declares only the blocks on screen).
"""
from meltygui import gui, os_window, save
from meltygui.rust import draw_tabs, draw_text

from documents import IDS, text, title


@gui(scroll=True)
def page(input_value: str, width=0.0):
    for at, paragraph in enumerate(input_value.split('\n')):
        draw_text(paragraph or ' ', key=at, width=width)


@gui
def wrapped(input_value=None, options=(), label=str, content=str, width=0.0, height=0.0):
    picked, shown = draw_tabs(input_value, name='tabs', options=options, label=label, width=width)
    if shown is not None:
        page(content(shown), name='page', key=shown, width=width, height=1e8)
    return picked, shown


@save
class Wrapped:
    open = 'wide'


def notes(width=None, height=None):
    _, Wrapped.open = wrapped(Wrapped.open, name='notes', options=IDS, label=title, content=text)


if __name__ == '__main__':
    os_window(notes)
