import meltygui_imgui as imgui

TITLE = "Grid"
SIZE = (145, 145)

# Layout values: change them here.
OUTER_PAD = 5          # space between the window edge and the rows
PAD = 5                # space inside each row box, around its cells
COLUMNS = 3            # cells per row
COLUMN_GAP = 25        # room between a cell and the next column's start
CELL_COLOR = (1.0, 0.6, 0.1, 1.0)
LABEL_COLOR = (0.9, 0.9, 0.9, 1.0)

STATE = {
    "rows": ["Row 1", "Row 2", "Row 3"],   # one bordered box per entry
    "cell": 25,                              # square cell side, in px
    "gap": 15,                               # space between row boxes
}


def draw():
    draw_list = imgui.get_window_draw_list()
    cell = STATE["cell"]
    column_width = cell + COLUMN_GAP
    row_height = cell + 2 * PAD

    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (OUTER_PAD, OUTER_PAD))
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, STATE["gap"]))
    for row, name in enumerate(STATE["rows"]):
        imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (PAD, PAD))
        with imgui.begin_child(name, 0, row_height, True):
            imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, 0))
            imgui.columns(COLUMNS, name, False)
            for column in range(COLUMNS):
                imgui.set_column_width(column, column_width)
            for column in range(COLUMNS):
                x, y = imgui.get_cursor_screen_pos()
                draw_list.add_rect(x, y, x + cell, y + cell, CELL_COLOR, 0, 0, 1)
                label = f"Cell {row * COLUMNS + column + 1}"
                text_width, text_height = imgui.calc_text_size(label)
                draw_list.add_text(x + (cell - text_width) / 2, y + (cell - text_height) / 2, LABEL_COLOR, label)
                imgui.dummy(cell, cell)
                imgui.next_column()
            imgui.columns(1)
            imgui.pop_style_var()
        imgui.pop_style_var()
    imgui.pop_style_var()
    imgui.pop_style_var()
