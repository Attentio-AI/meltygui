import meltygui_imgui as imgui

TITLE = "Enter Password"
SIZE = (283, 375)

# Everything that changes at run time. The widgets read and write these keys.
STATE = {
    "user": "",
    "password": "",
    "confirm": "",
    "password2": "",
    "confirm2": "",
    "open_password": True,      # the first header toggles this
    "open_second": True,        # the second header toggles this
    "field_height": 34,         # height of every input, label row and button
    "hint": "Passwords must match.",
}

# A section is (header, STATE key that opens it, rows). None is the rule drawn above Confirm.
SECTIONS = (
    ("Password", "open_password", (("User", "user"), ("Password", "password"), None, ("Confirm", "confirm"))),
    ("Second Password", "open_second", (("Password", "password2"), None, ("Confirm", "confirm2"))),
)
BUTTONS = ("Help", "OK", "Cancel")

# Spacings in window pixels. A panel outline sits PANEL_PAD outside what it holds.
PAGE_X0, PAGE_X1, PAGE_Y0 = 6, 277, 6
PANEL_PAD = 4
HEADER_X, HEADER_H, HEADER_GAP = 10, 19, 2
SECTION_GAP = 4
ROWS_X0 = 18
LABEL_X = 22
FIELD_X, FIELD_W = 96, 177
ROW_GAP, RULE_H = 6, 9
HINT_X, HINT_W, HINT_GAP, HINT_PAD = 16, 257, 8, 4
BUTTON_W, BUTTON_GAP = 85, 4
BUTTON_X = 10

INK = (0.10, 0.10, 0.12, 1.0)
DIM = (0.45, 0.45, 0.50, 1.0)
PAPER = (0.98, 0.98, 0.99, 1.0)
OUTLINE = (0.59, 0.59, 0.63, 1.0)
RULE = (0.66, 0.66, 0.70, 1.0)
FIELD_BG = (1.0, 1.0, 1.0, 1.0)
BUTTON_BG = (0.94, 0.94, 0.95, 1.0)
BUTTON_HOVER = (0.89, 0.89, 0.91, 1.0)


def rows_height(fields, field_h):
    return sum(RULE_H if f is None else field_h for f in fields) + ROW_GAP * (len(fields) - 1)


def section_height(fields, field_h, is_open):
    if not is_open:
        return PANEL_PAD + HEADER_H + PANEL_PAD
    return PANEL_PAD + HEADER_H + HEADER_GAP + 2 * PANEL_PAD + rows_height(fields, field_h)


def build(field_h):
    """Panel outlines and pieces in window coordinates, worked out before anything is drawn."""
    panels, pieces = [], []
    y = PAGE_Y0
    for index, (title, open_key, fields) in enumerate(SECTIONS):
        if index:
            y += SECTION_GAP
        is_open = STATE[open_key]
        h = section_height(fields, field_h, is_open)
        panels.append((PAGE_X0, y, PAGE_X1, y + h))
        pieces.append(("header", HEADER_X, y + PANEL_PAD, title, open_key, is_open))
        if is_open:
            rows_top = y + PANEL_PAD + HEADER_H + HEADER_GAP
            panels.append((ROWS_X0, rows_top, PAGE_X1, rows_top + 2 * PANEL_PAD + rows_height(fields, field_h)))
            row_y = rows_top + PANEL_PAD
            for field in fields:
                if field is None:
                    pieces.append(("rule", FIELD_X, row_y))
                    row_y += RULE_H + ROW_GAP
                else:
                    label, key = field
                    pieces.append(("label", LABEL_X, row_y, label))
                    pieces.append(("field", FIELD_X, row_y, key))
                    row_y += field_h + ROW_GAP
        y += h

    hint_y = y + HINT_GAP
    hint_h = imgui.calc_text_size(STATE["hint"], False, HINT_W).y + HINT_PAD
    pieces.append(("hint", HINT_X, hint_y))
    page_bottom = hint_y + hint_h + PANEL_PAD
    panels.insert(0, (PAGE_X0, PAGE_Y0, PAGE_X1, page_bottom))

    button_top = page_bottom + SECTION_GAP
    panels.append((PAGE_X0, button_top, PAGE_X1, button_top + 2 * PANEL_PAD + field_h))
    for i, label in enumerate(BUTTONS):
        pieces.append(("button", BUTTON_X + i * (BUTTON_W + BUTTON_GAP), button_top + PANEL_PAD, label))
    return panels, pieces


