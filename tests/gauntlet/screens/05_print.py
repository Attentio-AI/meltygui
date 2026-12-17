import meltygui_imgui as imgui

TITLE = "Print"            # what the screen is
SIZE = (764, 461)          # the window it is designed for
STATE = {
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

PRINTERS = ["HP LaserJet Pro", "Brother HL-L2350DW", "Print to PDF"]
RANGES = ["All", "Odd", "Even"]
PER_SHEET = ["1", "2", "4", "6"]
QUALITY = ["Normal", "Draft", "High"]
LAST_PAGE = 12

# Sizes in window pixels, measured from the original layout.
LEFT = 10                  # left column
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
PREVIEW_W, PREVIEW_H = 312, 41
NAV_TOP = 63               # nav row, under the preview panel
NAV_ALONE = 10             # nav row when the preview is hidden
BUTTON_W = 85
FOOTER_Y = 109
FOOTER_RIGHT = 754
PANEL_W = 36               # width of the nav buttons

PAPER = (0.98, 0.98, 0.985, 1)
INK = (0.12, 0.12, 0.12, 1)
PANEL = (0.91, 0.91, 0.92, 1)
BUTTON = (0.9, 0.9, 0.91, 1)
BUTTON_HOVER = (0.85, 0.85, 0.86, 1)
BUTTON_PRESS = (0.8, 0.8, 0.81, 1)
PRIMARY = (0.2, 0.5, 0.95, 1)
PRIMARY_HOVER = (0.25, 0.55, 1.0, 1)
RULE = (0.6, 0.6, 0.62, 0.2)   # faint: a rule, not a box


def at(x, y):
    imgui.set_cursor_pos((x, y))


def paint(x0, y0, x1, y1, col, rounding=0):
    wx, wy = imgui.get_window_position()
    imgui.get_window_draw_list().add_rect_filled(wx + x0, wy + y0, wx + x1, wy + y1, col, rounding)


def tall(height):
    # Frame padding that makes a framed control this many pixels tall. Pop with pop_style_var().
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (6, (height - imgui.get_text_line_height()) / 2))


def page_number():
    return int(STATE["page"]) if STATE["page"].isdigit() else 1


def preview_nav(nav):
    at(85, nav)
    if imgui.button("|<##first", PANEL_W, ROW):
        STATE["page"] = "1"
    at(127, nav)
    if imgui.button("<##prev", PANEL_W, ROW):
        STATE["page"] = str(max(1, page_number() - 1))
    at(169, nav)
    tall(ROW)
    imgui.set_next_item_width(42)
    _, STATE["page"] = imgui.input_text("##page", STATE["page"], 4)
    imgui.pop_style_var()
    at(217, nav + CENTRE)
    imgui.text(f"/ {LAST_PAGE}")
    at(250, nav)
    if imgui.button(">##next", PANEL_W, ROW):
        STATE["page"] = str(min(LAST_PAGE, page_number() + 1))
    at(292, nav)
    if imgui.button(">|##last", PANEL_W, ROW):
        STATE["page"] = str(LAST_PAGE)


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
    at(COL, y)
    tall(23)
    imgui.set_next_item_width(83)
    _, STATE["range"] = imgui.combo("##range", STATE["range"], RANGES)
    imgui.pop_style_var()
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
    at(SPLIT, row)
    tall(ROW)
    imgui.set_next_item_width(128)
    _, STATE["per_sheet"] = imgui.combo("##sheet", STATE["per_sheet"], PER_SHEET)
    imgui.pop_style_var()
    at(INDENT, row + ROW + 6)
    imgui.text("Print selection only")
    return row + ROW + 6 + HEAD + RULE_GAP


def draw():
    right = imgui.get_cursor_pos_x() + imgui.get_content_region_available().x - RIGHT_INSET
    paint(0, 0, SIZE[0], SIZE[1], PAPER)
    imgui.push_style_color(imgui.COLOR_TEXT, *INK)
    imgui.push_style_color(imgui.COLOR_FRAME_BACKGROUND, 1, 1, 1, 1)
    imgui.push_style_color(imgui.COLOR_BUTTON, *BUTTON)
    imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, *BUTTON_HOVER)
    imgui.push_style_color(imgui.COLOR_BUTTON_ACTIVE, *BUTTON_PRESS)

    # Left column: preview panel, nav row.
    nav = NAV_TOP if STATE["preview"] else NAV_ALONE
    if STATE["preview"]:
        paint(LEFT, LEFT, LEFT + PREVIEW_W, LEFT + PREVIEW_H, PANEL, 2)
    at(LEFT, nav + CENTRE)
    _, STATE["preview"] = imgui.checkbox("Preview##preview", STATE["preview"])
    if STATE["preview"]:
        preview_nav(nav)

    # Right column: printer, pages, print mode.
    y = 55
    at(LABEL, y)
    imgui.text("Printer")
    y += HEAD + GAP
    at(COL, y)
    tall(ROW)
    imgui.set_next_item_width(right - COL)
    _, STATE["printer"] = imgui.combo("##printer", STATE["printer"], PRINTERS)
    imgui.pop_style_var()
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
    at(FIELD, y)
    tall(ROW)
    imgui.set_next_item_width(right - FIELD)
    _, STATE["quality"] = imgui.combo("##quality", STATE["quality"], QUALITY)
    imgui.pop_style_var()
    y += ROW + GAP
    at(COL, y)
    imgui.text("Output\nfile:")
    at(FIELD, y)
    tall(ROW)
    imgui.set_next_item_width(right - FIELD)
    _, STATE["file"] = imgui.input_text("##file", STATE["file"], 64)
    imgui.pop_style_var()
    y += ROW + GAP
    at(INDENT, y)
    imgui.text("Collate copies")
    paint(344, 51, 345, y + HEAD + RULE_GAP, RULE)

    # Footer buttons, fixed in place.
    at(LEFT, FOOTER_Y)
    imgui.button("Help", BUTTON_W, ROW)
    cancel_x = FOOTER_RIGHT - BUTTON_W
    at(cancel_x - 4 - BUTTON_W, FOOTER_Y)
    imgui.push_style_color(imgui.COLOR_BUTTON, *PRIMARY)
    imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, *PRIMARY_HOVER)
    imgui.push_style_color(imgui.COLOR_BUTTON_ACTIVE, *PRIMARY)
    imgui.push_style_color(imgui.COLOR_TEXT, 1, 1, 1, 1)
    imgui.button("Print", BUTTON_W, ROW)
    imgui.pop_style_color(4)
    at(cancel_x, FOOTER_Y)
    imgui.button("Cancel", BUTTON_W, ROW)

    imgui.pop_style_color(5)
