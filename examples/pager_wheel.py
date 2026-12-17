"""examples/pager.py with one idea added: turn the wheel over the pager to flip pages.

    .venv/bin/python examples/pager_wheel.py

`wheel_pager` wraps `draw_pager` and adds no state of its own: the wheel down is the next page, as
scrolling down a list. Compare it with examples/pager.py, which is unchanged.
"""
from meltygui import gui, os_window
from meltygui.rust import draw_pager, draw_str

from pager import PAD, PER_PAGE, WORDS, Search, results


@gui(height=None, width=None)
def wheel_pager(input_value: int, total=1, width=0.0, height=0.0, event=None):
    turn = event.mouse_wheel()             # steps per notch differ by device: a turn is one page
    page = input_value - (turn > 0) + (turn < 0)
    _, page = draw_pager(page, name='pager', total=total, width=None)
    return page != input_value, page


def search(width=None, height=None):
    _, Search.query = draw_str(Search.query, name='query', left=PAD, top=PAD, width=width - 2 * PAD)
    found = tuple(word for word in WORDS if Search.query.lower() in word)
    _, Search.page = wheel_pager(Search.page, name='wheel', total=-(-len(found) // PER_PAGE), left=PAD, top=PAD + 30.0)
    start = (Search.page - 1) * PER_PAGE
    results(found[start:start + PER_PAGE], name='results', left=PAD, top=PAD + 62.0, width=width - 2 * PAD)


if __name__ == '__main__':
    os_window(min_width=260, min_height=280, use_cache=False)(search)
