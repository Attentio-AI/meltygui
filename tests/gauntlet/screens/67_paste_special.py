import meltygui_imgui as imgui

TITLE = "Paste Special"
SIZE = (462, 435)

# Sizes and spacings. Columns share the main region's width in the original's proportions.
PAD = 10                      # region edge to content
COL_GAP = 24                  # between columns
BOX_GAP = 4                   # checkbox or radio square to its label
INDENT = 12                   # a column's header to its controls
HEADER_Y = 10
ROW_Y = 32                    # first control under a header
CHECK_PITCH = 29              # checkbox rows
RADIO_PITCH = 26              # radio rows
HEADER_GAP = 6                # last row to the next header
UNDER_HEADER = 22             # header to its first radio
PRESET_PITCH = 61             # preset buttons, 55 high
PRESET_H = 55
BUTTON_W, BUTTON_H = 85, 34
BUTTON_GAP = 4
FRAME_PAD = (4, 5)
ITEM_SPACING = (8, 6)

STATE = {
    "main_width": 462,        # the main region: a child window of this size
    "main_height": 381,
    "presets": ["Values Only", "Values & Formats", "Formats Only", "Transpose All"],
    "run_immediately": True,
    "paste": [
        {"label": "All", "on": False},
        {"label": "Numbers", "on": False},
        {"label": "Text", "on": False},
        {"label": "Date & time", "on": False},
        {"label": "Formats", "on": False},
        {"label": "Comments", "on": False},
        {"label": "Objects", "on": False},
        {"label": "Formulas", "on": False},
    ],
    "shift": 0,               # 0 Don't shift, 1 Down, 2 Right
    "options": [
        {"label": "As Link", "on": False},
        {"label": "Transpose", "on": False},
        {"label": "Skip empty cells", "on": False},
    ],
    "show_operations": True,
    "operation": 0,           # index into OPERATIONS
}

SHIFTS = ["Don't shift", "Down", "Right"]
OPERATIONS = ["None", "Add", "Subtract", "Multiply", "Divide"]


def column_width(labels):
    """A right-hand column: its widest label, with the box and the indent."""
    widest = max(imgui.calc_text_size(label).x for label in labels)
    return INDENT + imgui.get_frame_height() + BOX_GAP + widest


def column_x(main_w, mid_w, right_w):
    """Returns (left_x, left_w, mid_x, right_x): the right columns hug the right edge, Presets takes the rest."""
    right_x = main_w - PAD - right_w
    mid_x = right_x - COL_GAP - mid_w
    return PAD, max(mid_x - COL_GAP - PAD, 0), mid_x, right_x


def header(x, y, text):
    imgui.set_cursor_pos((x, y))
    imgui.text(text)


def draw_presets(x, width):
    header(x, HEADER_Y, "Presets")
    for i, name in enumerate(STATE["presets"]):
        imgui.set_cursor_pos((x + INDENT, ROW_Y + i * PRESET_PITCH))
        imgui.button(name, width - INDENT, PRESET_H)
    imgui.set_cursor_pos((x + INDENT, ROW_Y + len(STATE["presets"]) * PRESET_PITCH))
    _, STATE["run_immediately"] = imgui.checkbox("Run immediately", STATE["run_immediately"])


def draw_paste(x):
    """Returns the y under the list, where the Shift Cells header goes."""
    header(x, HEADER_Y, "Paste")
    for i, item in enumerate(STATE["paste"]):
        imgui.set_cursor_pos((x + INDENT, ROW_Y + i * CHECK_PITCH))
        _, item["on"] = imgui.checkbox(item["label"], item["on"])
    return ROW_Y + len(STATE["paste"]) * CHECK_PITCH + HEADER_GAP


def draw_shift(x, y):
    header(x, y, "Shift Cells")
    for i, label in enumerate(SHIFTS):
        imgui.set_cursor_pos((x + INDENT, y + UNDER_HEADER + i * RADIO_PITCH))
        if imgui.radio_button(label, STATE["shift"] == i):
            STATE["shift"] = i


def draw_options(x):
    """Returns the y under the list, where the Operations header goes."""
    header(x, HEADER_Y, "Options")
    for i, item in enumerate(STATE["options"]):
        imgui.set_cursor_pos((x + INDENT, ROW_Y + i * CHECK_PITCH))
        _, item["on"] = imgui.checkbox(item["label"], item["on"])
    return ROW_Y + len(STATE["options"]) * CHECK_PITCH + HEADER_GAP


def draw_operations(x, y):
    header(x, y, "Operations")
    for i, label in enumerate(OPERATIONS):
        imgui.set_cursor_pos((x + INDENT, y + UNDER_HEADER + i * RADIO_PITCH))
        if imgui.radio_button(label, STATE["operation"] == i):
            STATE["operation"] = i


def draw_main():
    main_w = imgui.get_content_region_available().x
    mid_labels = [item["label"] for item in STATE["paste"]] + SHIFTS
    right_labels = [item["label"] for item in STATE["options"]] + OPERATIONS
    left_x, left_w, mid_x, right_x = column_x(main_w, column_width(mid_labels), column_width(right_labels))
    draw_presets(left_x, left_w)
    shift_y = draw_paste(mid_x)
    draw_shift(mid_x, shift_y)
    operations_y = draw_options(right_x)
    if STATE["show_operations"]:
        draw_operations(right_x, operations_y)


def draw_buttons(window_w, y):
    cancel_x = window_w - PAD - BUTTON_W
    ok_x = cancel_x - BUTTON_GAP - BUTTON_W
    for label, x in (("Help", PAD), ("OK", ok_x), ("Cancel", cancel_x)):
        imgui.set_cursor_pos((x, y))
        imgui.button(label, BUTTON_W, BUTTON_H)


def draw():
    main_h = STATE["main_height"]
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, FRAME_PAD)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, ITEM_SPACING)
    imgui.set_cursor_pos((0, 0))
    with imgui.begin_child("main", STATE["main_width"], main_h, False):
        draw_main()
    win_w, win_h = imgui.get_window_width(), imgui.get_window_height()
    draw_buttons(win_w, max(main_h + PAD, win_h - PAD - BUTTON_H))
    imgui.pop_style_var(3)
