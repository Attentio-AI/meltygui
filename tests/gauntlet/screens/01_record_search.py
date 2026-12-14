"""Record Search dialog: search text, where to search, settings, state and buttons."""
import meltygui_imgui as imgui

TITLE = "Record Search"
SIZE = (760, 571)

STATE = {
    "row_h": 34,              # height of the radio, dropdown and button rows
    "mode": 0,                # Search for: 0 Text, 1 field is NULL, 2 field is not NULL
    "search": "",
    "single_field": True,     # All fields or Single field (its dropdown shows)
    "settings_open": True,    # the Settings section; its heading toggles it
    "apply_format": False, "backwards": False, "wildcard": False,
    "match_case": False, "from_top": False, "regex": False,
    "match_width": False, "japanese": False, "similarity": False,
    "record": "record count",
}

# Layout in window pixels; the window is designed at SIZE.
HEAD_X = 10               # section headings
LEFT = 22                 # left edge of the radio and checkbox rows
LABEL_RIGHT = 121         # right edge of a row label
FIELD_X = 133             # left edge of the search input and the dropdowns
DROP_RIGHT = 169          # right edge of a dropdown
RIGHT = 750               # right edge of full width rows: a 10 px margin
HEAD_H = 19               # heading or single line text row
GAP = 6                   # gap between rows
CHECK_H = 23              # radio and checkbox rows of the short kind
LINE = 17                 # pitch of wrapped text lines
RECORD_X = 81             # the State text starts here
COLUMNS = ((22, 186), (198, 487), (499, 750))   # the three checkbox columns
BUTTONS = ((10, 95, "Help"), (576, 661, "Search"), (665, 750, "Close"))

# Colours: change them here.
BG = (0.965, 0.961, 0.957, 1)
FIELD_BG = (1, 1, 1, 1)
EDGE = (0.74, 0.73, 0.72, 1)
TEXT = (0.14, 0.14, 0.14, 1)
ACCENT = (0.21, 0.52, 0.89, 1)
BUTTON_BG = (0.98, 0.977, 0.973, 1)


class Page:
    """Paints in window pixels, from the window's top left."""

    def __init__(self):
        self.draw = imgui.get_window_draw_list()
        self.x, self.y = imgui.get_window_position()
        self.line = imgui.get_text_line_height()

    def hit(self, x0, top, x1, h):
        """Reserve a clickable box in window pixels; True when it was clicked this frame."""
        imgui.set_cursor_screen_pos((self.x + x0, self.y + top))
        imgui.invisible_button(f"{x0}/{top}", x1 - x0, h)
        return imgui.is_item_clicked()

    def rect(self, x0, y0, x1, y1, col, edge=None, rounding=0):
        self.draw.add_rect_filled(self.x + x0, self.y + y0, self.x + x1, self.y + y1, col, rounding)
        if edge:
            self.draw.add_rect(self.x + x0, self.y + y0, self.x + x1, self.y + y1, edge, rounding)

    def disc(self, cx, cy, r, col, edge=None):
        self.draw.add_circle_filled(self.x + cx, self.y + cy, r, col, 16)
        if edge:
            self.draw.add_circle(self.x + cx, self.y + cy, r, edge, 16)

    def tri(self, a, b, c, col):
        self.draw.add_triangle_filled(self.x + a[0], self.y + a[1], self.x + b[0], self.y + b[1],
                                      self.x + c[0], self.y + c[1], col)

    def text(self, x, y, s, col=TEXT):
        self.draw.add_text(self.x + x, self.y + y, col, s)

    def label(self, x, top, h, s):
        """Text vertically centred in a row of height h."""
        self.text(x, top + (h - self.line) / 2, s)


def wrap(text, width):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}" if line else word
        if line and imgui.calc_text_size(trial).x > width:
            lines.append(line)
            line = word
        else:
            line = trial
    lines.append(line)
    return lines


def heading(p, top, title):
    p.label(HEAD_X, top, HEAD_H, title)
    return top + HEAD_H


def radio(p, x0, x1, top, h, text, on):
    cx, cy = x0 + 12, top + h / 2
    if on:
        p.disc(cx, cy, 7, ACCENT)
        p.disc(cx, cy, 3, FIELD_BG)
    else:
        p.disc(cx, cy, 7, FIELD_BG, EDGE)
    p.label(x0 + 24, top, h, text)
    return p.hit(x0, top, x1, h)


def check(p, x0, x1, top, h, text, on):
    cy = top + h / 2
    p.rect(x0 + 2, cy - 7, x0 + 16, cy + 7, ACCENT if on else FIELD_BG, None if on else EDGE)
    p.label(x0 + 22, top, h, text)
    return p.hit(x0, top, x1, h)


def dropdown(p, top, h):
    p.rect(FIELD_X, top, DROP_RIGHT, top + h, FIELD_BG, EDGE, 2)
    cx, cy = (FIELD_X + DROP_RIGHT) / 2, top + h / 2
    p.tri((cx - 4, cy - 2), (cx + 4, cy - 2), (cx, cy + 3), TEXT)


