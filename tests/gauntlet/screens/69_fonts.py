import meltygui_imgui as imgui

TITLE = "Fonts"
SIZE = (476, 436)

# Layout, in window pixels. Rows and sections are stacked from these values.
PAD = 10            # margin left, right, top and bottom
LABEL_X = 22        # row labels start here
CONTROL_X = 109     # font pickers start here and stretch to the right margin
HEADER_H = 19       # section heading line
GAP = 6             # between a heading and its rows, and between rows
SECTION_GAP = 12    # between sections and before the button row
FRAME_PAD_X = 8     # inside a picker, left and right of its text
BUTTON_H = 34
BUTTON_GAP = 4
BUTTONS = ["Help", "Modify", "Default", "OK", "Cancel"]

STATE = {
    "formula_open": True,                 # the Formula Fonts section is expanded
    "custom_open": True,                  # the Custom Fonts section is expanded
    "formula_fonts": ["Math", "Variables", "Functions", "Numbers", "Text"],
    "custom_fonts": ["Serif", "Sans-serif", "Fixed-width"],
    "row_height": 34,                     # height of every row and picker
}


def rows(prefix, names, y, width, row_h, line):
    """One label and one picker per name, stacked from y. Returns the bottom of the last row."""
    text_y = max(0.0, (row_h - line) / 2)
    for i, name in enumerate(names):
        imgui.set_cursor_pos((LABEL_X, y + text_y))
        imgui.text(f"{name}:")
        imgui.set_cursor_pos((CONTROL_X, y))
        imgui.set_next_item_width(width - CONTROL_X - PAD)
        imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (FRAME_PAD_X, max(0.0, (row_h - line) / 2)))
        if imgui.begin_combo(f"##{prefix}{i}", ""):
            imgui.end_combo()
        imgui.pop_style_var()
        y += row_h + GAP
    return y - GAP


def section(title, key, prefix, names, y, width, row_h, line):
    """A collapsing header that folds its rows. STATE[key] owns the open state. Returns the bottom of the section."""
    imgui.set_cursor_pos((PAD, y))
    imgui.set_next_item_open(STATE[key])
    STATE[key], _ = imgui.collapsing_header(title, None)
    end = y + HEADER_H
    if STATE[key] and names:
        end = rows(prefix, names, end + GAP, width, row_h, line)
    return end


def draw():
    width = imgui.get_window_width()
    row_h = STATE["row_height"]
    line = imgui.get_text_line_height()

    y = PAD
    y = section("Formula Fonts", "formula_open", "formula", STATE["formula_fonts"], y, width, row_h, line)
    y = section("Custom Fonts", "custom_open", "custom", STATE["custom_fonts"], y + SECTION_GAP, width, row_h, line)

    button_w = (width - 2 * PAD - (len(BUTTONS) - 1) * BUTTON_GAP) / len(BUTTONS)
    y += SECTION_GAP
    for i, label in enumerate(BUTTONS):
        imgui.set_cursor_pos((PAD + i * (button_w + BUTTON_GAP), y))
        imgui.button(label, button_w, BUTTON_H)
