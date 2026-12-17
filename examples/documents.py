"""Open notes: tabs to switch, the active note's whole text below.

    .venv/bin/python examples/documents.py

Press a tab to switch notes; scroll the long one ('Field log', 20 000 lines), switch away and back:
each note keeps its own place. The open note is kept in `Reading.pkl` beside this file.
"""
from meltygui import os_window, save
from meltygui.rust import draw_documents

NOTES = {
    'plan': ('Plan', 'Ship the reader.\n\n- tabs over the text\n- any length\n- one scroll per note'),
    'empty': ('Empty', ''),
    'log': ('Field log', '\n'.join(f'{at:>5}  sample {at % 7} read {at * 0.37:.2f} V, nominal.' for at in range(20_000))),
    'wide': ('A note with a long title', 'One long line that runs well past the width of the window ' * 12),
}
IDS = tuple(NOTES)


def title(id):
    return NOTES[id][0]


def text(id):
    return NOTES[id][1]


@save
class Reading:
    open = 'plan'


def notes(width=None, height=None):
    _, Reading.open = draw_documents(Reading.open, name='notes', options=IDS, label=title, content=text)


if __name__ == '__main__':
    os_window(notes)
