import math

import meltygui_imgui as imgui

TITLE = "Titles"
SIZE = (400, 508)        # the window; the main region is sized inside it

PAD = 10                 # window margin
GRID = 8                 # the main region's width snaps to this grid
ROW_H = 34               # one label and its framed field; the main region's height snaps to whole rows
ROW_GAP = 6
HEAD_H = 19              # a section heading
SECTION_GAP = 12
INDENT = 12              # axis rows sit under their heading
LABEL_FRAC = 0.36        # the label column's share of a form, kept between the two limits
LABEL_MIN, LABEL_MAX = 56, 110
LABEL_GAP = 6
FORM_FRAC = 0.58         # panes: the form's share of the width, limited to FORM_MIN..FORM_MAX
FORM_MIN, FORM_MAX = 160, 300
PREVIEW_MIN, PREVIEW_MAX = 110, 180   # under PREVIEW_MIN the preview is left out
PREVIEW_GAP = 8
PREVIEW_INSET = 10
ASPECT = (4, 3)          # the preview page, fitted inside its box by width or by height
MAIN_MIN_W = 200         # the main region's limits
MAIN_GAP = 12            # from the main region to the buttons, where the resize grip sits
GRIP = 12
BUTTON_H = 34
BUTTON_GAP = 4
BUTTONS = ("Help", "OK", "Cancel")
MAX_W = SIZE[0] - 2 * PAD
MAX_H = (SIZE[1] - 2 * PAD - MAIN_GAP - BUTTON_H) // ROW_H * ROW_H

PANE_BG = (0.95, 0.95, 0.95, 1.0)
PAGE_BG = (1.0, 1.0, 1.0, 1.0)
BORDER = (0.7, 0.7, 0.7, 1.0)
TEXT = (0.1, 0.1, 0.1, 1.0)
CHART = (0.2, 0.45, 0.8, 1.0)
SERIES = (0.2, 0.55, 0.4, 0.75, 0.6)

SECTIONS = (("Axes", "axes_open", "axes"), ("Secondary Axes", "secondary_open", "secondary"))

STATE = {
    "width": 360,            # the main region, dragged by its grip; snapped and limited when drawn
    "height": 408,
    "axes_open": True,       # clicking a heading shows or hides its rows
    "secondary_open": True,
    "top": [{"label": "Title", "text": "Sales by region"}, {"label": "Subtitle", "text": "2026"}],
    "axes": [{"label": "X axis", "text": "Region"}, {"label": "Y axis", "text": "Revenue"}, {"label": "Z axis", "text": ""}],
    "secondary": [{"label": "X axis", "text": ""}, {"label": "Y axis", "text": ""}],
}
# where the layout jumps: the preview is left out below a width, the height stops at its minimum and maximum
BREAKS = ("width", "height")


def clamp(value, low, high):
    return max(low, min(value, high))


def snapped(value, low, high, step):
    return clamp(round(value / step) * step, low, high)


def text_of(rows, i, fallback):
    return rows[i]["text"] if len(rows) > i and rows[i]["text"] else fallback


def rows_height(rows):
    return len(rows) * ROW_H + max(len(rows) - 1, 0) * ROW_GAP


def section_height(key, rows):
    body = ROW_GAP + rows_height(rows) if STATE[key] and rows else 0
    return HEAD_H + body + SECTION_GAP


def form_height():
    height = rows_height(STATE["top"]) + SECTION_GAP
    for _, key, rows_key in SECTIONS:
        height += section_height(key, STATE[rows_key])
    return height


def main_size():
    min_h = math.ceil(form_height() / ROW_H) * ROW_H   # the form never overflows the main region
    STATE["width"] = clamp(STATE["width"], MAIN_MIN_W, MAX_W)
    STATE["height"] = clamp(STATE["height"], min_h, MAX_H)
    return (snapped(STATE["width"], MAIN_MIN_W, MAX_W // GRID * GRID, GRID),
            snapped(STATE["height"], min_h, MAX_H, ROW_H))


def split_panes(width):
    """The form and the preview share the width by FORM_FRAC; the preview is the least important and is left out first."""
    avail = width - PREVIEW_GAP
    form = round(clamp(avail * FORM_FRAC, FORM_MIN, FORM_MAX))
    preview = min(avail - form, PREVIEW_MAX)
    if preview < PREVIEW_MIN:
        return min(avail, FORM_MAX), 0
    return form, preview


def rows_block(name, rows, x, y, width):
    """Labels and framed fields in two columns; the label column is a share of the width."""
    label_w = clamp(round(width * LABEL_FRAC), LABEL_MIN, LABEL_MAX)
    field_x = x + label_w + LABEL_GAP
    field_w = width - label_w - LABEL_GAP
    pad_y = (ROW_H - imgui.get_text_line_height()) / 2
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (6, pad_y))
    for i, row in enumerate(rows):
        row_y = y + i * (ROW_H + ROW_GAP)
        imgui.set_cursor_pos((x, row_y + pad_y))
        imgui.text(row["label"])
        imgui.set_cursor_pos((field_x, row_y))
        imgui.set_next_item_width(field_w)
        changed, value = imgui.input_text(f"##{name}{i}", row["text"], 256)
        if changed:
            row["text"] = value
    imgui.pop_style_var()
    return y + rows_height(rows)


