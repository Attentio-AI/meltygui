"""Browse open notes: press a tab to switch, wheel to read the long one.

    .venv/bin/python examples/documents.py

`Desk` (a @save class, kept in Desk.pkl beside this file) remembers the open IDs and the current one.
Each note also keeps its own scroll position. NOTES is the caller's store: draw_documents only sees
IDs, `title(id)` and `text(id)`.
"""
from meltygui import os_window, save
from meltygui.rust import draw_documents

LOREM = ('Gradients flow backwards through the graph, one vector-Jacobian product per node. '
         'A tensor of shape (batch, channel, depth, height, width) changes with respect to each input '
         'along every axis at once, and the question is which slice to look at. ')

NOTES = {
    'plan': ('Plan', 'Read the derivative of the volume with respect to the camera.\n\n'
                     'Then compare two steps of the optimizer side by side.'),
    'log': ('Training log', '\n\n'.join(f'Step {i}: loss {1 / (i + 1):.5f}. ' + LOREM * (1 + i % 3)
                                        for i in range(2000))),
    'empty': ('Empty note', ''),
    'same': ('Plan', 'A second note with the same title: the ID, not the caption, tells them apart.'),
}


def title(id):
    return NOTES[id][0]


def text(id):
    return NOTES[id][1]


@save
class Desk:
    open = ['plan', 'log', 'empty', 'same']
    current = 'plan'


@os_window
def documents():
    _, Desk.current = draw_documents(Desk.current, options=Desk.open, label=title, content=text)

