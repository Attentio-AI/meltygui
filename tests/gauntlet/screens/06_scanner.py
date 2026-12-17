import meltygui_imgui as imgui

TITLE = "Scanner"
SIZE = (701, 859)

LEFT_W = 283                # left column, its border included
BODY_H = 803                # both columns; the button row sits under them
SCAN_BOX_W = 271            # the Left, Top, Right, Bottom box
SCAN_BOX_H = 162
FIELD_X = 63                # field column, measured from the label's left edge
RIGHT_LABEL_W = 111         # combo column on the right, measured from the label
TALL_PAD = (6, 10.5)        # framed controls 34 px high, as in the original
CHECK_PAD = (3, 2)          # checkboxes stay 17 px high
PANEL_PAD = (1, 1)          # inside the two column borders
ROW_SPACING = (8, 6)        # 34 px rows every 40 px
BUTTON_H = 34
BUTTON_GAP = 4
SET_GAP = 50                # empty space between the Options box and the Set button

FIELDS = [("Left:", "left"), ("Top:", "top"), ("Right:", "right"), ("Bottom:", "bottom")]
ADVANCED = ["Brightness", "Contrast", "Gamma", "Threshold", "Color mode"]
BOTTOM_BUTTONS = ["Help", "About Device", "Create Preview", "Scan", "Cancel"]

STATE = {
    "left": 0, "top": 0, "right": 0, "bottom": 0,   # scan area, in pixels
    "advanced": False,                              # lists the advanced options in Options
    "options_height": 306,                          # height of the Options box
    "preview_note": "",                             # text under Preview
    "auto_select": False,
    "filename": "",
    "comment": "",
    "vector": 0,
}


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


def labelled_row(label, field):
    imgui.align_text_to_frame_padding()
    imgui.text(label)
    imgui.same_line(RIGHT_LABEL_W)
    imgui.set_next_item_width(-1)
    field()


def options():
    imgui.push_item_width(-1)
    labelled_row("Device used", lambda: imgui.combo("##device", 0, [""]))
    labelled_row("Resolution [DPI]", lambda: imgui.combo("##resolution", 0, [""]))
    imgui.separator()
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, CHECK_PAD)
    _, STATE["advanced"] = imgui.checkbox("Show advanced options", STATE["advanced"])
    imgui.pop_style_var()
    imgui.text("Options:")
    with imgui.begin_child("options", 0, STATE["options_height"], True):
        if STATE["advanced"]:
            for name in ADVANCED:
                imgui.selectable(name, False)
    imgui.separator()
    imgui.dummy(0, SET_GAP)
    imgui.button("Set", -1, BUTTON_H)
    imgui.combo("##source", 0, [""])
    imgui.combo("##mode", 0, [""])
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
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, PANEL_PAD)
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, TALL_PAD)
    with imgui.begin_child("left", LEFT_W, BODY_H, True):
        scan_area()
    imgui.same_line(0, BUTTON_GAP)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, ROW_SPACING)
    with imgui.begin_child("right", 0, BODY_H, True):
        options()
    imgui.pop_style_var()
    imgui.pop_style_var(2)
    bottom_buttons()
