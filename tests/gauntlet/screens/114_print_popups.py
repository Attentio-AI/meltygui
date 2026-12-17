import meltygui_imgui as imgui

TITLE = "Print"            # what the screen is
SIZE = (764, 520)          # the window it is designed for
STATE = {
    "open": "quality",     # the drop down whose panel is open: None or a key used in draw()
    "tip": "file",         # the row whose tooltip shows beside it: None, "quality" or "file"
    "main_h": 466,         # height of the main region, a child window; the footer sits below it
    "preview_w": 320,      # width of the left column; the page buttons that do not fit are dropped
    "preview": True,       # the preview panel and its page buttons
    "pages_open": True,    # the "Pages to print" section
    "location": "LPT1:",   # printer location, wraps onto more lines when long
    "printer": 0,          # index into PRINTERS
    "page": "1",           # page shown in the preview
    "range": 0,            # index into RANGES
    "pages": "1-3, 5",     # page range text
    "reverse": False,      # the Reverse checkbox
    "per_sheet": 0,        # index into PER_SHEET
    "quality": 0,          # index into QUALITY
    "file": "print.pdf",   # output file
}
BREAKS = ("preview_w", "main_h")

PRINTERS = ["HP LaserJet Pro", "Brother HL-L2350DW", "Print to PDF"]
RANGES = ["All", "Odd", "Even"]
PER_SHEET = ["1", "2", "4", "6"]
QUALITY = ["Normal", "Draft", "High"]
DROPDOWNS = {"printer": PRINTERS, "range": RANGES, "per_sheet": PER_SHEET, "quality": QUALITY}
TIPS = {
    "quality": "Draft is faster, High uses more ink.",
    "file": "The print is saved to this file.",
}
LAST_PAGE = 12

# Sizes in window pixels, measured from the original layout.
LEFT = 10                  # left column
COLUMN_MAX = 328           # the left column stops here, short of the right column's headings
RIGHT_INSET = 10           # the right column ends this far inside the window's right edge
COL = 360                  # right column controls and labels
LABEL = 348                # right column headings
INDENT = 376               # lines indented under a heading
SPLIT = 480                # the second control in a row
FIELD = 441                # the wide field under a label
ROW = 34                   # a framed control, or two lines of text
HEAD = 19                  # one line of heading text
GAP = 6                    # space below a heading or a row
RULE_GAP = 4               # space between a row and the rule under it
SECTION_GAP = 8            # space between a rule and the next heading
CENTRE = (ROW - 19) / 2    # top offset that centres a checkbox or radio in a row
PREVIEW_H = 41
NAV_TOP = 63               # nav row, under the preview panel
NAV_ALONE = 10             # nav row when the preview is hidden
PANEL_W = 36               # width of the nav buttons
BUTTON_W = 85
FOOTER_GAP = 10            # space between the main region and the footer buttons
POPUP_ROW = 22             # one row of a drop down panel
POPUP_PAD = 4              # padding of a drop down panel
POPUP_GAP = 2              # space between a control and its panel
TIP_GAP = 8

PAPER = (0.98, 0.98, 0.985, 1)
INK = (0.12, 0.12, 0.12, 1)
PANEL = (0.91, 0.91, 0.92, 1)
BUTTON = (0.9, 0.9, 0.91, 1)
BUTTON_HOVER = (0.85, 0.85, 0.86, 1)
BUTTON_PRESS = (0.8, 0.8, 0.81, 1)
WHITE = (1, 1, 1, 1)
WHITE_HOVER = (0.96, 0.96, 0.97, 1)
WHITE_PRESS = (0.9, 0.9, 0.91, 1)
PRIMARY = (0.2, 0.5, 0.95, 1)
PRIMARY_HOVER = (0.25, 0.55, 1.0, 1)
RULE = (0.6, 0.6, 0.62, 0.2)   # faint: a rule, not a box

# Screen boxes (x0, y0, x1, y1) of this frame's anchored controls; "window" is the whole screen.
ANCHORS = {}


def at(x, y):
    imgui.set_cursor_pos((x, y))


def paint(x0, y0, x1, y1, col, rounding=0):
    wx, wy = imgui.get_window_position()
    imgui.get_window_draw_list().add_rect_filled(wx + x0, wy + y0, wx + x1, wy + y1, col, rounding)


def tall(height):
    # Frame padding that makes a framed control this many pixels tall. Pop with pop_style_var().
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (6, (height - imgui.get_text_line_height()) / 2))


def anchor(key):
    lo, hi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
    ANCHORS[key] = (lo.x, lo.y, hi.x, hi.y)


def page_number():
    return int(STATE["page"]) if STATE["page"].isdigit() else 1


