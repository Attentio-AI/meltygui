import meltygui_imgui as imgui

TITLE = "Live Data Streams"
SIZE = (574, 378)

# Layout levers: the page child sits 8 px inside the window and pads 2 px more, so content starts at 10.
PAGE_PAD = 2
INDENT = 12           # one step of nesting: a group's items sit 12 px right of its heading
ROW_GAP_X = 12        # space between a label, its field and the next control
BLOCK_GAP = 12        # space between a block of rows and the next block
COLUMN_LEFT = 278     # width of the left column of the bottom section
BUTTON_WIDTH = 85
BROWSE_WIDTH = 92
FOOTER_GAP = 4
FOOTER_HEIGHT = 33    # a 34 px button row, one px less as the frame padding gives it

STATE = {
    "item_gap": 6.0,         # vertical space between rows (ItemSpacing y)
    "control_pad": 10.0,     # vertical frame padding of inputs and buttons: 34 px tall
    "radio_pad": 5.0,        # vertical frame padding of radio buttons and checkboxes: 23 px tall
    "address_mode": False,   # "address,value" chosen: the range field goes away
    "arrival": 1,            # 0 move existing data down, 1 move the range down, 2 overwrite
    "limited": True,         # "Limit to" row count shown, otherwise "Unlimited"
    "limit_rows": "1000",
    "url": "",
    "range": "",
    "refresh_on_empty": True,
}

ARRIVAL_CHOICES = ["Move existing data down", "Move the range down", "Overwrite existing data"]


def source_section():
    imgui.text("Source Stream")
    imgui.align_text_to_frame_padding()
    imgui.text("URL:")
    imgui.same_line()
    imgui.set_next_item_width(-(BROWSE_WIDTH + ROW_GAP_X))
    _, STATE["url"] = imgui.input_text("##url", STATE["url"], 512)
    imgui.same_line()
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (ROW_GAP_X, BLOCK_GAP))
    imgui.button("Browse...", BROWSE_WIDTH, 0)
    imgui.pop_style_var()

    imgui.text("Interpret stream data as")
    imgui.indent(2 * INDENT)
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (3, STATE["radio_pad"]))
    if imgui.radio_button("value1,value2,...,valueN, and fill into range:", not STATE["address_mode"]):
        STATE["address_mode"] = False
    if not STATE["address_mode"]:
        imgui.same_line()
        imgui.set_next_item_width(-1)
        imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (3, STATE["control_pad"]))
        _, STATE["range"] = imgui.input_text("##range", STATE["range"], 256)
        imgui.pop_style_var()
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (ROW_GAP_X, BLOCK_GAP))
    if imgui.radio_button("address,value", STATE["address_mode"]):
        STATE["address_mode"] = True
    imgui.pop_style_var()
    imgui.pop_style_var()
    imgui.unindent(2 * INDENT)

    imgui.indent(INDENT)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (ROW_GAP_X, BLOCK_GAP))
    _, STATE["refresh_on_empty"] = imgui.checkbox("Empty lines trigger UI refresh", STATE["refresh_on_empty"])
    imgui.pop_style_var()
    imgui.unindent(INDENT)


def arrival_column():
    imgui.text("When New Data Arrives")
    imgui.indent(INDENT)
    for index, label in enumerate(ARRIVAL_CHOICES):
        if imgui.radio_button(label, STATE["arrival"] == index):
            STATE["arrival"] = index
    imgui.unindent(INDENT)


def limit_column():
    imgui.text("Maximal Amount of Rows")
    imgui.indent(INDENT)
    if imgui.radio_button("Limit to:", STATE["limited"]):
        STATE["limited"] = True
    if STATE["limited"]:
        imgui.same_line()
        imgui.set_next_item_width(-1)
        _, STATE["limit_rows"] = imgui.input_text("##limit", STATE["limit_rows"], 12)
    if imgui.radio_button("Unlimited", not STATE["limited"]):
        STATE["limited"] = False
    imgui.unindent(INDENT)


def footer(width):
    imgui.button("Help", BUTTON_WIDTH, 0)
    imgui.same_line(width - 2 * BUTTON_WIDTH - FOOTER_GAP)
    imgui.button("OK", BUTTON_WIDTH, 0)
    imgui.same_line()
    imgui.button("Cancel", BUTTON_WIDTH, 0)


def draw():
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (PAGE_PAD, PAGE_PAD))
    with imgui.begin_child("page", 0, 0, False):
        imgui.pop_style_var()
        width, height = imgui.get_content_region_available()
        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (ROW_GAP_X, STATE["item_gap"]))
        imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (3, STATE["control_pad"]))
        # The body takes all the height the footer does not, so the footer sits on the bottom edge.
        with imgui.begin_child("body", 0, height - FOOTER_HEIGHT - STATE["item_gap"], False):
            source_section()
            imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (3, STATE["radio_pad"]))
            imgui.columns(2, "bottom", False)
            imgui.set_column_width(0, COLUMN_LEFT)
            arrival_column()
            imgui.next_column()
            limit_column()
            imgui.columns(1)
            imgui.pop_style_var()
        footer(width)
        imgui.pop_style_var(2)
