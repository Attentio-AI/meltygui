import meltygui_imgui as imgui

TITLE = "Sort"
SIZE = (582, 459)

MARGIN = 10
HEAD_Y = 35                  # column headings, above the scrolling key list
KEYS_TOP = 60                # top of the key list window
ROW_PITCH = 58               # key row to key row
ROW_H = 34                   # spin and combo height
ROW_PAD = 9                  # space above and below the key rows inside the list
LIST_GAP = 12                # key list to the Direction and Separator headings
LANGUAGE_DY = 104            # Direction row to the Language row
BUTTON_DY = 175              # Direction row to the button row
BUTTON_W, BUTTON_H = 85, 34
FIELD_PAD = (6, 10)          # frame padding: spins, combos and fields 34 px tall

# Columns: left edges in window pixels. Key type takes the room left by the Order column,
# which sits one margin in from the right edge of the list, so a scroll bar moves it.
CHECK_X = 22
COUNT_COL = (95, 118)        # left, width
TYPE_X = 225
ORDER_W = 101
COLUMN_GAP = 12              # Key type combo to Order column
RADIO_DY = (-9, 20)          # ascending and descending radios around a key row

KEY_TYPES = ["", "Text", "Number", "Date"]
LANGUAGES = ["", "English (USA)", "German", "French"]

STATE = {
    "keys": [
        {"on": True, "column": 1, "type": 0, "ascending": True},
        {"on": False, "column": 1, "type": 0, "ascending": True},
        {"on": False, "column": 1, "type": 0, "ascending": True},
        {"on": False, "column": 1, "type": 0, "ascending": True},
    ],
    "keys_height": 168.0,    # key list window: 3 rows, it scrolls when it holds more
    "scroll": 30.0,          # key list scroll position, starts away from the top
    "direction": 0,
    "separator": 0,
    "character": "",
    "language": 0,
    "match_case": False,
}

# Numbers where the layout jumps: the key list's scroll bar goes once the window is as tall as
# the rows, and the rows and Order column then widen by its width.
BREAKS = ("keys_height",)


def list_height(count):
    """Height of the key rows: from the first row's top to the last row's bottom, with padding."""
    return (count - 1) * ROW_PITCH + ROW_H + 2 * ROW_PAD


def columns(width):
    """Order column x and Key type width for a list of this width."""
    order_x = width - MARGIN - ORDER_W
    return order_x, order_x - COLUMN_GAP - TYPE_X


def key_row(i, key, y, order_x, type_w):
    imgui.push_id(str(i))
    imgui.set_cursor_pos((CHECK_X, y + 5))
    _, key["on"] = imgui.checkbox(f"Key {i + 1}", key["on"])
    imgui.set_cursor_pos((COUNT_COL[0], y))
    imgui.set_next_item_width(COUNT_COL[1])
    _, key["column"] = imgui.input_int("##column", key["column"])
    imgui.set_cursor_pos((TYPE_X, y))
    imgui.set_next_item_width(type_w)
    _, key["type"] = imgui.combo("##type", key["type"], KEY_TYPES)
    imgui.set_cursor_pos((order_x, y + RADIO_DY[0]))
    if imgui.radio_button("Ascending", key["ascending"]):
        key["ascending"] = True
    imgui.set_cursor_pos((order_x, y + RADIO_DY[1]))
    if imgui.radio_button("Descending", not key["ascending"]):
        key["ascending"] = False
    imgui.pop_id()


def key_list(keys, view_h):
    """Key rows in a child window. Its width comes from ImGui, so a scroll bar narrows the rows.
    Returns that width for the columns above."""
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, 0))
    with imgui.begin_child("keys", SIZE[0], view_h):
        # The wheel moves the list while it is hovered and STATE follows it. Otherwise STATE moves
        # the list, so a clamped first frame does not overwrite the saved position.
        if imgui.is_window_hovered():
            STATE["scroll"] = imgui.get_scroll_y()
        elif imgui.get_scroll_y() != STATE["scroll"]:
            imgui.set_scroll_y(STATE["scroll"])
        width = imgui.get_content_region_available().x
        order_x, type_w = columns(width)
        for i, key in enumerate(keys):
            key_row(i, key, ROW_PAD + i * ROW_PITCH, order_x, type_w)
        imgui.set_cursor_pos_y(list_height(len(keys)) - 1)
        imgui.dummy(0, 1)
    imgui.pop_style_var()
    imgui.pop_style_var()
    return width


def heading(text, x, width, y):
    text_w = imgui.calc_text_size(text).x
    imgui.set_cursor_pos((x + (width - text_w) / 2, y))
    imgui.text(text)


def draw():
    keys = STATE["keys"]
    # The list is as tall as its rows when they fit, so nothing is left behind when a key goes.
    list_h = max(1, min(STATE["keys_height"], list_height(len(keys)))) if keys else 0
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, FIELD_PAD)

    width = SIZE[0]
    if keys:
        imgui.set_cursor_pos((0, KEYS_TOP))
        width = key_list(keys, list_h)
    order_x, type_w = columns(width)

    imgui.set_cursor_pos((MARGIN, MARGIN))
    imgui.text("Sort Criteria")
    heading("Column", *COUNT_COL, HEAD_Y)
    heading("Key type", TYPE_X, type_w, HEAD_Y)
    heading("Order", order_x, ORDER_W, HEAD_Y)

    top = KEYS_TOP + list_h + LIST_GAP
    imgui.set_cursor_pos((MARGIN, top))
    imgui.text("Direction")
    imgui.set_cursor_pos((CHECK_X, top + 25))
    if imgui.radio_button("Columns", STATE["direction"] == 0):
        STATE["direction"] = 0
    imgui.set_cursor_pos((CHECK_X, top + 58))
    if imgui.radio_button("Rows", STATE["direction"] == 1):
        STATE["direction"] = 1

    imgui.set_cursor_pos((297, top))
    imgui.text("Separator")
    imgui.set_cursor_pos((309, top + 25))
    if imgui.radio_button("Tabs", STATE["separator"] == 0):
        STATE["separator"] = 0
    imgui.set_cursor_pos((309, top + 58))
    if imgui.radio_button("Character", STATE["separator"] == 1):
        STATE["separator"] = 1
    imgui.set_cursor_pos((420, top + 58))
    imgui.set_next_item_width(63)
    _, STATE["character"] = imgui.input_text("##character", STATE["character"], 32)
    imgui.set_cursor_pos((489, top + 58))
    imgui.button("Select...", 83, ROW_H)

    language_y = top + LANGUAGE_DY
    imgui.set_cursor_pos((MARGIN, language_y))
    imgui.text("Language")
    imgui.set_cursor_pos((CHECK_X, language_y + 25))
    imgui.set_next_item_width(263)
    _, STATE["language"] = imgui.combo("##language", STATE["language"], LANGUAGES)

    imgui.set_cursor_pos((297, language_y))
    imgui.text("Setting")
    imgui.set_cursor_pos((309, language_y + 32))
    _, STATE["match_case"] = imgui.checkbox("Match case", STATE["match_case"])

    buttons_y = top + BUTTON_DY
    imgui.set_cursor_pos((MARGIN, buttons_y))
    imgui.button("Help", BUTTON_W, BUTTON_H)
    imgui.set_cursor_pos((398, buttons_y))
    imgui.button("OK", BUTTON_W, BUTTON_H)
    imgui.set_cursor_pos((487, buttons_y))
    imgui.button("Cancel", BUTTON_W, BUTTON_H)
    imgui.pop_style_var()