def preview_nav(nav):
    right = LEFT + min(STATE["preview_w"], COLUMN_MAX)   # buttons that end past this edge are dropped
    if 85 + PANEL_W <= right:
        at(85, nav)
        if imgui.button("|<##first", PANEL_W, ROW):
            STATE["page"] = "1"
    if 127 + PANEL_W <= right:
        at(127, nav)
        if imgui.button("<##prev", PANEL_W, ROW):
            STATE["page"] = str(max(1, page_number() - 1))
    if 169 + 42 <= right:
        at(169, nav)
        tall(ROW)
        imgui.set_next_item_width(42)
        _, STATE["page"] = imgui.input_text("##page", STATE["page"], 4)
        imgui.pop_style_var()
    if 217 + 28 <= right:
        at(217, nav + CENTRE)
        imgui.text(f"/ {LAST_PAGE}")
    if 250 + PANEL_W <= right:
        at(250, nav)
        if imgui.button(">##next", PANEL_W, ROW):
            STATE["page"] = str(min(LAST_PAGE, page_number() + 1))
    if 292 + PANEL_W <= right:
        at(292, nav)
        if imgui.button(">|##last", PANEL_W, ROW):
            STATE["page"] = str(LAST_PAGE)


def dropdown(key, x, y, w, h):
    # A field that shows its item. Its panel of rows is drawn by panel(), on top of the whole screen.
    at(x, y)
    imgui.push_style_var(imgui.STYLE_BUTTON_TEXT_ALIGN, (0.0, 0.5))
    imgui.push_style_color(imgui.COLOR_BUTTON, *WHITE)
    imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, *WHITE_HOVER)
    imgui.push_style_color(imgui.COLOR_BUTTON_ACTIVE, *WHITE_PRESS)
    if imgui.button(f"{DROPDOWNS[key][STATE[key]]}##{key}", w, h):
        STATE["open"] = None if STATE["open"] == key else key
    imgui.pop_style_color(3)
    imgui.pop_style_var()
    anchor(key)
    x0, y0, x1, y1 = ANCHORS[key]
    mid = (y0 + y1) / 2
    imgui.get_window_draw_list().add_triangle_filled(x1 - 16, mid - 2, x1 - 8, mid - 2, x1 - 12, mid + 3, INK)


def panel(key):
    # The open drop down's rows: under its field, or above it when there is no room below.
    x0, y0, x1, y1 = ANCHORS[key]
    items = DROPDOWNS[key]
    panel_h = len(items) * POPUP_ROW + 2 * POPUP_PAD
    _, screen_top, _, screen_bottom = ANCHORS["window"]
    below = y1 + POPUP_GAP
    above = y0 - POPUP_GAP - panel_h
    panel_y = above if below + panel_h > screen_bottom and above >= screen_top else below
    imgui.set_next_window_position(x0, panel_y)
    imgui.set_next_window_size(x1 - x0, panel_h)
    name = f"{key}_rows"
    if not imgui.is_popup_open(name):
        imgui.open_popup(name)
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (POPUP_PAD, POPUP_PAD))
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, 0))
    imgui.push_style_var(imgui.STYLE_SELECTABLE_TEXT_ALIGN, (0.0, 0.5))
    imgui.push_style_color(imgui.COLOR_POPUP_BACKGROUND, *WHITE)
    if imgui.begin_popup(name):
        for i, label in enumerate(items):
            clicked, _ = imgui.selectable(label, i == STATE[key], 0, 0, POPUP_ROW)
            if clicked:
                STATE[key] = i
                STATE["open"] = None
                imgui.close_current_popup()
        imgui.end_popup()
    else:
        STATE["open"] = None   # closed by a click outside
    imgui.pop_style_color()
    imgui.pop_style_var(3)


def tooltip(key):
    # Beside its row: to the right of the row if it fits, else to the left.
    x0, y0, x1, y1 = ANCHORS[key]
    right = ANCHORS["window"][2]
    tip_w = imgui.calc_text_size(TIPS[key]).x + 16
    x = x1 + TIP_GAP
    if x + tip_w > right:
        x = x0 - TIP_GAP - tip_w
    imgui.set_next_window_position(x, y0)
    imgui.push_style_color(imgui.COLOR_POPUP_BACKGROUND, *WHITE)
    imgui.begin_tooltip()
    imgui.text(TIPS[key])
    imgui.end_tooltip()
    imgui.pop_style_color()


def printer_row(y, right):
    at(COL, y)
    imgui.text("Status\nIdle")
    at(408, y)
    imgui.push_text_wrap_pos(408 + 93)
    imgui.text(f"Location: {STATE['location']}")
    imgui.pop_text_wrap_pos()
    text_h = max(ROW, imgui.get_item_rect_size().y)
    at(right - 111, y)
    imgui.button("Properties...", 111, ROW)
    return text_h


