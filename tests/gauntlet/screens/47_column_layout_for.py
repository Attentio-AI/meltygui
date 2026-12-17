import meltygui_imgui as imgui

TITLE = "Column Layout for Table"
SIZE = (569, 619)

MARGIN = 10            # content inset from the window's top, left and right edges
HEADING = "Column Names"
BODY_TOP = 35          # first row of the first section
ROW_H = 34             # a label's row and its combo box
ROW_PITCH = 40         # from one row's top to the next
LABEL_W = 147          # a label cell: its text ends LABEL_GAP before the combo
LABEL_GAP = 12
COMBO_W = 36
CELL_W = 183           # LABEL_W + COMBO_W: one label and combo, then the next cell
COLUMNS = 3
BUTTON_W = 85
BUTTON_H = 34
BUTTON_GAP = 4         # between two buttons
BUTTONS_GAP = 12       # from the last section to the button row

PICKS = ["", "Text", "Name", "Date"]          # what a combo box chooses from
PANEL = (0.45, 0.45, 0.45, 0.2)                 # group outline, faint
WINDOW_BG = (0.965, 0.965, 0.961, 1)
PALETTE = [                                      # colours of the framed controls
    (imgui.COLOR_TEXT, (0.13, 0.13, 0.13, 1)),
    (imgui.COLOR_FRAME_BACKGROUND, (1, 1, 1, 1)),
    (imgui.COLOR_BUTTON, (0.96, 0.96, 0.95, 1)),
    (imgui.COLOR_BUTTON_HOVERED, (0.9, 0.9, 0.89, 1)),
    (imgui.COLOR_BUTTON_ACTIVE, (0.84, 0.84, 0.83, 1)),
    (imgui.COLOR_BORDER, (0.8, 0.8, 0.79, 1)),
    (imgui.COLOR_POPUP_BACKGROUND, (1, 1, 1, 1)),
]

# Rows of label cells per section, left to right; a short row leaves the rest empty.
SHORT_ROWS = [
    ["Short name", "Type", "Year"],
    ["Author(s)", "Title"],
    ["Publisher", "Address", "ISBN"],
    ["Chapter", "Page(s)"],
]
BOOK_ROWS = [
    ["Editor", "Edition"],
    ["Book title", "Volume", "Publication type"],
    ["Organization", "Institution", "University"],
    ["Type of report", "Month"],
]
ARTICLE_ROWS = [
    ["Journal", "Number", "Series"],
    ["Annotation", "Note", "URL"],
]

STATE = {
    "show_book_fields": True,        # the Editor to Type of report section
    "section_gap": 24.0,             # space between two sections
    "user_fields": ["User-defined field 1", "User-defined field 2", "User-defined field 3",
                    "User-defined field 4", "User-defined field 5", "Local copy"],
    "picks": {},                     # label -> index chosen in its combo box
}


def chunks(labels):
    """The user field labels in rows of COLUMNS; an empty list gives no rows."""
    return [labels[i:i + COLUMNS] for i in range(0, len(labels), COLUMNS)]


def sections():
    out = [SHORT_ROWS]
    if STATE["show_book_fields"]:
        out.append(BOOK_ROWS)
    out += [ARTICLE_ROWS, chunks(STATE["user_fields"])]
    return [rows for rows in out if rows]


def field(label, x, y, text_h):
    """A right-aligned label and its combo box, the box's top at (x + LABEL_W, y)."""
    width = imgui.calc_text_size(label).x
    imgui.set_cursor_pos((x + LABEL_W - LABEL_GAP - width, y + (ROW_H - text_h) / 2))
    imgui.text(label)
    imgui.set_cursor_pos((x + LABEL_W, y))
    imgui.set_next_item_width(COMBO_W)
    imgui.push_id(label)
    old = STATE["picks"].get(label, 0)
    _, new = imgui.combo("##pick", old, PICKS)
    imgui.pop_id()
    if new != old:
        STATE["picks"][label] = new


def panel(draw_list):
    """Outline the group that was just ended, in the background channel."""
    low, high = imgui.get_item_rect_min(), imgui.get_item_rect_max()
    draw_list.add_rect(low.x, low.y, high.x, high.y, imgui.get_color_u32_rgba(*PANEL))


def draw():
    text_h = imgui.get_text_line_height()
    draw_list = imgui.get_window_draw_list()
    for color, rgba in PALETTE:
        imgui.push_style_color(color, *rgba)
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (4, (ROW_H - text_h) / 2))

    draw_list.channels_split(2)
    draw_list.channels_set_current(0)
    window_left, window_top = imgui.get_window_position()
    draw_list.add_rect_filled(window_left, window_top, window_left + SIZE[0], window_top + SIZE[1],
                              imgui.get_color_u32_rgba(*WINDOW_BG))
    draw_list.channels_set_current(1)

    imgui.set_cursor_pos((MARGIN, MARGIN))
    imgui.text(HEADING)

    bottom = BODY_TOP
    with imgui.begin_group():
        top = BODY_TOP
        for rows in sections():
            for r, row in enumerate(rows):
                for c, label in enumerate(row):
                    field(label, MARGIN + c * CELL_W, top + r * ROW_PITCH, text_h)
            bottom = top + (len(rows) - 1) * ROW_PITCH + ROW_H
            top = bottom + STATE["section_gap"]
    draw_list.channels_set_current(0)
    panel(draw_list)

    draw_list.channels_set_current(1)
    right = SIZE[0] - MARGIN
    buttons_top = bottom + BUTTONS_GAP
    with imgui.begin_group():
        for label, x in (("Help", MARGIN), ("OK", right - 2 * BUTTON_W - BUTTON_GAP), ("Cancel", right - BUTTON_W)):
            imgui.set_cursor_pos((x, buttons_top))
            imgui.button(label, BUTTON_W, BUTTON_H)
    draw_list.channels_set_current(0)
    panel(draw_list)

    draw_list.channels_merge()
    imgui.pop_style_var()
    imgui.pop_style_color(len(PALETTE))
