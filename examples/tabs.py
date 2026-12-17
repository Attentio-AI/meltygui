"""Tabs: `draw_tabs` (meltygui/view/common/tabs_view.py) switching between open documents.

    .venv/bin/python examples/tabs.py

Two documents are titled `main.py`: each tab still picks its own. Under the strip, the active
document's description wraps at the window's width; narrow the window to see it reflow and the
tabs share the width. `Open.doc` is kept in Open.pkl beside this file.
"""
from dataclasses import dataclass

from meltygui import os_window, rows, save
from meltygui.rust import draw_tabs, draw_text
from meltygui.view.common.value_view import box_row

PAD = 8.0                       # the inset of the strip and the text; a fixed row holds it on both sides


@dataclass(frozen=True)
class Doc:
    path: str
    about: str


DOCS = (
    Doc('app/main.py', 'The app entry point. It builds the window, loads the saved session and hands '
                       'every pane its part of the model.'),
    Doc('tools/main.py', 'A command line tool of the same name: it renders a folder of scenes to images, '
                         'without a window, for the nightly comparison.'),
    Doc('README.md', 'How to install, run and extend the project, with the three commands a new '
                     'contributor needs on the first day.'),
    Doc('docs/DESIGN.md', 'Why the views are plain functions over values, and what a style may change '
                          'about them without the view knowing.')
)


def title(doc):
    """A tab's label: the file name alone, as editors show it."""
    return doc.path.rsplit('/', 1)[-1]


@save
class Open:
    doc = DOCS[0]


def tabs():
    with rows(('strip', 'body'), fixed=(box_row() + 2.0 * PAD, None), padding=PAD) as layout:
        with layout.cell('strip'):
            changed, Open.doc = draw_tabs(Open.doc, name='tabs', options=DOCS, label=title)
        with layout.cell('body'):
            draw_text(f'{Open.doc.path}\n\n{Open.doc.about}', name='about')


if __name__ == '__main__':
    os_window(width=560, height=260)(tabs)      # the size of a first launch; the user's is kept
