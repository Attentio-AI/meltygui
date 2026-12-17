import meltygui_imgui as imgui

TITLE = "Scanner"
SIZE = (701, 859)

LEFT_W = 283                # left column, its border included
BUTTON_H = 34
BUTTON_ROW_GAP = 6          # body to the button row; the body takes the rest of the window
SCAN_BOX_W = 271            # the Left, Top, Right, Bottom box
SCAN_BOX_H = 162
FIELD_X = 63                # field column, measured from the label's left edge
RIGHT_LABEL_W = 111         # drop-down column on the right, measured from the label
TALL_PAD = (6, 10.5)        # framed controls 34 px high, as in the original
CHECK_PAD = (3, 2)          # checkboxes stay 17 px high
PANEL_PAD = (1, 1)          # inside the two column borders
ROW_SPACING = (8, 6)        # 34 px rows every 40 px
BUTTON_GAP = 4
SET_GAP = 50                # empty space between the Options box and the Set button
ARROW_INSET = 16            # drop-down arrow, from the right edge of its button
TEXT_INSET = 8              # drop-down text, from the left edge of its button
TEXT_COLOR = (0.9, 0.9, 0.9, 1.0)

POPUP_PAD = (4, 4)          # drop-down panel: padding and row spacing
POPUP_SPACING = (4, 4)
POPUP_GAP = 2               # between a drop-down and its panel
POPUP_BG = (0.14, 0.17, 0.22, 1.0)   # opaque, so the page under the panel does not show through
TIP_PAD = (8, 6)            # tooltip padding
TIP_GAP = 6                 # between a row and its tooltip

FIELDS = [("Left:", "left"), ("Top:", "top"), ("Right:", "right"), ("Bottom:", "bottom")]
RESOLUTIONS = ["75", "150", "300", "600", "1200"]
SOURCES = ["Flatbed", "ADF front", "ADF back", "ADF duplex", "Transparency", "Slide", "Negative", "Film strip"]
MODES = ["Color", "Grayscale", "Lineart"]
ADVANCED = ["Brightness", "Contrast", "Gamma", "Threshold", "Color mode"]
BOTTOM_BUTTONS = ["Help", "About Device", "Create Preview", "Scan", "Cancel"]
TIPS = {"resolution": "Higher DPI is sharper but slower"}

STATE = {
    "left": 0, "top": 0, "right": 0, "bottom": 0,   # scan area, in pixels
    "advanced": False,                              # lists the advanced options in Options
    "main_height": 306,                             # the Options box, the main region; its height in px
    "open": "source",                               # drop-down whose panel is open: device, resolution, source, mode or None
    "tip_row": "resolution",                        # row whose tooltip shows beside it, or None
    "devices": ["Epson Perfection V600", "Canon CanoScan 9000F"],
    "device": 0, "resolution": 2, "source": 0, "mode": 0,   # chosen item of each drop-down
    "preview_note": "",                             # text under Preview
    "auto_select": False,
    "filename": "",
    "comment": "",
    "vector": 0,
}

# STATE numbers along which the layout jumps: main_height past about 383 px the source panel flips above its button
BREAKS = ("main_height",)


def scan_area():
    imgui.text("Scan Area")
    imgui.indent(8)
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (3, 3))
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, ROW_SPACING)
    with imgui.begin_child("scan_box", SCAN_BOX_W, SCAN_BOX_H, True):
        for label, key in FIELDS:
            imgui.align_text_to_frame_padding()
            imgui.text(label)
            imgui.same_line(FIELD_X)
            imgui.set_next_item_width(-1)
            _, STATE[key] = imgui.input_int(f"##{key}", STATE[key])
    imgui.pop_style_var(2)
    imgui.unindent(8)
    imgui.spacing()
    imgui.text("Preview")
    imgui.text_wrapped(STATE["preview_note"])
    imgui.separator()


