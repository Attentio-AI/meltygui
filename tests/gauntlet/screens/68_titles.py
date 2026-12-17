import meltygui_imgui as imgui

TITLE = "Titles"
SIZE = (283, 402)

DIALOG_PAD = 10     # margin from the window edge to the content
ROW_H = 34          # one label and its framed field
ROW_GAP = 6         # between two rows of a section
HEAD_H = 19         # a section heading
SECTION_GAP = 12    # from a section to the next one, and to the buttons
SPLIT_W = 4         # the bar between the label column and the fields: drag it to resize the labels
LABEL_MIN = 56      # the label column never narrower than this ("Subtitle" fits)
FIELD_MIN = 80      # nor the fields narrower than this
INDENT = 12         # axis rows sit under their heading
BUTTON_GAP = 4
BUTTON_H = 34
BUTTONS = ("Help", "OK", "Cancel")

STATE = {
    "label_w": 56,           # label column width, the bar drags it
    "axes_open": True,       # clicking the Axes heading shows or hides its rows
    "secondary_open": True,  # the same for Secondary Axes
    "top": [{"label": "Title", "text": ""}, {"label": "Subtitle", "text": ""}],
    "axes": [{"label": "X axis", "text": ""}, {"label": "Y axis", "text": ""}, {"label": "Z axis", "text": ""}],
    "secondary": [{"label": "X axis", "text": ""}, {"label": "Y axis", "text": ""}],
}


def clamp(value, low, high):
    return max(low, min(value, high))


def rows_block(name, rows, indent, y, width):
    """Labels and fields side by side in two child windows; the bar between them drags STATE['label_w']."""
    text_h = imgui.get_text_line_height()
    pad_y = (ROW_H - text_h) / 2
    height = len(rows) * ROW_H + (len(rows) - 1) * ROW_GAP
    label_col = clamp(STATE["label_w"], LABEL_MIN, width - SPLIT_W - FIELD_MIN)
    field_w = width - label_col - SPLIT_W

    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, 0))
    imgui.set_cursor_pos((DIALOG_PAD + indent, y))
    with imgui.begin_child(f"{name}_labels", label_col - indent, height, False):
        for i, row in enumerate(rows):
            imgui.set_cursor_pos((0, i * (ROW_H + ROW_GAP) + pad_y))
            imgui.text(row["label"])
    imgui.same_line(0, 0)
    imgui.invisible_button(f"{name}_split", SPLIT_W, height)
    if imgui.is_item_active():
        STATE["label_w"] = clamp(STATE["label_w"] + imgui.get_io().mouse_delta.x, LABEL_MIN, width - SPLIT_W - FIELD_MIN)
    imgui.same_line(0, 0)
    with imgui.begin_child(f"{name}_fields", field_w, height, False):
        imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (6, pad_y))
        for i, row in enumerate(rows):
            imgui.set_cursor_pos((0, i * (ROW_H + ROW_GAP)))
            imgui.set_next_item_width(field_w)
            changed, value = imgui.input_text(f"##{name}{i}", row["text"], 256)
            if changed:
                row["text"] = value
        imgui.pop_style_var()
    imgui.pop_style_var(2)
    return y + height


def section(title, key, rows, y, width):
    """A bold heading in the original; here a click on it shows or hides the rows under it."""
    imgui.set_cursor_pos((DIALOG_PAD, y))
    imgui.text(title)
    imgui.set_cursor_pos((DIALOG_PAD, y))
    if imgui.invisible_button(f"{key}_head", width, HEAD_H):
        STATE[key] = not STATE[key]
    y += HEAD_H
    if STATE[key] and rows:
        y = rows_block(key, rows, INDENT, y + ROW_GAP, width)
    return y + SECTION_GAP


def draw():
    width = imgui.get_window_width() - 2 * DIALOG_PAD
    y = rows_block("top", STATE["top"], 0, DIALOG_PAD, width) + SECTION_GAP
    y = section("Axes", "axes_open", STATE["axes"], y, width)
    y = section("Secondary Axes", "secondary_open", STATE["secondary"], y, width)

    button_w = (width - 2 * BUTTON_GAP) / len(BUTTONS)
    for i, label in enumerate(BUTTONS):
        imgui.set_cursor_pos((DIALOG_PAD + i * (button_w + BUTTON_GAP), y))
        imgui.button(label, button_w, BUTTON_H)
