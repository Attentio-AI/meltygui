import meltygui_imgui as imgui

TITLE = "Duplicate"            # what the screen is
SIZE = (384, 461)              # the window it is designed for: target.json's size

FRAME_PAD = (6, 10.5)          # framed controls are 34 tall: 13 text + 2 x 10.5
CELL_PAD = (2, 1.5)            # 1.5 above and below each row: 3 px between rows
ROW_H = 34                     # control height, buttons too
SPLIT = 140                    # x where the controls column starts
LABEL_INDENT = 12              # nested rows sit in from the section titles
COPY_COLOR = (0.85, 0.2, 0.2, 1.0)

BUTTONS = ["Help", "Default", "OK", "Cancel"]

PLACEMENT = [("X axis", "x_axis"), ("Y axis", "y_axis"), ("Angle", "angle")]
ENLARGEMENT = [("Width", "width"), ("Height", "height")]
COLORS = [("Start", "start"), ("End", "end")]
SECTIONS = [("Placement", "placement_open", PLACEMENT),
            ("Enlargement", "enlargement_open", ENLARGEMENT),
            ("Colors", "colors_open", COLORS)]

STATE = {
    "copies": "1",                      # read and written by the copies box
    "copies_label": "Number of copies:",  # longer text wraps and pushes the sections down
    "placement_open": True,             # a section title toggles its rows
    "enlargement_open": True,
    "colors_open": True,
    "section_gap": 10.5,                # the space between sections and titles
    "x_axis": "0.00",
    "y_axis": "0.00",
    "angle": "0.00",
    "width": "0.00",
    "height": "0.00",
    "start": "",
    "end": "",
}


def gap():
    imgui.dummy(0, STATE["section_gap"])


def header(title, key):
    if imgui.selectable(title, False)[0]:
        STATE[key] = not STATE[key]


def copies_row():
    if imgui.begin_table("copies", 3, 0):
        imgui.table_setup_column("label", imgui.TABLE_COLUMN_WIDTH_FIXED, SPLIT - 8)
        imgui.table_setup_column("copies", imgui.TABLE_COLUMN_WIDTH_FIXED, 194)
        imgui.table_setup_column("color", imgui.TABLE_COLUMN_WIDTH_FIXED, 42)
        imgui.table_next_row()
        imgui.table_next_column()
        imgui.align_text_to_frame_padding()
        imgui.text_wrapped(STATE["copies_label"])
        imgui.table_next_column()
        imgui.set_next_item_width(-1)
        _, STATE["copies"] = imgui.input_text("##copies", STATE["copies"], 8)
        imgui.table_next_column()
        imgui.button("##copy_color", -1, ROW_H)
        x0, y0 = imgui.get_item_rect_min()
        x1, y1 = imgui.get_item_rect_max()
        imgui.get_window_draw_list().add_circle_filled((x0 + x1) / 2, (y0 + y1) / 2, 7, COPY_COLOR, 16)
        imgui.end_table()


def field_rows(name, rows):
    imgui.indent(LABEL_INDENT)
    if imgui.begin_table(name, 2, 0):
        imgui.table_setup_column("label", imgui.TABLE_COLUMN_WIDTH_FIXED, SPLIT - 8 - LABEL_INDENT)
        imgui.table_setup_column("value", imgui.TABLE_COLUMN_WIDTH_STRETCH, 1.0)
        for label, key in rows:
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.align_text_to_frame_padding()
            imgui.text(label)
            imgui.table_next_column()
            imgui.set_next_item_width(-1)
            _, STATE[key] = imgui.input_text(f"##{key}", STATE[key], 32)
        imgui.end_table()
    imgui.unindent(LABEL_INDENT)


def button_row():
    if imgui.begin_table("buttons", len(BUTTONS), 0):
        for _ in BUTTONS:
            imgui.table_setup_column("", imgui.TABLE_COLUMN_WIDTH_STRETCH, 1.0)
        imgui.table_next_row()
        for label in BUTTONS:
            imgui.table_next_column()
            imgui.button(label, -1, ROW_H)
        imgui.end_table()


def draw():
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, 0))
    imgui.push_style_var(imgui.STYLE_CELL_PADDING, CELL_PAD)
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, FRAME_PAD)
    copies_row()
    for title, key, rows in SECTIONS:
        gap()
        header(title, key)
        if STATE[key]:
            gap()
            field_rows(title, rows)
    gap()
    button_row()
    imgui.pop_style_var()
    imgui.pop_style_var()
    imgui.pop_style_var()