def draw_header_arrow(draw_list, x, y, is_open):
    if is_open:
        draw_list.add_triangle_filled(x, y, x + 8, y, x + 4, y + 5, DIM)
    else:
        draw_list.add_triangle_filled(x, y, x + 5, y + 4, x, y + 8, DIM)


def draw():
    imgui.set_cursor_pos((0, 0))
    ox, oy = imgui.get_cursor_screen_pos()
    field_h = STATE["field_height"]
    line_h = imgui.get_text_line_height()
    pad_y = max(0.0, (field_h - line_h) / 2)
    panels, pieces = build(field_h)
    ok_ready = bool(STATE["password"]) and STATE["password"] == STATE["confirm"]

    draw_list = imgui.get_window_draw_list()
    draw_list.add_rect_filled(ox, oy, ox + SIZE[0], oy + SIZE[1], PAPER)
    for x0, y0, x1, y1 in panels:
        draw_list.add_rect(ox + x0, oy + y0, ox + x1, oy + y1, OUTLINE)

    imgui.push_style_color(imgui.COLOR_TEXT, *INK)
    imgui.push_style_color(imgui.COLOR_FRAME_BACKGROUND, *FIELD_BG)
    imgui.push_style_color(imgui.COLOR_BORDER, *RULE)
    imgui.push_style_color(imgui.COLOR_BUTTON, *BUTTON_BG)
    imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, *BUTTON_HOVER)
    imgui.push_style_color(imgui.COLOR_BUTTON_ACTIVE, *BUTTON_HOVER)
    imgui.push_style_var(imgui.STYLE_FRAME_BORDERSIZE, 1.0)
    imgui.push_style_var(imgui.STYLE_FRAME_ROUNDING, 4.0)
    for piece in pieces:
        kind, x, y = piece[:3]
        if kind == "header":
            title, open_key, is_open = piece[3:]
            imgui.set_cursor_pos((x, y))
            if imgui.invisible_button(f"##{open_key}", imgui.calc_text_size(title).x, HEADER_H):
                STATE[open_key] = not is_open
            imgui.set_cursor_pos((x, y))
            imgui.text(title)
            draw_header_arrow(draw_list, ox + HEADER_X + imgui.calc_text_size(title).x + 6, oy + y + 5, is_open)
        elif kind == "rule":
            draw_list.add_line(ox + x, oy + y + 3, ox + x + FIELD_W, oy + y + 3, RULE)
            draw_list.add_line(ox + x, oy + y + 6, ox + x + FIELD_W, oy + y + 6, RULE)
        elif kind == "label":
            imgui.set_cursor_pos((x, y + (field_h - line_h) / 2))
            imgui.text(piece[3])
        elif kind == "field":
            key = piece[3]
            imgui.set_cursor_pos((x, y))
            imgui.set_next_item_width(FIELD_W)
            imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (6.0, pad_y))
            _, STATE[key] = imgui.input_text(f"##{key}", STATE[key], 64)
            imgui.pop_style_var()
        elif kind == "hint":
            imgui.set_cursor_pos((x, y))
            imgui.push_style_color(imgui.COLOR_TEXT, *DIM)
            imgui.push_text_wrap_pos(HINT_X + HINT_W)
            imgui.text_wrapped(STATE["hint"])
            imgui.pop_text_wrap_pos()
            imgui.pop_style_color()
        elif kind == "button":
            label = piece[3]
            imgui.set_cursor_pos((x, y))
            if label == "OK" and not ok_ready:
                imgui.push_style_color(imgui.COLOR_TEXT, *DIM)
                imgui.button(label, BUTTON_W, field_h)
                imgui.pop_style_color()
            else:
                imgui.button(label, BUTTON_W, field_h)
    imgui.pop_style_var(2)
    imgui.pop_style_color(6)
