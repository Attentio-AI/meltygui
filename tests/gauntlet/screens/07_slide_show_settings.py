import meltygui_imgui as imgui

TITLE = "Slide Show Settings"
SIZE = (515, 673)

# Sizes and spacings in window coordinates. Sections stack from MARGIN down; a section returns its bottom.
MARGIN = 10           # content edge: left, top and right
INDENT = 12           # a control under its section heading
HEAD_H = 19           # a section heading line
ROW_H = 23            # a radio or checkbox row
FIELD_H = 34          # a combo or label field, the spin box, a button
ROW_GAP = 6           # between two rows
SECTION_GAP = 12      # from the bottom of one section to the next heading
COLUMN_X = 221        # Presentation Options column; Presentation Mode sits at MARGIN
COLUMN_W = 187        # Presentation Mode rows
LABEL_W = 145         # Display label fields
FIELD_X = 179         # Display combo fields, from here to the right edge
REMOTE_W = 229        # Remote control checkboxes
LINK_X = 366          # Download App link, on the first remote row
LINK_W = 139
BUTTON_W = 85         # Help, OK and Cancel
SPIN_W = 175          # the loop seconds spin box
SPIN_BUTTON_W = 35    # each of its - and + halves
SPIN_MAX = 999

# Colours as (r, g, b, a).
BG = (0.97, 0.97, 0.97, 1)
FIELD = (0.99, 0.99, 0.99, 1)
BUTTON = (0.95, 0.95, 0.95, 1)
EDGE = (0.72, 0.72, 0.72, 1)
TEXT = (0.1, 0.1, 0.1, 1)
DIM = (0.6, 0.6, 0.6, 1)
ACCENT = (0.2, 0.5, 0.9, 1)
LINK = (0.2, 0.4, 0.8, 1)

RANGE = ["All slides", "From:", "Custom slide show:"]
MODES = ["Full screen", "In a window", "Loop and repeat after:"]
OPTIONS = ["Disable automatic change of slides", "Change slides by clicking on background",
           "Mouse pointer visible", "Mouse pointer as pen", "Enable animated images",
           "Keep Presentation always on top"]
REMOTE = ["Enable remote control", "Enable insecure WiFi connections"]

# Everything that changes at run time. Layout follows: options and remote change row counts, display_open collapses a section.
STATE = {
    "range": 0,                  # radio: All slides, From, Custom slide show
    "mode": 0,                   # radio: Full screen, In a window, Loop (2 enables the spin)
    "loop_after": 0,             # seconds, changed with the spin's - and +
    "show_logo": False,
    "options": [False] * 6,      # Presentation Options, one row per entry
    "display_open": True,        # click the Display heading to collapse it
    "navigation_bar": False,
    "remote": [False, False],    # one row per entry; an empty list hides the whole section
}


def reserve(key, x, y, w, h):
    """Take a w x h box at window (x, y). Returns its screen rectangle and whether it was clicked."""
    imgui.set_cursor_pos((x, y))
    clicked = imgui.invisible_button(key, w, h)
    lo, hi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
    return (lo.x, lo.y, hi.x, hi.y), clicked


def paint_text(dl, box, text, col=TEXT, dx=0.0):
    """Text dx right of the box's left edge, centred on its height."""
    x0, y0, _, y1 = box
    dl.add_text(x0 + dx, (y0 + y1 - imgui.calc_text_size(text).y) / 2, col, text)


def paint_field(dl, box, text=""):
    x0, y0, x1, y1 = box
    dl.add_rect_filled(x0, y0, x1, y1, FIELD)
    dl.add_rect(x0, y0, x1, y1, EDGE)
    paint_text(dl, box, text, dx=8)
    cy = (y0 + y1) / 2
    dl.add_triangle_filled(x1 - 16, cy - 2, x1 - 8, cy - 2, x1 - 12, cy + 3, TEXT)


def paint_button(dl, box, text):
    x0, y0, x1, y1 = box
    dl.add_rect_filled(x0, y0, x1, y1, BUTTON)
    dl.add_rect(x0, y0, x1, y1, EDGE)
    paint_text(dl, box, text, dx=(x1 - x0 - imgui.calc_text_size(text).x) / 2)


