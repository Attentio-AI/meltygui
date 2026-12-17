"""The notebook with its open notes marked in the list: a variant of notebook.py, which stays as it is.

    .venv/bin/python examples/notebook_marked.py

An open note's row starts with MARK, so after any search the notes already open stand out among
the results, and searching for MARK itself lists only the open ones: the reading set, back in
one word. The rest is notebook.py, and so is its state (Notebook.pkl): run one of the two at a time.
"""
import notebook as base
from meltygui import os_window

MARK = '[open] '                # also what to search for to see only the open notes


def marked(opened):
    """A label that marks the notes in `opened`. One function per open set (`labels`): the list
    filters again only when the open notes change."""
    label = labels.get(opened)
    if label is None:
        held = frozenset(opened)

        def label(note):
            if note['at'] in held:
                return MARK + base.entry(note)
            return base.entry(note)
        labels.clear()
        labels[opened] = label
    return label


labels = {}
for at, note in enumerate(base.NOTES):
    note['at'] = at             # the label is a function of the record: it needs the number
base.listed = marked


if __name__ == '__main__':
    os_window(base.notebook, name='notebook marked', min_width=480, min_height=240)