def drop_down(key, items, room_bottom):
    """A framed button showing the chosen item. Its panel opens under it, or above it when the body has no room below."""
    if imgui.button(f"##{key}", -1, BUTTON_H):
        STATE["open"] = None if STATE["open"] == key else key
    top = imgui.get_item_rect_min()
    right = imgui.get_item_rect_max()
    value = STATE[key]
    draw_list = imgui.get_window_draw_list()
    draw_list.add_text(top.x + TEXT_INSET, top.y + (BUTTON_H - imgui.get_text_line_height()) / 2, TEXT_COLOR,
                       items[value] if value < len(items) else "")
    mid = top.y + BUTTON_H / 2
    draw_list.add_triangle_filled(right.x - ARROW_INSET, mid - 3, right.x - ARROW_INSET + 8, mid - 3,
                                  right.x - ARROW_INSET + 4, mid + 3, TEXT_COLOR)
    if STATE["open"] != key:
        return

    panel = f"{key}_panel"
    if not imgui.is_popup_open(panel):
        imgui.open_popup(panel)
    panel_h = max(len(items), 1) * (imgui.get_text_line_height() + POPUP_SPACING[1]) + 2 * POPUP_PAD[1] + 2
    if right.y + POPUP_GAP + panel_h <= room_bottom:
        imgui.set_next_window_position(top.x, right.y + POPUP_GAP)
    else:
        imgui.set_next_window_position(top.x, top.y - POPUP_GAP, pivot_y=1.0)
    imgui.set_next_window_size(right.x - top.x, 0)
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, POPUP_PAD)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, POPUP_SPACING)
    imgui.push_style_color(imgui.COLOR_POPUP_BACKGROUND, *POPUP_BG)
    if imgui.begin_popup(panel):
        if not items:
            imgui.text_disabled("No choices")
        for i, name in enumerate(items):
            clicked, _ = imgui.selectable(name, i == value)
            if clicked:
                STATE[key] = i
                STATE["open"] = None
                imgui.close_current_popup()
        imgui.end_popup()
    imgui.pop_style_color()
    imgui.pop_style_var(2)


def tooltip(text, row):
    """A tooltip to the left of the row, or to its right when the left has no room."""
    width = imgui.calc_text_size(text).x + 2 * TIP_PAD[0] + 2
    x = row[0] - TIP_GAP - width
    if x < 0:
        x = row[0] + RIGHT_LABEL_W + TIP_GAP
    imgui.set_next_window_position(x, row[1])
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, TIP_PAD)
    imgui.begin_tooltip()
    imgui.text(text)
    imgui.end_tooltip()
    imgui.pop_style_var()


def labelled_row(label, key, items, room_bottom):
    start = imgui.get_cursor_screen_pos()
    imgui.align_text_to_frame_padding()
    imgui.text(label)
    imgui.same_line(RIGHT_LABEL_W)
    imgui.set_next_item_width(-1)
    drop_down(key, items, room_bottom)
    return start.x, start.y


def options(room_bottom, rows):
    imgui.push_item_width(-1)
    rows["device"] = labelled_row("Device used", "device", STATE["devices"], room_bottom)
    rows["resolution"] = labelled_row("Resolution [DPI]", "resolution", RESOLUTIONS, room_bottom)
    imgui.separator()
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, CHECK_PAD)
    _, STATE["advanced"] = imgui.checkbox("Show advanced options", STATE["advanced"])
    imgui.pop_style_var()
    imgui.text("Options:")
    with imgui.begin_child("options", 0, STATE["main_height"], True):
        if STATE["advanced"]:
            for name in ADVANCED:
                imgui.selectable(name, False)
    imgui.separator()
    imgui.dummy(0, SET_GAP)
    imgui.button("Set", -1, BUTTON_H)
    drop_down("source", SOURCES, room_bottom)
    drop_down("mode", MODES, room_bottom)
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, CHECK_PAD)
    _, STATE["auto_select"] = imgui.checkbox("##auto_select", STATE["auto_select"])
    imgui.pop_style_var()
    _, STATE["filename"] = imgui.input_text("##filename", STATE["filename"], 256)
    _, STATE["comment"] = imgui.input_text("##comment", STATE["comment"], 256)
    imgui.text("Vector element")
    _, STATE["vector"] = imgui.input_int("##vector", STATE["vector"])
    imgui.pop_item_width()


def bottom_buttons():
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (BUTTON_GAP, BUTTON_GAP))
    width = (imgui.get_content_region_available().x - BUTTON_GAP * (len(BOTTOM_BUTTONS) - 1)) / len(BOTTOM_BUTTONS)
    for i, name in enumerate(BOTTOM_BUTTONS):
        if i:
            imgui.same_line()
        imgui.button(name, width, BUTTON_H)
    imgui.pop_style_var()


def draw():
    body_top = imgui.get_cursor_screen_pos().y
    body_h = imgui.get_content_region_available().y - BUTTON_H - BUTTON_ROW_GAP
    room_bottom = body_top + body_h     # a panel may not cover the button row
    rows = {}
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, PANEL_PAD)
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, TALL_PAD)
    with imgui.begin_child("left", LEFT_W, body_h, True):
        scan_area()
    imgui.same_line(0, BUTTON_GAP)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, ROW_SPACING)
    with imgui.begin_child("right", 0, body_h, True):
        options(room_bottom, rows)
    imgui.pop_style_var()
    imgui.pop_style_var(2)
    bottom_buttons()
    text = TIPS.get(STATE["tip_row"])
    if text and STATE["tip_row"] in rows:
        tooltip(text, rows[STATE["tip_row"]])
