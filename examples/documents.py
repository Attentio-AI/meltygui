"""Read open notes: pick one by its tab and read its whole text below.

    .venv/bin/python examples/documents.py

The notes are this checkout's docs and one long generated log. Switch tabs, scroll the log,
switch away and back: each note keeps its place. Resize the window and the text rewraps.
The open note is kept in `Desk.pkl` beside this file.
"""
from pathlib import Path

from meltygui import os_window, save
from meltygui.rust import draw_documents

DOCS = Path(__file__).resolve().parent.parent / 'docs'
LOG = 'log'
NOTES = (LOG, *sorted(str(path) for path in DOCS.glob('*.md')))
LINES = 5000                    # the log's length: push it to try a longer note


@save
class Desk:
    current = None


def title(note):
    return 'Training log' if note == LOG else Path(note).stem.replace('_', ' ').capitalize()


def read(note):
    if note == LOG:
        return '\n'.join(f'step {step}: loss {1 / (1 + step):.6f}, grad norm {step % 7 / 3:.3f}, '
                         f'lr {3e-4 * .999 ** step:.2e}' for step in range(LINES))
    return Path(note).read_text()


@os_window(name='Documents', app_id='meltygui-documents', width=760, height=560)
def documents():
    _, Desk.current = draw_documents(Desk.current, options=NOTES, label=title, content=read)

