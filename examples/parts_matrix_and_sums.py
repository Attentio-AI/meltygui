"""A matrix and its row sums: two views by two authors, and a third that relates them.

    .venv/bin/python examples/parts_matrix_and_sums.py

`heatmap` draws every cell itself and says so with one `part`. `bars` is made of view calls, which
are parts already. Neither knows about the other: that a cell (row, column) adds to the sum of its
row is the Python in `relation`. Point at a cell or a bar, drag a cell up or down to change it.
"""
from meltygui import columns, gui, imgui, os_window, part, save, where

GAP = 3.0
SPAN = 160.0                          # pixels of drag for 1.0
TEXT = (0.92, 0.94, 0.96)
BAR = (0.24, 0.42, 0.60)
MARK = (1.6, 1.1, 0.25)               # above white


@save
class Grid:
    values = [[((row * 5 + column * 3) % 11) / 10.0 for column in range(8)] for row in range(6)]


# --- author one: everything drawn by hand ------------------------------------
def shade(value):
    return 0.10 + 0.75 * value, 0.14 + 0.25 * value, 0.30 - 0.12 * value


@gui(no_save=('held',))
def heatmap(input_value: list, held=None, width=0.0, height=0.0, event=None, draw_state=None):
    wide, tall = width / len(input_value[0]), height / len(input_value)
    if event.left_mouse_down():
        held = draw_state.held = int(event.y // tall), int(event.x // wide)
    changed = event.left_mouse_drag() and held is not None and event.dy != 0.0
    if changed:
        input_value[held[0]][held[1]] -= event.dy / SPAN
    draw = imgui.get_window_draw_list()
    for row, line in enumerate(input_value):
        for column, value in enumerate(line):
            x, y = column * wide, row * tall
            with part((row, column)):
                draw.add_rect_filled(x, y, x + wide - GAP, y + tall - GAP, shade(value), 3.0)
            draw.add_text(x + 6.0, y + 4.0, TEXT, f'{value:.2f}')
    return changed, input_value


# --- author two: a view for each bar -----------------------------------------
@gui(listen=())
def bar(input_value: list, total=0.0, width=0.0, height=0.0):
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(0.0, 0.0, width, height, BAR, height * 0.5)
    draw.add_text(10.0, (height - imgui.get_text_line_height()) * 0.5, TEXT, f'{total:.2f}')


@gui
def bars(input_value: list, width=0.0, height=0.0):
    totals = [sum(line) for line in input_value]
    tall, most = height / len(totals), max(max(totals), 1e-6)
    for at, line in enumerate(input_value):
        bar(line, total=totals[at], key=at, left=0.0, top=at * tall,
            width=max(width * totals[at] / most, 48.0), height=tall - 8.0)


# --- author three: a cell adds to the sum of its row --------------------------
@gui(listen=(), through=True)
def relation(input_value: list):
    draw = imgui.get_window_draw_list()
    for row, line in enumerate(input_value):
        cells = [cell for column in range(len(line)) for cell in where((row, column), heatmap)]
        for end in where(line, bar):
            for cell in cells:
                if end.pointed or cell.pointed:
                    draw.add_line(cell.x + cell.width * 0.5, cell.y + cell.height, end.x, end.y + end.height * 0.5,
                                  MARK, 1.5)
                    draw.add_rect(cell.x, cell.y, cell.x + cell.width, cell.y + cell.height, MARK, 3.0, 0, 2.0)
                    draw.add_rect(end.x, end.y, end.x + end.width, end.y + end.height, MARK, end.height * 0.5, 0, 2.0)


@os_window(name='Matrix and sums', width=900, height=460, min_width=320, min_height=200,
           app_id='meltygui-parts-matrix')
def app(width=0.0, height=0.0):
    with columns(('matrix', 'sums'), mins=(200, 120), padding=8) as panes:
        with panes.cell('matrix'):
            _, Grid.values = heatmap(Grid.values)
        with panes.cell('sums'):
            bars(Grid.values)
    relation(Grid.values, left=0.0, top=0.0, width=width, height=height)
