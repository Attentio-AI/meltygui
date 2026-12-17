"""Open notes: tabs over the full text of the selected one (draw_documents, view/common/documents_view.py).

    .venv/bin/python examples/documents.py

Press a tab to switch notes, wheel through the long one, switch away and back: it is where you
left it. The selected note is kept between runs in Desk.pkl beside this file.
"""
from meltygui import os_window, save
from meltygui.rust import draw_documents

LONG = '\n'.join(f'{at + 1}. ' + 'A paragraph of the long note, long enough to wrap at a narrow window. ' * (1 + at % 4)
                 for at in range(3000))
NOTES = {
    'plan': ('Plan', 'Read the note beside the code.\n\nSwitch with the tabs above.'),
    'long': ('Long note', LONG),
    'empty': ('Empty', ''),
    'wide': ('One paragraph', 'word ' * 20000),
}
OPEN = tuple(NOTES)                 # the IDs, in tab order: one object, so the tabs stay cached


@save
class Desk:
    note = None                     # the selected ID; None shows the first


def title(note):
    return NOTES[note][0]


def content(note):
    return NOTES[note][1]


def documents(width=None, height=None):
    _, Desk.note = draw_documents(Desk.note, name='notes', options=OPEN, label=title, content=content)


if __name__ == '__main__':
    os_window(documents, use_cache=False)
