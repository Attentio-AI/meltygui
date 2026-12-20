"""Two panes that filter the parameters of a model as you type.

    .venv/bin/python examples/search_box.py

Type in either box: its list filters on every keystroke. A saved search under the box loads into
it, also while you are typing there. Clear empties it. The panes keep their own searches, and
both, with the split, are kept in Find.pkl beside this file.
"""
from meltygui import columns, gui, imgui, os_window, save
from meltygui.rust import draw_button, draw_search_box

# Levers: what is searched and the searches kept under each box.
NAMES = tuple(f'encoder.layer.{layer}.{part}.{kind}'
              for layer in range(6)
              for part in ('attention.query', 'attention.key', 'attention.value', 'attention.output', 'mlp.up', 'mlp.down')
              for kind in ('weight', 'bias'))
SAVED = ('attention', 'mlp', 'layer.3', 'bias')


@save
class Find:
    """Each pane's search and the split between them."""
    queries = {'left': '', 'right': 'value'}
    split = []


@gui(listen=())
def matches(input_value: str):
    """The names that hold the search, and how many."""
    needle = input_value.lower()
    found = [name for name in NAMES if needle in name]
    imgui.text(f'{len(found)} of {len(NAMES)}')
    for name in found:
        imgui.text(name)


@gui
def pane(input_value: str):
    """A search box, the saved searches and the list it filters."""
    _, query = draw_search_box(input_value, name='search')
    for text in SAVED:
        loaded, _ = draw_button(text, key=text, width=None)
        imgui.same_line()
        if loaded:
            query = text
    imgui.new_line()
    matches(query, name='matches', scroll=True)
    return query != input_value, query


@os_window
def search_box():
    with columns(tuple(Find.queries), sizes=Find.split or None, mins=200, padding=8) as panes:
        for side in Find.queries:
            with panes.cell(side):
                _, Find.queries[side] = pane(Find.queries[side], key=side)
        Find.split[:] = panes.sizes()
