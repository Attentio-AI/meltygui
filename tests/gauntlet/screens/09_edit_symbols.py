import meltygui_imgui as imgui

TITLE = "Edit Symbols"
SIZE = (634, 432)
STATE = {
    "symbols": [],                  # rows of the list box
    "selected": 0,                  # highlighted row
    "list_height": 112,             # the list box, px
    "invalid": True,                # red mark beside the symbol fields
    "fields": {"old_symbol": 0, "old_set": 0, "symbol": 0, "symbol_set": 0,
               "font": 0, "subset": 0, "style": 0},
}

EDGE = 8                            # ImGui's window padding: the x of the first item
ROW = 34                            # a field, combo or button, px
GAP = 6                             # item spacing: between rows, two of them make a group gap
LABEL_RIGHT = 81                    # left column labels end here
FIELD_X = 93                        # left column fields start here
FIELD_W = 258
TOP_FIELD_X = 94
TOP_FIELD_W = 203
TOP_SET_LABEL_X = 315
TOP_SET_X = 421
BUTTON_W = 85
LIST_W = 516
SIDE_X = 539                        # buttons beside the list, and the bottom right OK and Cancel
PANEL_X = 355                       # the bottom right panel
GRID_X = 369                        # its columns: left cell, icon, right cell
GRID_ICON_X = 489
GRID_RIGHT_X = 517
GRID_CELL_W = 108
GRID_TOP = 122                      # from the top of the left column to the first grid row
ICON = 16
ICON_RED = (0.90, 0.25, 0.30, 1.0)  # the red mark for an invalid symbol
PAGE = (0.976, 0.977, 0.980, 1.0)   # the dialog's background, painted behind everything

# Light palette for the controls; each pair is (ImGui colour, colour).
PALETTE = [
    (imgui.COLOR_TEXT, (0.13, 0.13, 0.13, 1.0)),
    (imgui.COLOR_CHILD_BACKGROUND, (1.0, 1.0, 1.0, 1.0)),
    (imgui.COLOR_FRAME_BACKGROUND, (1.0, 1.0, 1.0, 1.0)),
    (imgui.COLOR_FRAME_BACKGROUND_HOVERED, (0.96, 0.96, 0.96, 1.0)),
    (imgui.COLOR_FRAME_BACKGROUND_ACTIVE, (0.92, 0.92, 0.92, 1.0)),
    (imgui.COLOR_BORDER, (0.86, 0.86, 0.86, 1.0)),
    (imgui.COLOR_BUTTON, (0.94, 0.94, 0.94, 1.0)),
    (imgui.COLOR_BUTTON_HOVERED, (0.90, 0.90, 0.90, 1.0)),
    (imgui.COLOR_BUTTON_ACTIVE, (0.84, 0.84, 0.84, 1.0)),
    (imgui.COLOR_HEADER, (0.76, 0.86, 0.98, 1.0)),
    (imgui.COLOR_HEADER_HOVERED, (0.84, 0.91, 0.99, 1.0)),
]

LEFT_ROWS = [("Symbol:", "symbol"), ("Symbol set:", "symbol_set"), ("Font:", "font"),
             ("Subset:", "subset"), ("Style:", "style")]


def top_fields():
    imgui.align_text_to_frame_padding()
    imgui.text("Old symbol:")
    imgui.same_line(TOP_FIELD_X - EDGE)
    imgui.set_next_item_width(TOP_FIELD_W)
    _, STATE["fields"]["old_symbol"] = imgui.combo("##old_symbol", STATE["fields"]["old_symbol"], [""])
    imgui.same_line(TOP_SET_LABEL_X - EDGE)
    imgui.align_text_to_frame_padding()
    imgui.text("Old symbol set:")
    imgui.same_line(TOP_SET_X - EDGE)
    imgui.set_next_item_width(TOP_FIELD_W)
    _, STATE["fields"]["old_set"] = imgui.combo("##old_set", STATE["fields"]["old_set"], [""])


def symbol_list():
    with imgui.begin_child("symbols", LIST_W, STATE["list_height"], True):
        for i, name in enumerate(STATE["symbols"]):
            clicked, _ = imgui.selectable(name, STATE["selected"] == i)
            if clicked:
                STATE["selected"] = i


def list_buttons():
    with imgui.begin_group():
        if imgui.button("Add", BUTTON_W, ROW):
            STATE["symbols"].append("New symbol")
        if imgui.button("Modify", BUTTON_W, ROW) and STATE["symbols"]:
            STATE["symbols"][STATE["selected"]] = "Changed symbol"
        if imgui.button("Delete", BUTTON_W, ROW) and STATE["symbols"]:
            del STATE["symbols"][STATE["selected"]]
            STATE["selected"] = max(0, STATE["selected"] - 1)


def left_column():
    with imgui.begin_group():
        for label, key in LEFT_ROWS:
            imgui.align_text_to_frame_padding()
            imgui.set_cursor_pos_x(LABEL_RIGHT - imgui.calc_text_size(label).x)
            imgui.text(label)
            imgui.same_line(FIELD_X - EDGE)
            imgui.set_next_item_width(FIELD_W)
            _, STATE["fields"][key] = imgui.combo("##" + key, STATE["fields"][key], [""])


def icon_mark():
    """The red mark for an invalid symbol, a disc drawn where the icon sits."""
    imgui.dummy(ICON, ICON)
    if STATE["invalid"]:
        x, y = imgui.get_item_rect_min()
        imgui.get_window_draw_list().add_circle_filled(x + ICON / 2, y + ICON / 2, ICON / 2, ICON_RED, 16)


def bottom_right_panel():
    """Three rows of cells, the middle row holds the icon. Empty in the original, so only spaced."""
    with imgui.begin_group():
        imgui.dummy(0, GRID_TOP)
        for height, has_icon in ((19, False), (16, True), (19, False)):
            imgui.set_cursor_pos_x(GRID_X)
            imgui.dummy(GRID_CELL_W, height)
            imgui.same_line()
            imgui.set_cursor_pos_x(GRID_ICON_X)
            if has_icon:
                icon_mark()
            else:
                imgui.dummy(ICON, height)
            imgui.same_line()
            imgui.set_cursor_pos_x(GRID_RIGHT_X)
            imgui.dummy(GRID_CELL_W, height)


def symbol_section():
    with imgui.begin_group():
        left_column()
    imgui.same_line(PANEL_X - EDGE)
    bottom_right_panel()


def button_row():
    imgui.button("Help", BUTTON_W, ROW)
    imgui.same_line(450 - EDGE)
    imgui.button("OK", BUTTON_W, ROW)
    imgui.same_line(SIDE_X - EDGE)
    imgui.button("Cancel", BUTTON_W, ROW)


def draw():
    origin = imgui.get_cursor_screen_pos()
    imgui.get_window_draw_list().add_rect_filled(
        origin.x - EDGE, origin.y - EDGE, origin.x - EDGE + SIZE[0], origin.y - EDGE + SIZE[1], PAGE)

    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (GAP, GAP))
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (8, (ROW - imgui.get_text_line_height()) / 2))
    imgui.push_style_var(imgui.STYLE_FRAME_BORDERSIZE, 1)
    for color, rgba in PALETTE:
        imgui.push_style_color(color, *rgba)

    top_fields()
    imgui.spacing()
    with imgui.begin_group():
        symbol_list()
        imgui.same_line(SIDE_X - EDGE)
        list_buttons()
    imgui.spacing()
    symbol_section()
    imgui.spacing()
    button_row()

    imgui.pop_style_color(len(PALETTE))
    imgui.pop_style_var(3)
