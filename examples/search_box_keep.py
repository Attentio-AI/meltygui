"""search_box.py, plus a Keep button that saves the left pane's search into the toolbar.

    .venv/bin/python examples/search_box_keep.py

The follow-up to the plain example (still runnable beside it): type a search, press Keep, and it
is a button from then on. The kept searches are a `@save` list in `Kept.pkl` beside this file.
"""
from meltygui import columns, gui, imgui, os_window, rows, save
from meltygui.rust import draw_button

from search_box import PAD, Search, pane


@save
class Kept:
    searches = ['grad', 'sum']


@gui(listen=())
def kept(input_value: str, searches: list):
    """Keep, then a button per kept search: Keep adds `input_value`, a press on one returns it.
    Keep comes first so that a search it adds is drawn in the same run."""
    keep, _ = draw_button('Keep', name='keep', width=None)
    imgui.same_line(spacing=12.0)
    if keep and input_value and input_value not in searches:
        searches.append(input_value)
    picked = input_value
    for query in searches:
        pressed, _ = draw_button(query, key=query, width=None)
        imgui.same_line(spacing=4.0)
        if pressed:
            picked = query
    return picked != input_value, picked


def search_box_keep():
    with rows(('tools', 'body'), fixed=(40, None), padding=0) as frame:
        with frame.cell('tools'):
            loaded, query = kept(Search.queries['left'], searches=Kept.searches)
            if loaded:
                Search.queries['left'] = query
        with frame.cell('body'):
            with columns(('left', 'right'), sizes=Search.split or None, padding=PAD) as panes:
                for side in ('left', 'right'):
                    with panes.cell(side):
                        _, Search.queries[side] = pane(Search.queries[side], key=side)
                Search.split = panes.sizes()


if __name__ == '__main__':
    os_window(min_width=420, min_height=260)(search_box_keep)
