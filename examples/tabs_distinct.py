"""The tabs of examples/tabs.py, with a file name that two documents share told apart by its folder.

    .venv/bin/python examples/tabs_distinct.py

`options` is a dict {title: path} here: the strip shows the titles and returns the path.
Compare with examples/tabs.py, where both README tabs read the same.
"""
from collections import Counter

from meltygui import imgui, os_window
from meltygui.rust import draw_tabs, draw_text
from tabs import DOCUMENTS, PAD, Desk, short

NAMES = Counter(short(path) for path in DOCUMENTS)


def title(path):
    """The file name, and its folder when another document has the same name."""
    name = short(path)
    if NAMES[name] < 2:
        return name
    return f'{name}  {path.rsplit("/", 2)[-2]}'


TITLES = {title(path): path for path in DOCUMENTS}    # a module constant: one dict every run


def documents(width=None, height=None):
    imgui.set_cursor_pos((PAD, imgui.get_cursor_pos_y() + PAD))
    _, Desk.open = draw_tabs(Desk.open, name='tabs', options=TITLES, width=width - 2.0 * PAD)
    imgui.set_cursor_pos((PAD, imgui.get_cursor_pos_y() + PAD))
    draw_text(DOCUMENTS.get(Desk.open, ''), name='about', width=width - 2.0 * PAD)


if __name__ == '__main__':
    os_window(min_width=200, min_height=120, use_cache=False)(documents)