def paint_radio(dl, box, on):
    x0, y0, _, y1 = box
    cx, cy = x0 + 11, (y0 + y1) / 2
    dl.add_circle_filled(cx, cy, 7, FIELD)
    dl.add_circle(cx, cy, 7, EDGE)
    if on:
        dl.add_circle_filled(cx, cy, 3.5, ACCENT)


def paint_check(dl, box, on):
    x0, y0, _, y1 = box
    cy = (y0 + y1) / 2
    dl.add_rect_filled(x0 + 4, cy - 7, x0 + 18, cy + 7, FIELD)
    dl.add_rect(x0 + 4, cy - 7, x0 + 18, cy + 7, EDGE)
    if on:
        dl.add_line(x0 + 7, cy, x0 + 10, cy + 3, TEXT, 1.5)
        dl.add_line(x0 + 10, cy + 3, x0 + 15, cy - 4, TEXT, 1.5)


def heading(dl, key, x, y, text):
    box, clicked = reserve(key, x, y, imgui.calc_text_size(text).x, HEAD_H)
    paint_text(dl, box, text)
    return clicked


def radio_row(dl, key, x, y, w, h, text, on):
    box, clicked = reserve(key, x, y, w, h)
    paint_radio(dl, box, on)
    paint_text(dl, box, text, dx=24)
    return clicked


def check_row(dl, key, x, y, w, h, text, on):
    box, clicked = reserve(key, x, y, w, h)
    paint_check(dl, box, on)
    paint_text(dl, box, text, dx=24)
    return clicked


def label_and_field(dl, key, x, y, text, value, right):
    """A label field, then a combo field to the right edge."""
    box, _ = reserve(key + ".label", x, y, LABEL_W, FIELD_H)
    paint_text(dl, box, text)
    field, _ = reserve(key + ".field", FIELD_X, y, right - FIELD_X, FIELD_H)
    paint_field(dl, field, value)


def range_section(dl, y, right):
    heading(dl, "range", MARGIN, y, "Range")
    y += HEAD_H + ROW_GAP
    x = MARGIN + INDENT
    for i, text in enumerate(RANGE):
        if i == 0:
            h = ROW_H
            clicked = radio_row(dl, f"range{i}", x, y, right - x, h, text, STATE["range"] == i)
        else:
            h = FIELD_H
            box, clicked = reserve(f"range{i}", x, y, LABEL_W, h)
            paint_radio(dl, box, STATE["range"] == i)
            paint_text(dl, box, text, dx=24)
            field, _ = reserve(f"range{i}.field", FIELD_X, y, right - FIELD_X, h)
            paint_field(dl, field)
        if clicked:
            STATE["range"] = i
        y += h + ROW_GAP
    return y - ROW_GAP


def spin(dl, key, x, y, w, enabled):
    split = x + w - 2 * SPIN_BUTTON_W
    field, _ = reserve(key + ".value", x, y, split - x, FIELD_H)
    minus, minus_hit = reserve(key + ".minus", split, y, SPIN_BUTTON_W, FIELD_H)
    plus, plus_hit = reserve(key + ".plus", split + SPIN_BUTTON_W, y, SPIN_BUTTON_W, FIELD_H)
    if enabled:
        if minus_hit:
            STATE["loop_after"] = max(0, STATE["loop_after"] - 1)
        if plus_hit:
            STATE["loop_after"] = min(SPIN_MAX, STATE["loop_after"] + 1)
    dl.add_rect_filled(field[0], field[1], plus[2], plus[3], FIELD)
    dl.add_rect(field[0], field[1], plus[2], plus[3], EDGE)
    dl.add_line(split, field[1], split, field[3], EDGE)
    dl.add_line(split + SPIN_BUTTON_W, field[1], split + SPIN_BUTTON_W, field[3], EDGE)
    ink = TEXT if enabled else DIM
    paint_text(dl, field, str(STATE["loop_after"]), ink, dx=8)
    paint_text(dl, minus, "-", ink, dx=(SPIN_BUTTON_W - imgui.calc_text_size("-").x) / 2)
    paint_text(dl, plus, "+", ink, dx=(SPIN_BUTTON_W - imgui.calc_text_size("+").x) / 2)


