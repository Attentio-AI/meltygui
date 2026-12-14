import meltygui_imgui as imgui

TITLE = "Bullets and Numbering"
SIZE = (543, 782)

# Layout. Gaps are the space between one item's bottom and the next one's top.
SIDEBAR_W = 86          # Level column, its gutter included
GUTTER = 10             # space between the Level list and the settings
SETTINGS_W = 285        # settings column, its gutter included
SETTINGS_PAD = 5        # inside the settings column, in from its edge
LABEL_W = 97            # label cell of a settings row
LABEL_INDENT = 7        # labels sit this far in from the section heading (ImGui insets cells by 5)
VALUE_W = 168           # value cell: fields, spins and buttons
ROW_H = 34              # framed control
CHECK_H = 23            # checkbox and radio rows
ITEM_GAP = 3            # ImGui adds this after every item
HEADING_GAP = 12        # heading to its first row
SECTION_GAP = 6         # last row of a section to the next heading
BOTTOM_GAP = 13         # settings to the button row
BUTTON_W = 85
BUTTON_H = 34
APPLY_W = 132
ALIGN_W = 36
ALIGN_GAP = 6
RED = (0.86, 0.2, 0.2, 1.0)
TYPES = ["Bullet", "Number", "Image"]

STATE = {
    "sidebar_w": SIDEBAR_W,  # Level column width: halve it to narrow the list
    "preview": True,         # the Preview column is shown
    "levels": [],            # rows of the Level list
    "level": 0,
    "type": 0,
    "color": "",
    "start_at": 1,
    "before": "",
    "after": "",
    "width": 0.0,
    "height": 0.0,
    "rel_size": 100,
    "keep_ratio": False,
    "indent": 0.0,
    "pos_width": 0.0,
    "relative": False,
    "scope": 0,
}


def gap(total):
    imgui.dummy(0, total - 2 * ITEM_GAP)


def heading(text, total=HEADING_GAP):
    imgui.text(text)
    gap(total)


def label(text=""):
    if text:
        imgui.indent(LABEL_INDENT)
        imgui.align_text_to_frame_padding()
        imgui.text(text)
        imgui.unindent(LABEL_INDENT)
    imgui.next_column()


def row_end():
    imgui.next_column()


