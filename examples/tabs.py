"""Tabs over open documents: a press on a tab shows that document's description, wrapped to the window.

    .venv/bin/python examples/tabs.py

Two of the files are both `README.md`: each tab still opens its own. The open one is `Desk.open`
(Desk.pkl beside this file: try it on a copy in a folder of its own). Narrow the window: the tabs
shrink together and the description rewraps.
"""
from meltygui import imgui, os_window, save
from meltygui.rust import draw_tabs, draw_text

PAD = 8.0                       # room around the tabs and the text

# Lever: the documents, path -> description. A module constant, so the tabs see one tuple every run.
DOCUMENTS = {
    'docs/README.md': 'The guide for people using the library: how to install it, open a window and '
                      'draw a first view, with links to every chapter of the documentation.',
    'examples/README.md': 'A list of the examples, one line each, with the command that runs it and the '
                          'interaction worth trying first.',
    'meltygui/view/common/tabs_view.py': 'The tab strip itself: a row of choices where a press selects '
                                         'the value behind the tab, not its label.',
    'tests/test_tabs_view.py': 'Presses on two tabs that share a label, and the width of a strip that wraps.',
}
FILES = tuple(DOCUMENTS)


def short(path):
    """A tab's title: the file name alone."""
    return path.rsplit('/', 1)[-1]


@save
class Desk:
    open = FILES[0]


def documents(width=None, height=None):
    imgui.set_cursor_pos((PAD, imgui.get_cursor_pos_y() + PAD))
    _, Desk.open = draw_tabs(Desk.open, name='tabs', options=FILES, label=short, width=width - 2.0 * PAD)
    imgui.set_cursor_pos((PAD, imgui.get_cursor_pos_y() + PAD))
    draw_text(Desk.open, name='path', width=width - 2.0 * PAD, color=(.6, .7, .8, 1.))
    imgui.set_cursor_pos((PAD, imgui.get_cursor_pos_y() + PAD * 0.5))
    draw_text(DOCUMENTS.get(Desk.open, ''), name='about', width=width - 2.0 * PAD)


if __name__ == '__main__':
    os_window(min_width=200, min_height=120, use_cache=False)(documents)