def button(p, x0, x1, top, h, text):
    p.rect(x0, top, x1, top + h, BUTTON_BG, EDGE, 4)
    p.text(x0 + (x1 - x0 - imgui.calc_text_size(text).x) / 2, top + (h - p.line) / 2, text)
    return p.hit(x0, top, x1, h)


def screen(p):
    S = STATE
    row = S["row_h"]
    p.rect(0, 0, SIZE[0], SIZE[1], BG)

    # Search for: three radio rows, the first with the search input beside it
    y = heading(p, 10, "Search for")
    top = y + GAP
    if radio(p, LEFT, LABEL_RIGHT, top, row, "Text:", S["mode"] == 0):
        S["mode"] = 0
    imgui.set_cursor_screen_pos((p.x + FIELD_X, p.y + top))
    imgui.set_next_item_width(RIGHT - FIELD_X)
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (6, max(0.0, (row - p.line) / 2)))
    changed, value = imgui.input_text("##search", S["search"], 256)
    imgui.pop_style_var()
    if changed:
        S["search"] = value
    top += row
    if radio(p, LEFT, RIGHT, top, row, "Field content is NULL", S["mode"] == 1):
        S["mode"] = 1
    top += row
    if radio(p, LEFT, RIGHT, top, row, "Field content is not NULL", S["mode"] == 2):
        S["mode"] = 2
    y = top + row

    # Where to Search: form dropdown, all fields or a single field
    y = heading(p, y + 12, "Where to Search")
    top = y + GAP
    p.label(LEFT, top, row, "Form:")
    dropdown(p, top, row)
    y = top + row
    top = y + GAP
    if radio(p, LEFT, RIGHT, top, CHECK_H, "All fields", not S["single_field"]):
        S["single_field"] = False
    y = top + CHECK_H
    top = y + GAP
    if radio(p, LEFT, LABEL_RIGHT, top, row, "Single field:", S["single_field"]):
        S["single_field"] = True
    if S["single_field"]:
        dropdown(p, top, row)
    y = top + row + GAP + HEAD_H

    # Settings: a heading that folds the section away
    settings_top = y + GAP
    y = heading(p, settings_top, "Settings")
    title_w = imgui.calc_text_size("Settings").x
    if p.hit(HEAD_X, settings_top, HEAD_X + title_w + 16, HEAD_H):
        S["settings_open"] = not S["settings_open"]
    tx, ty = HEAD_X + title_w + 6, settings_top + 5
    if S["settings_open"]:
        p.tri((tx, ty), (tx + 8, ty), (tx + 4, ty + 5), TEXT)
    else:
        p.tri((tx, ty), (tx, ty + 8), (tx + 5, ty + 4), TEXT)
    if S["settings_open"]:
        top = y + GAP
        p.label(LEFT, top, row, "Position:")
        dropdown(p, top, row)
        top += row + GAP
        names = [("apply_format", "Apply field format"), ("backwards", "Search backwards"),
                 ("wildcard", "Wildcard expression")]
        for (key, text), (x0, x1) in zip(names, COLUMNS):
            if check(p, x0, x1, top, CHECK_H, text, S[key]):
                S[key] = not S[key]
        top += CHECK_H + GAP
        names = [("match_case", "Match case"), ("from_top", "From top"), ("regex", "Regular expression")]
        for (key, text), (x0, x1) in zip(names, COLUMNS):
            if check(p, x0, x1, top, CHECK_H, text, S[key]):
                S[key] = not S[key]
        top += CHECK_H + GAP
        if check(p, COLUMNS[0][0], COLUMNS[0][1], top, row, "Match character width", S["match_width"]):
            S["match_width"] = not S["match_width"]
        if check(p, COLUMNS[1][0], 363, top, row, "Sounds like (Japanese)", S["japanese"]):
            S["japanese"] = not S["japanese"]
        button(p, 375, 487, top, row, "Similarities...")
        if check(p, COLUMNS[2][0], 626, top, row, "Similarity search", S["similarity"]):
            S["similarity"] = not S["similarity"]
        button(p, 638, RIGHT, top, row, "Similarities...")
        y = top + row

    # State: a label and the record text, wrapped to the row
    y = heading(p, y + GAP, "State")
    top = y + GAP
    p.label(LEFT, top, HEAD_H, "Record:")
    lines = wrap(S["record"], RIGHT - RECORD_X)
    for i, line in enumerate(lines):
        p.text(RECORD_X, top + (HEAD_H - p.line) / 2 + i * LINE, line)
    y = top + max(HEAD_H, len(lines) * LINE)

    # Buttons along the bottom
    top = y + 12
    for x0, x1, text in BUTTONS:
        button(p, x0, x1, top, row, text)


def draw():
    imgui.push_style_color(imgui.COLOR_FRAME_BACKGROUND, *FIELD_BG)
    imgui.push_style_color(imgui.COLOR_FRAME_BACKGROUND_HOVERED, *FIELD_BG)
    imgui.push_style_color(imgui.COLOR_FRAME_BACKGROUND_ACTIVE, *FIELD_BG)
    imgui.push_style_color(imgui.COLOR_TEXT, *TEXT)
    try:
        screen(Page())
    finally:
        imgui.pop_style_color(4)
