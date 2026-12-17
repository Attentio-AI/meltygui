"""Page through search results: type in the box, the matches change, the pager follows.

    .venv/bin/python examples/pager.py

`draw_pager` (meltygui/view/common/pager_view.py) steps with < and >, jumps when you click the
number and type a page, and pulls the page back in when a narrower search leaves fewer pages.
The query and the page are kept in Search.pkl beside this file.
"""
from meltygui import gui, imgui, os_window, save
from meltygui.rust import draw_pager, draw_str

# Levers: how many results a page holds, the room around everything, the colour of a result.
PER_PAGE = 6
PAD = 8.0
TEXT = (0.86, 0.89, 0.93)
DIM = (0.55, 0.60, 0.66)
WORDS = tuple(f'{word} {n}' for n in range(1, 9) for word in
              ('apple', 'apricot', 'banana', 'blueberry', 'cherry', 'date', 'fig', 'grape', 'lemon', 'lime',
               'mango', 'melon', 'orange', 'peach', 'pear', 'plum'))


@save
class Search:
    query = ''
    page = 1


@gui(height=None)
def results(input_value: tuple, width=0.0, height=0.0):
    """The results on one page, a line each."""
    line = imgui.get_text_line_height() + 6.0
    imgui.dummy(width, max(len(input_value), 1) * line)
    draw_list = imgui.get_window_draw_list()
    if not input_value:
        draw_list.add_text(0.0, 3.0, DIM, 'No matches')
    for at, word in enumerate(input_value):
        draw_list.add_text(0.0, at * line + 3.0, TEXT, word)


def search(width=None, height=None):
    _, Search.query = draw_str(Search.query, name='query', left=PAD, top=PAD, width=width - 2 * PAD)
    found = tuple(word for word in WORDS if Search.query.lower() in word)
    pages = -(-len(found) // PER_PAGE)
    _, Search.page = draw_pager(Search.page, name='pager', total=pages, left=PAD, top=PAD + 30.0, width=None)
    start = (Search.page - 1) * PER_PAGE
    results(found[start:start + PER_PAGE], name='results', left=PAD, top=PAD + 62.0, width=width - 2 * PAD)
    imgui.get_window_draw_list().add_text(PAD, height - PAD - 16.0, DIM, f'{len(found)} matches')


if __name__ == '__main__':
    os_window(min_width=260, min_height=280, use_cache=False)(search)
