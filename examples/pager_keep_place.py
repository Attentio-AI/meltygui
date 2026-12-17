"""pager.py, but a change of page size keeps the result you were looking at on screen.

    .venv/bin/python examples/pager_keep_place.py

In pager.py, page 11 at 8 a page shows result 81; at 16 a page the pager holds 11 to 7 and
shows result 97. Here the page follows the first result in view instead. Compare the two.
"""
from meltygui import os_window, save
from meltygui.rust import draw_pager, draw_stepper, draw_str
from pager import WORDS


@save
class Place:
    query = ''
    page = 1
    per_page = 8
    anchor = 0                                    # index of the result the reader is at


def pager_keep_place():
    """The root: like pager.py's, with the page recomputed from the first shown result."""
    _, Place.query = draw_str(Place.query, name='query', width=1e8)
    hits = [word for word in WORDS if Place.query.lower() in word]
    resized, per = draw_stepper(max(1, Place.per_page), name='per_page', width=160.0)
    Place.per_page = per = max(1, per)
    if resized:
        Place.page = Place.anchor // per + 1      # the page that holds the result you were at
    paged, Place.page = draw_pager(Place.page, name='pages', total=-(-len(hits) // per))
    if paged:
        Place.anchor = (Place.page - 1) * per     # only a page move sets the place, so resizes don't drift
    first = (Place.page - 1) * per
    for word in hits[first:first + per]:
        draw_str(word, key=word, editable=False, width=1e8)
    if not hits:
        draw_str('No matches', name='empty', editable=False, width=1e8)


if __name__ == '__main__':
    os_window(min_width=320, min_height=240)(pager_keep_place)