def pages_section(y, right):
    """Heading (click to fold), then its rows. Returns the y of the rule under it."""
    at(LABEL, y)
    if imgui.invisible_button("##pages_head", right - LABEL, HEAD):
        STATE["pages_open"] = not STATE["pages_open"]
    at(LABEL, y)
    imgui.text("Pages to print")
    y += HEAD + GAP
    if not STATE["pages_open"]:
        return y
    dropdown("range", COL, y, 83, 23)
    row = y + 28
    at(COL, row + CENTRE)
    _, STATE["reverse"] = imgui.checkbox("Reverse##reverse", STATE["reverse"])
    at(SPLIT, row)
    tall(ROW)
    imgui.set_next_item_width(right - SPLIT)
    _, STATE["pages"] = imgui.input_text("##pages", STATE["pages"], 64)
    imgui.pop_style_var()
    row += ROW + 3
    at(COL, row)
    imgui.text("Pages per\nsheet:")
    dropdown("per_sheet", SPLIT, row, 128, ROW)
    at(INDENT, row + ROW + 6)
    imgui.text("Print selection only")
    return row + ROW + 6 + HEAD + RULE_GAP


def main_region():
    right = imgui.get_content_region_available().x - RIGHT_INSET
    nav = NAV_TOP if STATE["preview"] else NAV_ALONE
    if STATE["preview"]:
        paint(LEFT, LEFT, LEFT + min(STATE["preview_w"], COLUMN_MAX), LEFT + PREVIEW_H, PANEL, 2)
    at(LEFT, nav + CENTRE)
    _, STATE["preview"] = imgui.checkbox("Preview##preview", STATE["preview"])
    if STATE["preview"]:
        preview_nav(nav)

    # Right column: printer, pages, print mode.
    y = 55
    at(LABEL, y)
    imgui.text("Printer")
    y += HEAD + GAP
    dropdown("printer", COL, y, right - COL, ROW)
    y += ROW + GAP
    rule = y + printer_row(y, right) + RULE_GAP
    paint(344, rule, right + 4, rule + 1, RULE)

    y = rule + SECTION_GAP
    rule = pages_section(y, right)
    paint(344, rule, right + 4, rule + 1, RULE)

    y = rule + SECTION_GAP
    at(LABEL, y)
    imgui.text("Print mode")
    y += HEAD + GAP
    at(COL, y)
    imgui.text("Image\nquality")
    dropdown("quality", FIELD, y, right - FIELD, ROW)
    y += ROW + GAP
    at(COL, y)
    imgui.text("Output\nfile:")
    at(FIELD, y)
    tall(ROW)
    imgui.set_next_item_width(right - FIELD)
    _, STATE["file"] = imgui.input_text("##file", STATE["file"], 64)
    imgui.pop_style_var()
    anchor("file")
    y += ROW + GAP
    at(INDENT, y)
    imgui.text("Collate copies")
    paint(344, 51, 345, y + HEAD + RULE_GAP, RULE)


def footer(y):
    at(LEFT, y)
    imgui.button("Help", BUTTON_W, ROW)
    cancel_x = imgui.get_window_width() - RIGHT_INSET - BUTTON_W
    at(cancel_x - 4 - BUTTON_W, y)
    imgui.push_style_color(imgui.COLOR_BUTTON, *PRIMARY)
    imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, *PRIMARY_HOVER)
    imgui.push_style_color(imgui.COLOR_BUTTON_ACTIVE, *PRIMARY)
    imgui.push_style_color(imgui.COLOR_TEXT, 1, 1, 1, 1)
    imgui.button("Print", BUTTON_W, ROW)
    imgui.pop_style_color(4)
    at(cancel_x, y)
    imgui.button("Cancel", BUTTON_W, ROW)


def draw():
    ANCHORS.clear()
    wx, wy = imgui.get_window_position()
    ANCHORS["window"] = (wx, wy, wx + SIZE[0], wy + SIZE[1])
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    paint(0, 0, SIZE[0], SIZE[1], PAPER)
    imgui.push_style_color(imgui.COLOR_TEXT, *INK)
    imgui.push_style_color(imgui.COLOR_FRAME_BACKGROUND, *WHITE)
    imgui.push_style_color(imgui.COLOR_BUTTON, *BUTTON)
    imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, *BUTTON_HOVER)
    imgui.push_style_color(imgui.COLOR_BUTTON_ACTIVE, *BUTTON_PRESS)

    at(0, 0)
    with imgui.begin_child("main", SIZE[0], STATE["main_h"]):
        main_region()
    footer(STATE["main_h"] + FOOTER_GAP)
    key = STATE["open"]
    if key in DROPDOWNS and key in ANCHORS:
        panel(key)
    if STATE["tip"] in TIPS and STATE["tip"] in ANCHORS:
        tooltip(STATE["tip"])

    imgui.pop_style_color(5)
    imgui.pop_style_var()
