"""Open notes as tabs: press one to read it, press the cross after the current one to close it.

    .venv/bin/python examples/switcher.py

Two notes are called "Groceries": the switcher tells them apart by ID. `Notes` is kept in
Notes.pkl beside this file, so the open notes and the current one survive a restart.
"""
from meltygui import os_window, save
from meltygui.rust import draw_button, draw_switcher, draw_text

NOTES = {
    'n1': ('Groceries', 'Milk, eggs, the good bread from the corner bakery.'),
    'n2': ('Ideas', 'A tensor view that follows the cursor through a derivative.'),
    'n3': ('Groceries', 'For the weekend: lemons, rice, coffee beans.'),
    'n4': ('Reading', 'Chapter four of the rendering book, then the HDR notes.'),
}


@save
class Notes:
    open = list(NOTES)
    current = 'n1'


def title(note):
    return NOTES[note][0]


@os_window
def switcher():
    _, Notes.current = draw_switcher(Notes.current, options=Notes.open, label=title)
    if Notes.current in NOTES:
        draw_text(NOTES[Notes.current][1])
    elif draw_button('Open all', width=None)[0]:
        Notes.open[:] = NOTES
        Notes.current = Notes.open[0]
