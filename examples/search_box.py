"""Two panes that filter one list as you type: `draw_search_box` (meltygui/view/common/search_box_view.py).

    .venv/bin/python examples/search_box.py

Try it on a copy of this file in a folder of its own, so `Search.pkl` lands there.
What to look at:
- Type in either pane: its list filters on every keystroke. Clear empties that pane's query only.
- The toolbar's saved searches load a query into the left pane from outside the box, also while
  you are typing in it.
- Both queries come back after a restart (`Search`, a `@save` class).
"""
from meltygui import columns, gui, imgui, os_window, rows, save
from meltygui.rust import draw_button, draw_search_box

# Levers: the list, the saved searches, sizes in logical pixels, colours.
WORDS = ('tensor', 'gradient', 'jacobian', 'hessian', 'voxel', 'raymarch', 'divergence', 'curl', 'laplacian',
         'softmax', 'einsum', 'gather', 'scatter', 'reduce', 'broadcast', 'stride', 'contiguous', 'autograd')
SAVED = ('grad', 'ian', 'sc')
PAD = 8.0
TEXT = (0.92, 0.94, 0.96)


@save
class Search:
    """The app's state, kept in Search.pkl beside this file: each pane's query and the divider."""
    left = ''
    right = 'ra'
    split = []


@gui(listen=())
def matches(input_value: str, height=0.0):
    """The words that hold the query, one a line."""
    draw_list = imgui.get_window_draw_list()
    step = imgui.get_text_line_height() + 4.0
    shown = [word for word in WORDS if input_value.lower() in word]
    for at, word in enumerate(shown):
        draw_list.add_text(PAD, at * step, TEXT, word)


@gui
def pane(input_value: str):
    """A search box over the words it lets through."""
    changed, query = draw_search_box(input_value, name='search', width=1e8)
    matches(query, name='matches', width=1e8, height=1e8)
    return changed, query


@gui(listen=())
def saved(input_value: tuple):
    """A button per saved search. Returns (True, query) for the one pressed."""
    picked = None
    for word in input_value:
        loaded, _ = draw_button(word, key=word, width=None)
        imgui.same_line(spacing=4.0)
        if loaded:
            picked = word
    return picked is not None, picked


def search_box():
    """The root: saved searches over two panes. Made a window under the main guard, since
    `@os_window` opens one when the script that defines it returns."""
    with rows(('tools', 'body'), fixed=(36, None), padding=0) as frame:
        with frame.cell('tools'):
            picked, word = saved(SAVED, name='saved')
            if picked:
                Search.left = word
        with frame.cell('body'):
            with columns(('left', 'right'), sizes=Search.split or None, padding=PAD) as panes:
                with panes.cell('left'):
                    _, Search.left = pane(Search.left, key='left')
                with panes.cell('right'):
                    _, Search.right = pane(Search.right, key='right')
                Search.split = panes.sizes()


if __name__ == '__main__':
    os_window(search_box)
