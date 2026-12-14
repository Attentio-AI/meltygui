import meltygui_imgui as imgui

TITLE = "Test XML Filter: %s"
SIZE = (448, 430)
STATE = {
    "import_open": True,       # the Import section, toggled by its header
    "display_source": False,   # the checkbox on the Transform file row
    "export_path": "",         # shown in the export column, wraps when long
    "button_height": 34,       # every button in the dialog
}

MARGIN_X = 10        # window edge to the section headers
MARGIN_TOP = 10
INDENT = 12          # rows sit this far right of the headers
RIGHT_W = 150        # control column, right-aligned to the window
COLUMN_GAP = 12      # between a label and the control column
ROW_H = 19           # a text row
CHECK_ROW_H = 23     # the checkbox row
ROW_GAP = 6          # between rows in a section
SECTION_GAP = 37     # before a section header and before the bottom buttons
BUTTON_W = 85        # Help and Close
ROUNDING = 4

BG = (0.965, 0.961, 0.957, 1.0)
TEXT = (0.18, 0.18, 0.18, 1.0)
BUTTON = (0.93, 0.93, 0.92, 1.0)
BUTTON_HOVER = (0.89, 0.89, 0.88, 1.0)
EDGE = (0.72, 0.72, 0.71, 1.0)


def at(x, y):
    """Move the cursor to window (x, y); return that point on screen."""
    imgui.set_cursor_pos((x, y))
    p = imgui.get_cursor_screen_pos()
    return p.x, p.y


def text(x, y, width, s):
    """Wrapped text at window (x, y); returns its height, at least one row."""
    sx, sy = at(x, y)
    imgui.push_text_wrap_pos(sx + width)
    imgui.text_wrapped(s)
    imgui.pop_text_wrap_pos()
    return max(imgui.get_item_rect_max().y - sy, ROW_H)


def button(key, x, y, width, label):
    """A painted button; returns True on the frame it is clicked. Height is STATE["button_height"]."""
    height = STATE["button_height"]
    sx, sy = at(x, y)
    clicked = imgui.invisible_button(key, width, height)
    dl = imgui.get_window_draw_list()
    dl.add_rect_filled(sx, sy, sx + width, sy + height, BUTTON_HOVER if imgui.is_item_hovered() else BUTTON, ROUNDING)
    dl.add_rect(sx, sy, sx + width, sy + height, EDGE, ROUNDING)
    size = imgui.calc_text_size(label)
    dl.add_text(sx + (width - size.x) / 2, sy + (height - size.y) / 2, TEXT, label)
    return clicked


def import_header(x, y, right, label):
    """The Import header: click anywhere on it to open or close the section."""
    sx, sy = at(x, y)
    if imgui.invisible_button("import_header", right - x, ROW_H):
        STATE["import_open"] = not STATE["import_open"]
    text(x, y, right - x, label)
    dl = imgui.get_window_draw_list()
    ax, ay = sx + imgui.calc_text_size(label).x + 10, sy + 5
    if STATE["import_open"]:
        dl.add_triangle_filled(ax, ay, ax + 8, ay, ax + 4, ay + 6, TEXT)
    else:
        dl.add_triangle_filled(ax, ay, ax, ay + 8, ax + 6, ay + 4, TEXT)


def draw():
    right = imgui.get_cursor_pos().x + imgui.get_content_region_available().x - 2
    ox, oy = at(0, 0)
    imgui.get_window_draw_list().add_rect_filled(ox, oy, ox + SIZE[0], oy + SIZE[1], BG)
    imgui.push_style_color(imgui.COLOR_TEXT, *TEXT)
    imgui.push_style_color(imgui.COLOR_FRAME_BACKGROUND, 1.0, 1.0, 1.0, 1.0)
    imgui.push_style_color(imgui.COLOR_BORDER, *EDGE)
    imgui.push_style_color(imgui.COLOR_CHECK_MARK, *TEXT)

    left = MARGIN_X + INDENT
    column = right - RIGHT_W
    label_w = column - COLUMN_GAP - left
    bh = STATE["button_height"]
    line_h = imgui.get_text_line_height()

    # Export
    y = MARGIN_TOP
    text(MARGIN_X, y, right - MARGIN_X, "Export")
    y += ROW_H
    top = y + ROW_GAP
    h = max(text(left, top, label_w, "XSLT for export"), text(column, top, RIGHT_W, STATE["export_path"]))
    y = top + h
    top = y + ROW_GAP
    text(left, top + (bh - line_h) / 2, label_w, "Transform document")
    button("browse_export", column, top, RIGHT_W, "Browse...")
    y = top + bh
    top = y + ROW_GAP
    button("current_document", column, top, RIGHT_W, "Current Document")
    y = top + bh

    # Import
    top = y + SECTION_GAP
    import_header(MARGIN_X, top, right, "Import")
    y = top + ROW_H
    if STATE["import_open"]:
        top = y + ROW_GAP
        text(left, top, label_w, "XSLT for import")
        y = top + ROW_H
        top = y + ROW_GAP
        text(left, top, label_w, "Template for import")
        y = top + ROW_H
        top = y + ROW_GAP
        text(left, top + (CHECK_ROW_H - line_h) / 2, label_w, "Transform file")
        at(column, top + 2)
        _, STATE["display_source"] = imgui.checkbox("Display source", STATE["display_source"])
        y = top + CHECK_ROW_H
        top = y + ROW_GAP
        button("browse_import", column, top, RIGHT_W, "Browse...")
        y = top + bh
        top = y + ROW_GAP
        button("recent_file", column, top, RIGHT_W, "Recent File")
        y = top + bh

    # Bottom buttons
    top = y + SECTION_GAP
    button("help", MARGIN_X, top, BUTTON_W, "Help")
    button("close", right - BUTTON_W, top, BUTTON_W, "Close")

    imgui.pop_style_color(4)
