"""switcher.py with an undo for closing: Reopen brings back the notes closed last, newest first.

    .venv/bin/python examples/switcher_reopen.py

A note leaves `open` only through the switcher's cross, so a current note that is no longer open
was just closed. The notes are copied from switcher.py: importing it would open its window too.
Kept in Notebook.pkl beside this file, the closed stack included.
"""
from meltygui import imgui, os_window, save
from meltygui.rust import draw_button, draw_switcher, draw_text

NOTES = {
    'n1': ('Groceries', 'Milk, eggs, the good bread from the corner bakery.'),
    'n2': ('Ideas', 'A tensor view that follows the cursor through a derivative.'),
    'n3': ('Groceries', 'For the weekend: lemons, rice, coffee beans.'),
    'n4': ('Reading', 'Chapter four of the rendering book, then the HDR notes.'),
}


def title(note):
    return NOTES[note][0]


@save
class Notebook:
    open = list(NOTES)
    current = 'n1'
    closed = []


@os_window
def switcher_reopen():
    reopen, _ = draw_button(f'', width=None)       # Font Awesome "undo-alt"
    if reopen and Notebook.closed:
        Notebook.current = Notebook.closed.pop()
        Notebook.open.append(Notebook.current)
    imgui.same_line()
    was = Notebook.current
    _, Notebook.current = draw_switcher(Notebook.current, options=Notebook.open, label=title)
    if was in NOTES and was not in Notebook.open:
        Notebook.closed.append(was)
    if Notebook.current in NOTES:
        draw_text(NOTES[Notebook.current][1])
