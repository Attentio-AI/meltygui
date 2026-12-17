"""Follow-up to tabs.py: tabs whose titles collide show their parent folder, the rest stay short.

    .venv/bin/python examples/tabs_distinct.py

The same documents and view as tabs.py (run that for the plain comparison); only `label`
differs: `distinct(DOCS)` builds it once, so the strip reads `app/main.py`, `tools/main.py`,
`README.md`, `DESIGN.md`. `Shown.doc` is kept in Shown.pkl beside this file.
"""
from collections import Counter

from meltygui import os_window, rows, save
from meltygui.rust import draw_tabs, draw_text
from meltygui.view.common.value_view import box_row

from tabs import DOCS, PAD, title


def distinct(options, short=title):
    """A label for `options`: `short` where it is unique, one more folder of the path where it is not."""
    counts = Counter(short(option) for option in options)

    def label(option):
        text = short(option)
        if counts[text] > 1:
            return '/'.join(option.path.rsplit('/', 2)[-2:])
        return text
    return label


LABEL = distinct(DOCS)          # a module constant, so the view's `label` argument never changes


@save
class Shown:
    doc = DOCS[0]


def tabs_distinct():
    with rows(('strip', 'body'), fixed=(box_row() + 2.0 * PAD, None), padding=PAD) as layout:
        with layout.cell('strip'):
            changed, Shown.doc = draw_tabs(Shown.doc, name='tabs', options=DOCS, label=LABEL)
        with layout.cell('body'):
            draw_text(f'{Shown.doc.path}\n\n{Shown.doc.about}', name='about')


if __name__ == '__main__':
    os_window(width=560, height=260)(tabs_distinct)
