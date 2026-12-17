"""Two panes that each filter a list with `draw_search_box`, and saved searches loaded into them.

    .venv/bin/python examples/search_box.py

Type in either pane: its list filters on every key. Clear empties that pane. A saved search in
the toolbar loads into the left pane, even while you are typing there. The queries and the split
are kept in `Search.pkl` beside this file.
"""
from meltygui import columns, gui, imgui, os_window, rows, save
from meltygui.rust import draw_button, draw_search_box

# Levers: what is searched, the saved searches, sizes and colours.
WORDS = ('gradient', 'jacobian', 'hessian', 'divergence', 'curl', 'laplacian', 'norm', 'trace', 'determinant',
         'eigenvalues', 'softmax', 'logsumexp', 'cumsum', 'einsum', 'outer', 'kron')
SAVED = ('grad', 'sum', 'ian')
PAD = 8.0
TEXT = (0.92, 0.94, 0.96)
DIM = (0.60, 0.64, 0.70)


@save
class Search:
    queries = {'left': '', 'right': ''}
    split = []


@gui(listen=())
def found(input_value: str, width=0.0, height=0.0):
    """The words that hold `input_value`, one per line, and how many there are."""
    hits = [word for word in WORDS if input_value.lower() in word]
    draw_list = imgui.get_window_draw_list()
    step = imgui.get_text_line_height() + 4.0
    draw_list.add_text(PAD, 0.0, DIM, f'{len(hits)} of {len(WORDS)}')
    for at, word in enumerate(hits):
        draw_list.add_text(PAD, (at + 1) * step, TEXT, word)


@gui(listen=())
def saved(input_value: str):
    """The saved searches, one button each: a press returns that search."""
    picked = input_value
    for query in SAVED:
        pressed, _ = draw_button(query, key=query, width=None)
        imgui.same_line(spacing=4.0)
        if pressed:
            picked = query
    return picked != input_value, picked


@gui(listen=())
def pane(input_value: str):
    """A search box over the list it filters."""
    changed, query = draw_search_box(input_value, name='search', width=1e8)
    found(query, name='found', top=40.0)
    return changed, query


def search_box():
    with rows(('tools', 'body'), fixed=(40, None), padding=0) as frame:
        with frame.cell('tools'):
            loaded, query = saved(Search.queries['left'])
            if loaded:
                Search.queries['left'] = query
        with frame.cell('body'):
            with columns(('left', 'right'), sizes=Search.split or None, padding=PAD) as panes:
                for side in ('left', 'right'):
                    with panes.cell(side):
                        _, Search.queries[side] = pane(Search.queries[side], key=side)
                Search.split = panes.sizes()


if __name__ == '__main__':
    # The window opens when this module's top level returns (core/runtime/app.py, `_hook_main_return`).
    os_window(min_width=420, min_height=260)(search_box)
