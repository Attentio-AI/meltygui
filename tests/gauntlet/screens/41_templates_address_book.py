import meltygui_imgui as imgui

TITLE = "Templates: Address Book Assignment"
SIZE = (410, 357)
STATE = {
    "show_table": True,                     # hides the Table row, so Field Assignment moves up
    "source": 0,                            # Data source combo choice
    "table": 0,                             # Table combo choice
    "fields": [[0, 0] for _ in range(5)],   # one [left, right] combo choice per field row
    "row_gap": 6,                           # space between field rows
}

SOURCES = ["", "Address Book File", "LibreOffice Base", "Spreadsheet"]
TABLES = ["", "Contacts", "Customers", "Suppliers"]
FIELDS = ["", "First name", "Last name", "Street", "City", "Postal code"]

# Dialog colours: text, fields, borders, buttons. Change them here.
DIALOG_COLOR = (0.97, 0.97, 0.96, 1.0)     # painted over the window, which is already open
PALETTE = [
    (imgui.COLOR_TEXT, (0.15, 0.15, 0.15, 1.0)),
    (imgui.COLOR_FRAME_BACKGROUND, (1.0, 1.0, 1.0, 1.0)),
    (imgui.COLOR_FRAME_BACKGROUND_HOVERED, (1.0, 1.0, 1.0, 1.0)),
    (imgui.COLOR_FRAME_BACKGROUND_ACTIVE, (1.0, 1.0, 1.0, 1.0)),
    (imgui.COLOR_BORDER, (0.75, 0.75, 0.74, 1.0)),
    (imgui.COLOR_BUTTON, (0.93, 0.93, 0.92, 1.0)),
    (imgui.COLOR_BUTTON_HOVERED, (0.90, 0.90, 0.89, 1.0)),
    (imgui.COLOR_BUTTON_ACTIVE, (0.84, 0.84, 0.83, 1.0)),
]
PANEL_COLOR = (0.75, 0.75, 0.74, 1.0)

HEAD_X, HEAD_Y = 10, 10                 # bold section headings (drawn as plain text)
ROW_H = 34                              # a label row: label, combo or button
ROW_PITCH = 40                          # top rows: a row and its gap
TEXT_DY = 10.5                          # centres 13 px text in a 34 px row
LABEL_X, CONTROL_X, CONTROL_W = 22, 111, 203
ASSIGN_X, ASSIGN_W = 326, 74
FIELD_LABEL_L, FIELD_CONTROL_L, FIELD_CONTROL_W = 29, 70, 132
FIELD_LABEL_R, FIELD_CONTROL_R = 220, 261
FIELDS_OFFSET = 32                      # from the Field Assignment heading to the first field row
PANEL_PAD = 8                           # margin of the field panel around its rows
BUTTON_Y = 206                          # the button row keeps its measured place
BUTTON_W = 85
BUTTON_XS = (10, 226, 315)


def label(x, y, text):
    imgui.set_cursor_pos((x, y + TEXT_DY))
    imgui.text(text)


def combo(x, y, width, id, items, holder, key):
    imgui.set_cursor_pos((x, y))
    imgui.set_next_item_width(width)
    _, holder[key] = imgui.combo(id, holder[key], items)


def draw():
    draw_list = imgui.get_window_draw_list()
    origin, size = imgui.get_window_position(), imgui.get_window_size()
    draw_list.add_rect_filled(origin.x, origin.y, origin.x + size.x, origin.y + size.y, DIALOG_COLOR)
    for color, rgba in PALETTE:
        imgui.push_style_color(color, *rgba)
    imgui.push_style_var(imgui.STYLE_FRAME_BORDERSIZE, 1.0)
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (8.0, 10.5))    # 13 px text + 21 = 34 px controls

    imgui.set_cursor_pos((HEAD_X, HEAD_Y))
    imgui.text("Address Book Source")
    y = 35
    label(LABEL_X, y, "Data source:")
    combo(CONTROL_X, y, CONTROL_W, "##source", SOURCES, STATE, "source")
    imgui.set_cursor_pos((ASSIGN_X, y))
    imgui.button("Assign", ASSIGN_W, ROW_H)
    y += ROW_PITCH
    if STATE["show_table"]:
        label(LABEL_X, y, "Table:")
        combo(CONTROL_X, y, CONTROL_W, "##table", TABLES, STATE, "table")
        y += ROW_PITCH

    head = y + 6
    imgui.set_cursor_pos((HEAD_X, head))
    imgui.text("Field Assignment")
    top = head + FIELDS_OFFSET

    draw_list.channels_split(2)
    draw_list.channels_set_current(1)
    imgui.set_cursor_pos((FIELD_LABEL_L, top))     # the group starts at its first row, not at the heading
    with imgui.begin_group():
        for i, pair in enumerate(STATE["fields"]):
            y = top + i * (ROW_H + STATE["row_gap"])
            label(FIELD_LABEL_L, y, "label")
            combo(FIELD_CONTROL_L, y, FIELD_CONTROL_W, f"##left{i}", FIELDS, pair, 0)
            label(FIELD_LABEL_R, y, "label")
            combo(FIELD_CONTROL_R, y, FIELD_CONTROL_W, f"##right{i}", FIELDS, pair, 1)
    if STATE["fields"]:
        x0, y0 = imgui.get_item_rect_min()
        x1, y1 = imgui.get_item_rect_max()
        draw_list.channels_set_current(0)
        draw_list.add_rect(x0 - PANEL_PAD, y0 - PANEL_PAD, x1 + PANEL_PAD, y1 + PANEL_PAD, PANEL_COLOR)
    draw_list.channels_merge()

    for x, text in zip(BUTTON_XS, ("Help", "OK", "Cancel")):
        imgui.set_cursor_pos((x, BUTTON_Y))
        imgui.button(text, BUTTON_W, ROW_H)

    imgui.pop_style_var()
    imgui.pop_style_var()
    for _ in PALETTE:
        imgui.pop_style_color()