def settings_column():
    imgui.indent(SETTINGS_PAD)
    heading("Properties")
    imgui.columns(2, "properties", False)
    imgui.set_column_width(0, LABEL_W)
    label("Type:")
    imgui.set_next_item_width(VALUE_W)
    _, STATE["type"] = imgui.combo("##type", STATE["type"], TYPES)
    row_end()
    label("Character:")
    imgui.button("Select...", VALUE_W, ROW_H)
    row_end()
    label("Color:")
    imgui.set_next_item_width(VALUE_W)
    _, STATE["color"] = imgui.input_text("##color", STATE["color"], 32)
    row_end()
    label()
    imgui.button("Select image...", VALUE_W, ROW_H)
    row_end()
    label("Start at:")
    imgui.set_next_item_width(VALUE_W)
    _, STATE["start_at"] = imgui.input_int("##start", STATE["start_at"])
    row_end()
    imgui.columns(1)

    gap(SECTION_GAP)
    heading("Separator")
    imgui.columns(2, "separator", False)
    imgui.set_column_width(0, LABEL_W)
    label("Before:")
    imgui.set_next_item_width(VALUE_W)
    _, STATE["before"] = imgui.input_text("##before", STATE["before"], 64)
    row_end()
    label("After:")
    imgui.set_next_item_width(VALUE_W)
    _, STATE["after"] = imgui.input_text("##after", STATE["after"], 64)
    row_end()
    imgui.columns(1)

    gap(SECTION_GAP)
    heading("Size")
    imgui.columns(2, "size", False)
    imgui.set_column_width(0, LABEL_W)
    label("Width:")
    imgui.set_next_item_width(VALUE_W)
    _, STATE["width"] = imgui.input_float("##size_w", STATE["width"])
    row_end()
    label("Height:")
    imgui.set_next_item_width(VALUE_W)
    _, STATE["height"] = imgui.input_float("##size_h", STATE["height"])
    row_end()
    label("Rel. size:")
    imgui.set_next_item_width(VALUE_W)
    _, STATE["rel_size"] = imgui.input_int("##rel", STATE["rel_size"])
    row_end()
    label()
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (6, 0.5))
    imgui.indent(LABEL_INDENT)
    _, STATE["keep_ratio"] = imgui.checkbox("Keep ratio", STATE["keep_ratio"])
    imgui.unindent(LABEL_INDENT)
    imgui.pop_style_var()
    imgui.dummy(0, CHECK_H - 14 - 2 * ITEM_GAP)
    row_end()
    imgui.columns(1)

    gap(SECTION_GAP)
    heading("Position")
    imgui.columns(2, "position", False)
    imgui.set_column_width(0, LABEL_W)
    label("Indent:")
    imgui.set_next_item_width(VALUE_W)
    _, STATE["indent"] = imgui.input_float("##indent", STATE["indent"])
    row_end()
    label("Width:")
    imgui.set_next_item_width(VALUE_W)
    _, STATE["pos_width"] = imgui.input_float("##pos_w", STATE["pos_width"])
    row_end()
    label()
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (6, 0.5))
    imgui.indent(LABEL_INDENT)
    _, STATE["relative"] = imgui.checkbox("Relative", STATE["relative"])
    imgui.unindent(LABEL_INDENT)
    imgui.pop_style_var()
    imgui.dummy(0, CHECK_H - 14 - 2 * ITEM_GAP)
    row_end()
    label("Alignment:")
    draw_list = imgui.get_window_draw_list()
    for i in range(3):
        if i:
            imgui.same_line(0, ALIGN_GAP)
        imgui.button(f"##align{i}", ALIGN_W, ROW_H)
        x0, y0 = imgui.get_item_rect_min()
        x1, y1 = imgui.get_item_rect_max()
        draw_list.add_circle_filled((x0 + x1) / 2, (y0 + y1) / 2, 7, RED, 24)
    row_end()
    imgui.columns(1)

    gap(SECTION_GAP)
    heading("Scope")
    imgui.columns(2, "scope", False)
    imgui.set_column_width(0, LABEL_W)
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (6, 0.5))
    with imgui.begin_group():
        imgui.indent(LABEL_INDENT)
        if imgui.radio_button("Slide", STATE["scope"] == 0):
            STATE["scope"] = 0
        gap(CHECK_H - 14 + ITEM_GAP)
        if imgui.radio_button("Selection", STATE["scope"] == 1):
            STATE["scope"] = 1
        imgui.unindent(LABEL_INDENT)
    imgui.pop_style_var()
    imgui.next_column()
    imgui.dummy(0, 4)
    imgui.button("Apply to Master", APPLY_W, ROW_H)
    row_end()
    imgui.columns(1)
    imgui.unindent(SETTINGS_PAD)


def draw():
    main_h = imgui.get_content_region_available().y - BOTTOM_GAP - BUTTON_H
    bottom = imgui.get_cursor_screen_pos().y + main_h
    settings_w = SETTINGS_W
    preview = STATE["preview"]

    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (4, ITEM_GAP))
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (6, 10.5))
    imgui.columns(3 if preview else 2, "page", False)
    imgui.set_column_width(0, STATE["sidebar_w"])
    if preview:
        imgui.set_column_width(1, settings_w)

    heading("Level")
    with imgui.begin_child("levels", STATE["sidebar_w"] - GUTTER, bottom - imgui.get_cursor_screen_pos().y, True):
        for i, name in enumerate(STATE["levels"]):
            clicked, _ = imgui.selectable(name, STATE["level"] == i)
            if clicked:
                STATE["level"] = i
    imgui.next_column()

    with imgui.begin_child("settings", settings_w if preview else 0, main_h, False):
        settings_column()
    imgui.next_column()

    if preview:
        heading("Preview")
        with imgui.begin_child("preview", 0, bottom - imgui.get_cursor_screen_pos().y, True):
            pass
    imgui.columns(1)

    gap(BOTTOM_GAP)
    spare = imgui.get_content_region_available().x - 4 * BUTTON_W - 4 * 4
    imgui.button("Help", BUTTON_W, BUTTON_H)
    imgui.same_line()
    imgui.dummy(spare, 0)
    for name in ("Reset", "OK", "Cancel"):
        imgui.same_line()
        imgui.button(name, BUTTON_W, BUTTON_H)
    imgui.pop_style_var()
    imgui.pop_style_var()
