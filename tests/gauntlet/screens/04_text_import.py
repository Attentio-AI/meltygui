import meltygui_imgui as imgui

TITLE = "Text Import"
SIZE = (556, 559)

CHECKS = ["Tab", "Comma", "Semicolon", "Space", "Other", "Merge delimiters", "Trim spaces",
          "Format quoted field as text", "Detect special numbers", "Skip empty cells",
          "Evaluate formulas", "Detect scientific notation"]

STATE = {
    "separators_open": True,     # click the "Separator Options" header
    "options_open": True,        # click the "Other Options" header
    "separated": True,           # radio: True = Separated by, False = Fixed width
    "from_row": 1,               # the spin box's - and + buttons
    "checks": {name: False for name in CHECKS},
    "other": "",                 # text shown in the Other separator box
    "preview": [],               # rows of the Fields list; it grows past three rows
}

MARGIN = 10                      # content edge to window edge
CTRL_H = 34                      # a row of labelled controls
RADIO_H = 23                     # a radio row, and the rows of Other Options
LIST_MIN_H = 46                  # the Fields list, at least this tall
LIST_ROW_H = 17                  # one row of the Fields list
BUTTON_H = 34
FONT_SCALE = 0.88                # the default font is wider than the original's: 6 px per character

BG = (0.965, 0.961, 0.957, 1)
FIELD = (1, 1, 1, 1)
EDGE = (0.74, 0.74, 0.74, 1)
RULE = (0.84, 0.84, 0.84, 1)
TEXT = (0.13, 0.13, 0.13, 1)
ACCENT = (0.21, 0.52, 0.89, 1)
PRESSED = (0.93, 0.93, 0.93, 1)


class Sheet:
    """Paints in window coordinates. hit() reserves a box with an invisible button and reports its click."""

    def __init__(self):
        self.dl = imgui.get_window_draw_list()
        self.x, self.y = imgui.get_window_position()        # origin of the window, padding excluded
        self.pad = imgui.get_cursor_screen_pos().x - self.x

    def box(self, x0, y0, x1, y1, fill=FIELD, edge=EDGE):
        if fill:
            self.dl.add_rect_filled(self.x + x0, self.y + y0, self.x + x1, self.y + y1, fill)
        if edge:
            self.dl.add_rect(self.x + x0, self.y + y0, self.x + x1, self.y + y1, edge)

    def clipped_text(self, x0, y0, x1, y1, label):
        self.dl.push_clip_rect(self.x + x0, self.y + y0, self.x + x1, self.y + y1, True)
        self.text(x0 + 8, y0, y1, label)
        self.dl.pop_clip_rect()

    def line(self, x0, y0, x1, y1, col=RULE):
        self.dl.add_line(self.x + x0, self.y + y0, self.x + x1, self.y + y1, col)

    def text(self, x, y0, y1, label, col=TEXT):
        """Label at x, centred vertically between y0 and y1."""
        h = imgui.get_text_line_height()
        self.dl.add_text(self.x + x, self.y + (y0 + y1 - h) / 2, col, label)

    def width(self, label):
        return imgui.calc_text_size(label).x

    def hit(self, name, x0, y0, x1, y1):
        imgui.set_cursor_screen_pos((self.x + x0, self.y + y0))
        return imgui.invisible_button(name, x1 - x0, y1 - y0)

    def combo(self, x0, y0, x1, y1):
        self.box(x0, y0, x1, y1)
        cx, cy = x1 - 14, (y0 + y1) / 2
        self.dl.add_triangle_filled(self.x + cx - 4, self.y + cy - 2, self.x + cx + 4, self.y + cy - 2,
                                    self.x + cx, self.y + cy + 3, TEXT)

    def check(self, name, x, y0, y1):
        cy, on = (y0 + y1) / 2, STATE["checks"][name]
        self.box(x, cy - 7, x + 14, cy + 7)
        if on:
            self.box(x + 4, cy - 3, x + 10, cy + 3, ACCENT, None)
        self.text(x + 20, y0, y1, name)
        if self.hit(name, x, y0, x + 20 + self.width(name), y1):
            STATE["checks"][name] = not on

    def radio(self, label, x, y0, y1, value):
        cy = (y0 + y1) / 2
        self.dl.add_circle_filled(self.x + x + 7, self.y + cy, 7, FIELD)
        self.dl.add_circle(self.x + x + 7, self.y + cy, 7, EDGE)
        if STATE["separated"] == value:
            self.dl.add_circle_filled(self.x + x + 7, self.y + cy, 3.5, ACCENT)
        self.text(x + 22, y0, y1, label)
        if self.hit(label, x, y0, x + 22 + self.width(label), y1):
            STATE["separated"] = value

    def header(self, key, label, x, y0, y1):
        """Plain section title. A key names a STATE flag, which the header toggles."""
        self.text(x, y0, y1, label)
        if key and self.hit("header " + label, x, y0, x + self.width(label), y1):
            STATE[key] = not STATE[key]