def section(title, key, rows, y, width):
    """A heading; a click on it shows or hides the rows under it."""
    imgui.set_cursor_pos((0, y))
    imgui.text(title)
    imgui.set_cursor_pos((0, y))
    if imgui.invisible_button(f"{key}_head", width, HEAD_H):
        STATE[key] = not STATE[key]
    y += HEAD_H
    if STATE[key] and rows:
        y = rows_block(key, rows, INDENT, y + ROW_GAP, width - INDENT)
    return y + SECTION_GAP


def paint_preview(x, y, width, height):
    """A page of ASPECT fitted in the box: the width or the height binds, whichever is smaller."""
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(x, y, x + width, y + height, PANE_BG)
    draw.add_rect(x, y, x + width, y + height, BORDER)
    page_w = min(width - 2 * PREVIEW_INSET, (height - 2 * PREVIEW_INSET) * ASPECT[0] / ASPECT[1])
    page_h = page_w * ASPECT[1] / ASPECT[0]
    px, py = x + (width - page_w) / 2, y + (height - page_h) / 2
    draw.add_rect_filled(px, py, px + page_w, py + page_h, PAGE_BG)
    draw.add_rect(px, py, px + page_w, py + page_h, BORDER)
    draw.push_clip_rect(px, py, px + page_w, py + page_h, True)
    line_h = imgui.get_text_line_height()
    draw.add_text(px + 8, py + 6, TEXT, text_of(STATE["top"], 0, "Chart title"))
    draw.add_text(px + 8, py + 6 + line_h, TEXT, text_of(STATE["top"], 1, ""))
    left, right = px + 12, px + page_w - 10
    top, bottom = py + page_h * 0.4, py + page_h - 12
    draw.add_line(left, top, left, bottom, TEXT)
    draw.add_line(left, bottom, right, bottom, TEXT)
    step = (right - left) / (len(SERIES) - 1)
    points = [(left + i * step, bottom - v * (bottom - top)) for i, v in enumerate(SERIES)]
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        draw.add_line(ax, ay, bx, by, CHART, 2)
    draw.pop_clip_rect()


def draw_grip(width, height):
    """The corner in the gap under the main region: drag it to change STATE width and height."""
    imgui.set_cursor_pos((PAD + width - GRIP, PAD + height))
    imgui.invisible_button("grip", GRIP, GRIP)
    if imgui.is_item_active():
        drag = imgui.get_io().mouse_delta
        STATE["width"] += drag.x
        STATE["height"] += drag.y
    corner = imgui.get_item_rect_min()
    draw = imgui.get_window_draw_list()
    draw.add_line(corner.x + GRIP - 2, corner.y + 3, corner.x + 3, corner.y + GRIP - 2, BORDER)
    draw.add_line(corner.x + GRIP - 2, corner.y + 7, corner.x + 7, corner.y + GRIP - 2, BORDER)


def draw():
    main_w, main_h = main_size()
    form_w, preview_w = split_panes(main_w)

    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, 0))
    imgui.set_cursor_pos((PAD, PAD))
    with imgui.begin_child("main", main_w, main_h, False):
        origin = imgui.get_cursor_screen_pos()
        y = rows_block("top", STATE["top"], 0, 0, form_w) + SECTION_GAP
        for title, key, rows_key in SECTIONS:
            y = section(title, key, STATE[rows_key], y, form_w)
        if preview_w:
            paint_preview(origin.x + form_w + PREVIEW_GAP, origin.y, preview_w, main_h)
    imgui.pop_style_var(2)

    draw_grip(main_w, main_h)
    button_w = (SIZE[0] - 2 * PAD - 2 * BUTTON_GAP) / len(BUTTONS)
    for i, label in enumerate(BUTTONS):
        imgui.set_cursor_pos((PAD + i * (button_w + BUTTON_GAP), PAD + main_h + MAIN_GAP))
        imgui.button(label, button_w, BUTTON_H)
