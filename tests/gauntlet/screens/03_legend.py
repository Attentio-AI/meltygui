import contextlib

import meltygui_imgui as imgui

TITLE = "Legend"
SIZE = (487, 381)

STATE = {
    "category": 0,           # Error Category radio: 0 None, 1 Constant, 2 Percentage, 3 range combo, 4 Cell Range
    "range": 0,              # the range combo's item
    "indicator": 0,          # Error Indicator radio: 0 both, 1 positive, 2 negative
    "same_value": False,     # hides the Negative row
    "label_width": 84,       # width of the parameter labels, moves the spin and entry
    "positive": 0.0,
    "positive_range": "",
    "negative": 0.0,
    "negative_range": "",
}

RANGES = ["Sheet1.A1:A10", "Sheet1.B1:B10"]
CATEGORIES = ["None", "Constant Value", "Percentage", None, "Cell Range"]   # index 3: the unlabelled radio with the combo
INDICATORS = ["Positive and Negative", "Positive", "Negative"]

FRAME_PAD_X = 4          # radios, checkboxes, labels
FRAME_PAD_Y = 5          # 23 px rows
FIELD_PAD_Y = 10.5       # 34 px inputs, combos, buttons
ITEM_SPACING = 6         # the gap between rows
HEADING_GAP = 0          # extra space under a heading, on top of ITEM_SPACING
ICON_W = 16
ICON_COLOR = (0.9, 0.2, 0.2, 1.0)
ROW_H = 23
FIELD_H = 34
SPIN_W = 132
BUTTON_W = 36
SECTION_GAP = 12         # gap before the buttons row
BOTTOM_BUTTON_W = 85
FIELD_GAP = 12           # between fields in a parameter row
RIGHT_MARGIN = 8

HEADING_INDENT = 8       # heading at x 16
RADIO_INDENT = 12        # radios and checkbox at x 28
FIELD_X = 28             # absolute x of a row under a heading (same_line takes absolute x)
COLUMN_INDENT = 6        # right column at x 250
ICON_INDENT = 12         # error indicator icon at x 262
INDICATOR_LABEL_X = 290
RANGE_COMBO_X = 50
COMBO_W = 156
BUTTON_ROW_INDENT = 2    # Help at x 10


@contextlib.contextmanager
def style(var, value):
    imgui.push_style_var(var, value)
    try:
        yield
    finally:
        imgui.pop_style_var()


@contextlib.contextmanager
def indented(width):
    imgui.indent(width)
    try:
        yield
    finally:
        imgui.unindent(width)


def heading(text):
    imgui.text(text)
    imgui.dummy(0, HEADING_GAP)


def radio(index, label):
    if imgui.radio_button(label, STATE["category"] == index):
        STATE["category"] = index


def range_row():
    with style(imgui.STYLE_FRAME_PADDING, (FRAME_PAD_X, FIELD_PAD_Y)):
        if imgui.radio_button("##range", STATE["category"] == 3):
            STATE["category"] = 3
        imgui.same_line(RANGE_COMBO_X)
        imgui.set_next_item_width(COMBO_W)
        _, STATE["range"] = imgui.combo("##range_combo", STATE["range"], RANGES)


def error_category():
    heading("Error Category")
    with indented(RADIO_INDENT):
        radio(0, "None")
        radio(1, "Constant Value")
        radio(2, "Percentage")
        range_row()
        radio(4, "Cell Range")


def error_indicator():
    heading("Error Indicator")
    with indented(ICON_INDENT):
        for index, label in enumerate(INDICATORS):
            imgui.dummy(ICON_W, ROW_H)
            corner = imgui.get_item_rect_min()
            imgui.get_window_draw_list().add_rect_filled(
                corner.x, corner.y, corner.x + ICON_W, corner.y + ROW_H, ICON_COLOR, 3)
            imgui.same_line()
            if imgui.radio_button(label, STATE["indicator"] == index):
                STATE["indicator"] = index


def parameter(label, key, right):
    spin_x = FIELD_X + STATE["label_width"] + FIELD_GAP
    entry_x = spin_x + SPIN_W + FIELD_GAP
    button_x = right - RIGHT_MARGIN - BUTTON_W
    entry_w = max(60, button_x - FIELD_GAP - entry_x)
    with style(imgui.STYLE_FRAME_PADDING, (FRAME_PAD_X, FIELD_PAD_Y)):
        imgui.align_text_to_frame_padding()
        imgui.text(label)
        imgui.same_line(spin_x)
        imgui.set_next_item_width(SPIN_W)
        _, STATE[key] = imgui.input_float(f"##{key}", STATE[key], 1.0, 1.0, "%.2f")
        imgui.same_line(entry_x)
        imgui.set_next_item_width(entry_w)
        _, STATE[key + "_range"] = imgui.input_text(f"##{key}_range", STATE[key + "_range"], 64)
        imgui.same_line(button_x)
        imgui.button(f"X##{key}", BUTTON_W, FIELD_H)


def parameters(right):
    heading("Parameters")
    with indented(RADIO_INDENT):
        if STATE["indicator"] != 2:
            parameter("Positive (+)", "positive", right)
        if STATE["indicator"] != 1 and not STATE["same_value"]:
            parameter("Negative (-)", "negative", right)
        _, STATE["same_value"] = imgui.checkbox("Same value for both", STATE["same_value"])


def buttons(right):
    imgui.dummy(0, SECTION_GAP)
    with style(imgui.STYLE_FRAME_PADDING, (FRAME_PAD_X, FIELD_PAD_Y)):
        with indented(BUTTON_ROW_INDENT):
            imgui.button("Help", BOTTOM_BUTTON_W, FIELD_H)
        cancel_x = right - 2 - BOTTOM_BUTTON_W
        imgui.same_line(cancel_x - 4 - BOTTOM_BUTTON_W)
        imgui.button("OK", BOTTOM_BUTTON_W, FIELD_H)
        imgui.same_line(cancel_x)
        imgui.button("Cancel", BOTTOM_BUTTON_W, FIELD_H)


def draw():
    right = imgui.get_cursor_pos().x + imgui.get_content_region_available().x
    with style(imgui.STYLE_ITEM_SPACING, (ITEM_SPACING, ITEM_SPACING)), \
            style(imgui.STYLE_FRAME_PADDING, (FRAME_PAD_X, FRAME_PAD_Y)):
        imgui.columns(2, "top", False)
        with indented(HEADING_INDENT):
            error_category()
        imgui.next_column()
        with indented(COLUMN_INDENT):
            error_indicator()
        imgui.columns(1)
        with indented(HEADING_INDENT):
            parameters(right)
        buttons(right)