def button(s, label, x0, y0, x1, y1):
    s.box(x0, y0, x1, y1, FIELD)
    s.text(x0 + (x1 - x0 - s.width(label)) / 2, y0, y1, label)
    return s.hit(label, x0, y0, x1, y1)


def draw():
    imgui.set_window_font_scale(FONT_SCALE)
    s = Sheet()
    width = imgui.get_content_region_available().x + 2 * s.pad     # the whole window, with its padding
    right = width - MARGIN
    s.box(0, 0, width, SIZE[1], BG, None)

    # Import: three label and control rows.
    s.header(None, "Import", MARGIN, 10, 29)
    s.text(22, 35, 69, "Character set:")
    s.combo(120, 35, 272, 69)
    s.text(22, 75, 109, "Locale:")
    s.combo(120, 75, 272, 109)
    s.text(22, 115, 149, "From row:")
    s.box(120, 115, 272, 149)
    s.text(130, 115, 149, str(STATE["from_row"]))
    if s.hit("from minus", 220, 115, 246, 149):
        STATE["from_row"] = max(0, STATE["from_row"] - 1)
    if s.hit("from plus", 246, 115, 272, 149):
        STATE["from_row"] += 1
    s.text(227, 115, 149, "-", (0.7, 0.7, 0.7, 1))
    s.text(252, 115, 149, "+")
    s.line(6, 157, width - 6, 157)

    # Separator Options: a radio pair, then two rows of checkboxes.
    open_sep = STATE["separators_open"]
    s.header("separators_open", "Separator Options", MARGIN, 161, 180)
    sep_end = 297 if open_sep else 188
    if open_sep:
        s.radio("Fixed width", 22, 186, 209, False)
        s.radio("Separated by", 284, 186, 209, True)
        s.box(18, 212, 366, 293, None, RULE)
        s.box(366, 212, right + 4, 293, None, RULE)
        s.line(366, 252, right + 4, 252, RULE)
        for name, x in (("Tab", 34), ("Comma", 98), ("Semicolon", 188), ("Space", 293), ("Other", 371)):
            s.check(name, x, 215, 249)
        s.box(483, 215, right, 249)
        s.clipped_text(483, 215, right, 249, STATE["other"])
        s.check("Merge delimiters", 34, 255, 289)
        s.check("Trim spaces", 188, 255, 289)
        s.text(371, 255, 289, "String delimiter:")
        s.combo(483, 255, right, 289)
    s.line(6, sep_end, width - 6, sep_end)

    # Other Options: two rows of three and two checkboxes.
    top = sep_end + 4
    open_opt = STATE["options_open"]
    s.header("options_open", "Other Options", MARGIN, top, top + 19)
    opt_end = top + 81 if open_opt else top + 27
    if open_opt:
        y = top + 25
        for name, x in (("Format quoted field as text", 22), ("Detect special numbers", 228), ("Skip empty cells", 412)):
            s.check(name, x, y, y + RADIO_H)
        y += 29
        s.check("Evaluate formulas", 22, y, y + RADIO_H)
        s.check("Detect scientific notation", 228, y, y + RADIO_H)
    s.line(6, opt_end, width - 6, opt_end)

    # Fields: a column type and a list of rows that grows with its content.
    top = opt_end + 8
    s.header(None, "Fields", MARGIN, top, top + 19)
    row = top + 25
    s.box(18, row - 4, 157, row + 38, None, RULE)
    s.text(22, row, row + CTRL_H, "Column type:")
    s.combo(116, row, 152, row + CTRL_H)
    list_top = row + CTRL_H + 7
    list_h = max(LIST_MIN_H, 8 + LIST_ROW_H * len(STATE["preview"]))
    s.box(23, list_top, width - 11, list_top + list_h)
    for i, item in enumerate(STATE["preview"]):
        s.text(29, list_top + 4 + i * LIST_ROW_H, list_top + 4 + (i + 1) * LIST_ROW_H, item)
    rule_y = list_top + list_h + 4
    s.line(6, rule_y, width - 6, rule_y)

    # Buttons sit below the list and move with it.
    b_top = rule_y + 9
    button(s, "Help", MARGIN, b_top, 95, b_top + BUTTON_H)
    button(s, "OK", width - 184, b_top, width - 99, b_top + BUTTON_H)
    button(s, "Cancel", width - 95, b_top, width - MARGIN, b_top + BUTTON_H)

    # The dialog's outer frame, then the window's own size, so nothing scrolls.
    s.box(6, 6, width - 6, b_top + BUTTON_H + 4, None, RULE)
    imgui.set_cursor_screen_pos((s.x, s.y + max(SIZE[1], b_top + BUTTON_H + 10)))
    imgui.dummy(1, 1)
    imgui.set_window_font_scale(1.0)
