"""Two authors' views of one mapping, in different orders, and two views about the pair.

    .venv/bin/python examples/views_about_views_pairs.py

`shelf` (examples/pairs_author_a.py) draws a bar per item in the dict's order and edits it.
`podium` (examples/pairs_author_b.py) draws a column per item from the largest to the smallest.
Each was written without sight of the other; each names what it draws with one `part` line.
Three items are 12: the numbers cannot say which column is which bar, the keys do.

- `threads(shelf, podium)` shows the connection: one colour per item on its bar and its column,
  and a thread between them. It paints over both (`through=True`) and takes no pointer.
- `ledger(Stock.count, shelf, podium)` acts on it, in a Melty window: the items in the order the
  podium draws them, each number editable there, with the row it has on the shelf.

Drag a bar, or a number in the ledger, until two columns change places. Move the ledger by its
title, resize it with a right drag, drag the divider, resize the window: both keep up.
"""
from meltygui import columns, gui, imgui, os_window, save, shown
from meltygui.rust import draw_int

from pairs_author_a import shelf
from pairs_author_b import podium

# One colour per item, by its row on the shelf (extended sRGB).
TIES = ((1.30, 0.55, 0.15), (0.25, 0.80, 1.20), (1.10, 0.35, 0.75), (0.45, 1.05, 0.40), (1.15, 0.95, 0.20),
        (0.65, 0.50, 1.25))
DIM = (0.55, 0.60, 0.66)


@save
class Stock:
    count = {'bolts': 12, 'nuts': 12, 'gears': 7, 'belts': 12, 'pins': 3}


def paired(a, b):
    """[(key, colour, part of a, part of b)] for the keys both views drew, in a's order."""
    return [(key, TIES[at % len(TIES)], item, b.parts[key])
            for at, (key, item) in enumerate(a.parts.items()) if key in b.parts]


@gui(listen=(), through=True)
def threads(a, b):
    ink = imgui.get_window_draw_list()
    for _, colour, row, column in paired(shown(a), shown(b)):
        bar, post = row.rect, column.rect
        ink.add_rect_filled(bar.right - 4.0, bar.top, bar.right, bar.bottom, colour)
        ink.add_rect_filled(post.left, post.bottom - 4.0, post.right, post.bottom, colour)
        x, y = post.center[0], post.bottom - 2.0
        # Dark under bright: the thread reads over a column as over the background.
        for ink_colour, thick in (((0.0, 0.0, 0.0, 0.55), 4.0), ((*colour, 0.9), 1.5)):
            ink.add_bezier_cubic(bar.right, bar.center[1], bar.right + 70.0, bar.center[1], x - 50.0, y, x, y, ink_colour, thick)


@gui
def ledger(input_value: dict, a, b):
    """The pair as a list, in b's order from left to right. A number edited here goes to the caller."""
    a, b = shown(a), shown(b)
    rows = {key: at + 1 for at, key in enumerate(sorted(a.parts, key=lambda key: a.parts[key].rect.top))}
    changed, line = False, imgui.get_text_line_height()
    ink = imgui.get_window_draw_list()
    for place, (key, colour, _, _) in enumerate(sorted(paired(a, b), key=lambda pair: pair[3].rect.left), 1):
        x, y = imgui.get_cursor_pos()
        ink.add_rect_filled(x, y + 3.0, x + 4.0, y + line + 1.0, colour)
        imgui.set_cursor_pos((x + 10.0, y))
        imgui.text(f'{place}  {key}')
        imgui.same_line(104.0)
        edited, value = draw_int(input_value.get(key, 0), key=key, width=64.0)
        if edited and key in input_value and max(value, 0) != input_value[key]:
            input_value[key], changed = max(value, 0), True
        imgui.same_line(178.0)
        imgui.text_colored(f'row {rows[key]}', *DIM)
    return changed, input_value


@os_window(name='Pairs', app_id='meltygui-views-about-views-pairs', width=920, height=420)
def pairs():
    with columns(('shelf', 'podium'), sizes=(300, None), padding=12) as panes:
        with panes.cell('shelf'):
            _, Stock.count = shelf(Stock.count)
        with panes.cell('podium'):
            podium(Stock.count)
    _, Stock.count = ledger(Stock.count, shelf, podium, name='Ledger', melty_window=True, movable=True, resizable=True,
                            initial={'left': 600.0, 'top': 30.0, 'width': 260.0, 'height': 170.0})
    threads(shelf, podium, left=0.0, top=0.0)