def presentation_section(dl, y, right):
    """Presentation Mode on the left, Presentation Options on the right; both start on one line."""
    left_y = y
    heading(dl, "mode", MARGIN, left_y, "Presentation Mode")
    left_y += HEAD_H + ROW_GAP
    mode = min(STATE["mode"], len(MODES) - 1)
    x = MARGIN + INDENT
    for i, text in enumerate(MODES):
        if radio_row(dl, f"mode{i}", x, left_y, COLUMN_W, ROW_H, text, mode == i):
            STATE["mode"] = i
        left_y += ROW_H + ROW_GAP
    spin(dl, "loop", x + INDENT, left_y, SPIN_W, mode == 2)
    left_y += FIELD_H + ROW_GAP
    if check_row(dl, "logo", x + INDENT, left_y, SPIN_W, ROW_H, "Show logo during pause", STATE["show_logo"]):
        STATE["show_logo"] = not STATE["show_logo"]
    left_y += ROW_H + ROW_GAP

    right_y = y
    heading(dl, "options", COLUMN_X, right_y, "Presentation Options")
    right_y += HEAD_H + ROW_GAP
    x = COLUMN_X + INDENT
    for i, on in enumerate(STATE["options"]):
        if check_row(dl, f"option{i}", x, right_y, right - x, ROW_H, OPTIONS[i], on):
            STATE["options"][i] = not on
        right_y += ROW_H + ROW_GAP
    return max(left_y, right_y) - ROW_GAP


def display_section(dl, y, right):
    if heading(dl, "display", MARGIN, y, "Display"):
        STATE["display_open"] = not STATE["display_open"]
    y += HEAD_H + ROW_GAP
    if not STATE["display_open"]:
        return y - ROW_GAP
    x = MARGIN + INDENT
    label_and_field(dl, "presentation", x, y, "Presentation display", "", right)
    y += FIELD_H + ROW_GAP
    label_and_field(dl, "console", x, y, "Presenter console", "Full screen", right)
    y += FIELD_H + ROW_GAP
    if check_row(dl, "navigation", x, y, right - x, ROW_H, "Show navigation bar", STATE["navigation_bar"]):
        STATE["navigation_bar"] = not STATE["navigation_bar"]
    y += ROW_H + ROW_GAP
    box, _ = reserve("buttons.label", x + 2 * INDENT, y, LABEL_W - 2 * INDENT, FIELD_H)
    paint_text(dl, box, "Buttons size")
    field, _ = reserve("buttons.field", FIELD_X, y, right - FIELD_X, FIELD_H)
    paint_field(dl, field)
    return y + FIELD_H


def remote_section(dl, y, right):
    if not STATE["remote"]:
        return y - SECTION_GAP
    heading(dl, "remote", MARGIN, y, "Remote control")
    y += HEAD_H + ROW_GAP
    x = MARGIN + INDENT
    for i, on in enumerate(STATE["remote"]):
        h = FIELD_H if i == 0 else ROW_H
        if check_row(dl, f"remote{i}", x, y, REMOTE_W, h, REMOTE[i], on):
            STATE["remote"][i] = not on
        if i == 0:
            link, _ = reserve("remote.link", LINK_X, y, LINK_W, h)
            label = "Download App ..."
            paint_text(dl, link, label, LINK, dx=17)
            tw, th = imgui.calc_text_size(label).x, imgui.calc_text_size(label).y
            line_y = (link[1] + link[3] + th) / 2 + 1
            dl.add_line(link[0] + 17, line_y, link[0] + 17 + tw, line_y, LINK)
        y += h
    return y


def button_row(dl, y):
    for key, x, text in (("help", MARGIN, "Help"), ("ok", 331, "OK"), ("cancel", 420, "Cancel")):
        box, _ = reserve(key, x, y, BUTTON_W, FIELD_H)
        paint_button(dl, box, text)


def draw():
    dl = imgui.get_window_draw_list()
    p, c = imgui.get_cursor_screen_pos(), imgui.get_cursor_pos()
    ox, oy = p.x - c.x, p.y - c.y
    dl.add_rect_filled(ox, oy, ox + SIZE[0], oy + SIZE[1], BG)
    right = imgui.get_window_width() - MARGIN

    y = range_section(dl, MARGIN, right) + SECTION_GAP
    y = presentation_section(dl, y, right) + SECTION_GAP
    y = display_section(dl, y, right) + SECTION_GAP
    y = remote_section(dl, y, right) + SECTION_GAP
    button_row(dl, y)
