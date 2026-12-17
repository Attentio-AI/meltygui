import meltygui_imgui as imgui

TITLE = "Sort"
SIZE = (582, 459)

MARGIN = 10
HEAD_Y = 35                  # column headings
KEYS_TOP = 60                # top of the scrolling key list
KEYS_VIEW = 3                # key rows visible before the list scrolls
ROW_PITCH = 58               # key row to key row
ROW_H = 34                   # spin and combo height
ROW_PAD = 9                  # space above and below the key rows inside the list
LIST_GAP = 12                # key list to the Direction and Separator headings
LANGUAGE_DY = 104            # Direction row to the Language row
BUTTON_DY = 175              # Direction row to the button row
BUTTON_W, BUTTON_H = 85, 34
FIELD_PAD = (6, 10)          # frame padding: spins, combos and fields 34 px tall

# Columns as (x, width) in window pixels
CHECK_X = 22
COUNT_COL = (95, 118)
TYPE_COL = (225, 234)
ORDER_COL = (471, 101)
RADIO_DY = (-9, 20)          # ascending and descending radios around a key row

KEY_TYPES = ["", "Text", "Number", "Date"]
LANGUAGES = ["", "English (USA)", "German", "French"]

STATE = {
    "keys": [
        {"on": True, "column": 1, "type": 0, "ascending": True},
        {"on": False, "column": 1, "type": 0, "ascending": True},
        {"on": False, "column": 1, "type": 0, "ascending": True},
    ],
    "scroll": 0.0,
    "direction": 0,
    "separator": 0,
    "character": "",
    "language": 0,
    "match_case": False,
}


def list_height(count):
    """Height of the key rows: from the first row's top to the last row's bottom, with padding."""
    return (count - 1) * ROW_PITCH + ROW_H + 2 * ROW_PAD


def key_row(i, key, y):
    imgui.push_id(str(i))
    imgui.set_cursor_pos((CHECK_X, y + 5))
    _, key["on"] = imgui.checkbox(f"Key {i + 1}", key["on"])
    imgui.set_cursor_pos((COUNT_COL[0], y))
    imgui.set_next_item_width(COUNT_COL[1])
    _, key["column"] = imgui.input_int("##column", key["column"])
    imgui.set_cursor_pos((TYPE_COL[0], y))
    imgui.set_next_item_width(TYPE_COL[1])
    _, key["type"] = imgui.combo("##type", key["type"], KEY_TYPES)
    imgui.set_cursor_pos((ORDER_COL[0], y + RADIO_DY[0]))
    if imgui.radio_button("Ascending", key["ascending"]):
        key["ascending"] = True
    imgui.set_cursor_pos((ORDER_COL[0], y + RADIO_DY[1]))
    if imgui.radio_button("Descending", not key["ascending"]):
        key["ascending"] = False
    imgui.pop_id()


def key_list(keys):
    """Scrolling key rows: only the rows in view are drawn, dummies stand in for the rest."""
    count = len(keys)
    if not count:
        return
    view_h = min(list_height(count), list_height(KEYS_VIEW))
    imgui.set_cursor_pos((0, KEYS_TOP))
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, 0))
    with imgui.begin_child("keys", SIZE[0], view_h):
        if not imgui.is_window_hovered():
            imgui.set_scroll_y(STATE["scroll"])
        top = imgui.get_scroll_y()
        first = max(0, int((top - ROW_PAD) // ROW_PITCH))
        last = min(count - 1, int((top + view_h - ROW_PAD) // ROW_PITCH))
        imgui.dummy(0, ROW_PAD + first * ROW_PITCH)
        for i in range(first, last + 1):
            key_row(i, keys[i], ROW_PAD + i * ROW_PITCH)
        imgui.set_cursor_pos_y(list_height(count) - 1)
        imgui.dummy(0, 1)
        STATE["scroll"] = imgui.get_scroll_y()
    imgui.pop_style_var()
    imgui.pop_style_var()


def heading(text, x, width, y):
    text_w = imgui.calc_text_size(text).x
    imgui.set_cursor_pos((x + (width - text_w) / 2, y))
    imgui.text(text)


def draw():
    imgui.set_cursor_pos((MARGIN, MARGIN))
    imgui.text("Sort Criteria")
    heading("Column", *COUNT_COL, HEAD_Y)
    heading("Key type", *TYPE_COL, HEAD_Y)
    heading("Order", *ORDER_COL, HEAD_Y)

    keys = STATE["keys"]
    key_list(keys)
    top = KEYS_TOP + (list_height(min(len(keys), KEYS_VIEW)) if keys else 0) + LIST_GAP
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, FIELD_PAD)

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
    imgui.set_cursor_pos((400, top + 58))
    imgui.set_next_item_width(83)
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
    imgui.pop_style_var()

    buttons_y = top + BUTTON_DY
    imgui.set_cursor_pos((MARGIN, buttons_y))
    imgui.button("Help", BUTTON_W, BUTTON_H)
    imgui.set_cursor_pos((398, buttons_y))
    imgui.button("OK", BUTTON_W, BUTTON_H)
    imgui.set_cursor_pos((487, buttons_y))
    imgui.button("Cancel", BUTTON_W, BUTTON_H)
