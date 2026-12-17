import meltygui_imgui as imgui

TITLE = "Hangul/Hanja Conversion"
SIZE = (652, 384)
STATE = {
    "format_open": True,      # the Format branch: folds its 2x2 grid away
    "mode": 0,                # Hangul/Hanja, Hanja (Hangul), Hangul (Hanja)
    "format": -1,             # Hanja above, Hanja below, Hangul above, Hangul below
    "original": "Hanja",      # the Original row, wraps onto more lines
    "word": "",               # the Word field
    "suggestions": [],        # rows of the Suggestions list
    "replace_by_char": False,
    "hangul_only": False,
    "hanja_only": False,
}

# Geometry in window pixels. Change a value here to move the screen.
LABEL_X = 16
FIELD_X = 97
EDGE = 10                     # outer margin of the window
GAP = 12                      # between sections
ROW = 23                      # a radio, checkbox or label line
BUTTON_W = 155                # right column
BUTTON_H = 34
FOOT_W = 85                   # Help, OK, Cancel
FIND_W = 60
GROUP_H = 71                  # the two Suggestions boxes
ICON = 16
ORANGE = (0.95, 0.6, 0.2, 1.0)
RIGHT_BUTTONS_Y = (10, 50, 90, 130)
REPLACE_CHECK_Y = 175
OPTIONS_Y = 210
MODES = ("Hangul/Hanja", "Hanja (Hangul)", "Hangul (Hanja)")
MODE_X = (FIELD_X, 221, 351)
# name, radio x, icon x, grid row (0 above, 1 below)
FORMAT_CELLS = (
    ("Hanja above", 135, 179, 0),
    ("Hanja below", 328, 371, 0),
    ("Hangul above", 131, 179, 1),
    ("Hangul below", 323, 371, 1),
)
FORMAT_ROW_Y = (4, 55)        # icon top, from the grid top
FORMAT_ROW_H = 16             # icon height above its radio


def at(x, y):
    """Move the cursor to window pixel (x, y); returns the screen position for painting."""
    imgui.set_cursor_pos((x, y))
    p = imgui.get_cursor_screen_pos()
    return p.x, p.y


def draw():
    draw_list = imgui.get_window_draw_list()
    w = imgui.get_window_width()
    right = w - EDGE - BUTTON_W                  # button column: 481
    field_w = right - 12 - FIELD_X               # Original text, Word field and Find: 372

    # Original: the label and the wrapped word
    y = 10
    at(LABEL_X, y)
    imgui.text("Original")
    at(FIELD_X, y)
    imgui.push_text_wrap_pos(FIELD_X + field_w)
    imgui.text(STATE["original"])
    imgui.pop_text_wrap_pos()
    y += max(ROW, imgui.calc_text_size(STATE["original"], wrap_width=field_w).y) + GAP

    # Word: a tall field and its Find button
    at(LABEL_X, y + 8)
    imgui.text("Word")
    at(FIELD_X, y)
    imgui.set_next_item_width(field_w - FIND_W - 6)
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (4, 10.5))
    _, STATE["word"] = imgui.input_text("##word", STATE["word"], 128)
    imgui.pop_style_var()
    at(FIELD_X + field_w - FIND_W, y)
    imgui.button("Find", FIND_W, BUTTON_H)
    y += BUTTON_H + GAP

    # Suggestions: a list and a second box beside it
    at(LABEL_X, y + 28)
    imgui.text("Suggestions")
    at(98, y)
    with imgui.begin_child("suggestions", 158, GROUP_H, True):
        for i, text in enumerate(STATE["suggestions"]):
            imgui.selectable(f"{text}##{i}")
    at(264, y)
    with imgui.begin_child("suggestion_entry", 204, GROUP_H, True):
        pass
    y += GROUP_H + GAP

    # Direction radios
    for i, (text, x) in enumerate(zip(MODES, MODE_X)):
        at(x, y)
        if imgui.radio_button(text, STATE["mode"] == i):
            STATE["mode"] = i
    y += ROW + GAP

    # Format branch: its 2x2 grid of icon and radio, folded by STATE["format_open"]
    grid_top = y
    label_y = grid_top + 20
    imgui.set_next_item_open(STATE["format_open"])
    at(LABEL_X, label_y)
    STATE["format_open"] = imgui.tree_node("Format")
    if STATE["format_open"]:
        for i, (text, radio_x, icon_x, row) in enumerate(FORMAT_CELLS):
            top = grid_top + FORMAT_ROW_Y[row]
            ix, iy = at(icon_x, top)
            draw_list.add_rect_filled(ix, iy, ix + ICON, iy + ICON, ORANGE, 2)
            at(radio_x, top + FORMAT_ROW_H)
            if imgui.radio_button(text, STATE["format"] == i):
                STATE["format"] = i
        imgui.tree_pop()
        y = grid_top + FORMAT_ROW_Y[1] + FORMAT_ROW_H + ROW
    else:
        y = label_y + ROW
    y += GAP

    # Conversion: two checkboxes
    at(LABEL_X, y)
    imgui.text("Conversion")
    at(FIELD_X, y)
    _, STATE["hangul_only"] = imgui.checkbox("Hangul only", STATE["hangul_only"])
    at(204, y)
    _, STATE["hanja_only"] = imgui.checkbox("Hanja only", STATE["hanja_only"])
    left_bottom = y + ROW

    # Button column, top right
    for text, top in zip(("Ignore", "Always Ignore", "Replace", "Always Replace"), RIGHT_BUTTONS_Y):
        at(right, top)
        imgui.button(text, BUTTON_W, BUTTON_H)
    at(right, REPLACE_CHECK_Y)
    _, STATE["replace_by_char"] = imgui.checkbox("Replace by character", STATE["replace_by_char"])
    at(right, OPTIONS_Y)
    imgui.button("Options...", BUTTON_W, BUTTON_H)

    # Footer row under both columns
    foot_y = max(left_bottom, OPTIONS_Y + BUTTON_H) + GAP // 2 + 4
    at(EDGE, foot_y)
    imgui.button("Help", FOOT_W, BUTTON_H)
    at(w - EDGE - FOOT_W - 4 - FOOT_W, foot_y)
    imgui.button("OK", FOOT_W, BUTTON_H)
    at(w - EDGE - FOOT_W, foot_y)
    imgui.button("Cancel", FOOT_W, BUTTON_H)
