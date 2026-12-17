"""A pager over a set of results that changes as you type.

    .venv/bin/python examples/pager.py

Type in the search field: the matches shrink or grow and the pager's count follows, holding the
page to the last one that still exists. `<` and `>` step a page, a click on the number types one.
The stepper sets how many results a page holds. `Search` is kept in Search.pkl beside this file.
"""
from itertools import product

from meltygui import imgui, os_window, save
from meltygui.rust import draw_pager, draw_stepper, draw_str

PAD = 8.0
WORDS = tuple(f'{a} {b}' for a, b in product(
    ('amber', 'azure', 'coral', 'ivory', 'jade', 'lilac', 'olive', 'onyx', 'ruby', 'teal'),
    ('badger', 'crane', 'falcon', 'gecko', 'heron', 'lynx', 'otter', 'raven', 'tapir', 'wren')))


@save
class Search:
    query = ''
    page = 1
    per_page = 8


def pager():
    """The root: search field, page size, pager, then this page's results."""
    imgui.set_cursor_pos((PAD, PAD))
    _, Search.query = draw_str(Search.query, name='query', width=1e8)
    hits = [word for word in WORDS if Search.query.lower() in word]
    _, Search.per_page = draw_stepper(max(1, Search.per_page), name='per_page', width=160.0)
    per = max(1, Search.per_page)
    _, Search.page = draw_pager(Search.page, name='pages', total=-(-len(hits) // per))
    first = (Search.page - 1) * per
    for index, word in enumerate(hits[first:first + per]):
        draw_str(word, key=word, editable=False, width=1e8)
    if not hits:
        draw_str('No matches', name='empty', editable=False, width=1e8)


if __name__ == '__main__':
    os_window(min_width=320, min_height=240)(pager)     # registered here, so importing opens nothing
