"""Mail Merge dialog: a Records column on the left, the Output column on the right, and the buttons along the bottom.

Rows are placed one after another by a running y, so a row that closes moves everything below it up.
"""
import contextlib

import meltygui_imgui as imgui

TITLE = "Mail Merge"
SIZE = (769, 611)
STATE = {
    "left_width": 366.0,                      # the Records column's width, clamped in draw()
    "records": 0,                             # 0 All, 1 Selected records, 2 From
    "from": 0,
    "to": 0,
    "output": 0,                              # 0 Printer, 1 Electronic, 2 File
    "single_jobs": False,
    "merge": 0,                               # 0 Save as single document, 1 Save as individual documents
    "generate_name": False,
    "field": 0,
    "path": "",
    "file_format": 0,
    "password": True,                         # shows the Password field row when on
    "password_field": 0,
    "subject": "",
    "attachments": "",
    "mail_formats": [["HTML", False], ["RTF", False], ["%PRODUCTNAME Writer", False]],   # a row per entry
}

FIELDS = ["", "First name", "Last name", "City", "E-mail"]
FILE_FORMATS = ["Writer", "Word 2007", "PDF"]

# Levers: row heights, the gap between rows, the margin from the window edge, the column offsets.
ROW = 23                # checkbox, radio and list rows
ENTRY = 34              # entries, combos, spins and browse buttons
GAP = 6
MARGIN = 10
GROUP_PAD = 4           # the Records outline around its rows
COLUMN_GAP = 12         # between the Records column and the Output column
LEFT_MIN = 300          # the Records column's width is clamped so the Output column keeps this much
RADIO_PAD = 26          # a radio's circle and spacing around its text
LABEL_DX = 36           # right column: labels, from the Output column's left edge
FIELD_DX = 134          # right column: fields
BROWSE_W = 50
END_DX = 56             # right column: fields stop this far from the right edge, before the browse buttons
BUTTON_W = 85
MAIL_PITCH = 29         # ROW plus GAP

BG = (0.96, 0.96, 0.95, 1)
PANEL = (0.92, 0.92, 0.91, 1)
EDGE = (0.70, 0.70, 0.70, 1)
TEXT = (0.10, 0.10, 0.10, 1)
DIM = (0.55, 0.55, 0.55, 1)
FIELD = (1.0, 1.0, 1.0, 1)
ACCENT = (0.20, 0.50, 0.90, 1)

PALETTE = (
    (imgui.COLOR_TEXT, TEXT),
    (imgui.COLOR_FRAME_BACKGROUND, FIELD),
    (imgui.COLOR_FRAME_BACKGROUND_HOVERED, FIELD),
    (imgui.COLOR_FRAME_BACKGROUND_ACTIVE, FIELD),
    (imgui.COLOR_BUTTON, PANEL),
    (imgui.COLOR_BUTTON_HOVERED, EDGE),
    (imgui.COLOR_BUTTON_ACTIVE, EDGE),
    (imgui.COLOR_CHECK_MARK, ACCENT),
)


class Sheet:
    """Places and paints in window coordinates; the window's own padding is ignored."""

    def __init__(self):
        imgui.set_cursor_pos((0, 0))
        self.ox, self.oy = imgui.get_cursor_screen_pos()
        self.dl = imgui.get_window_draw_list()
        pad, free = imgui.get_style().window_padding, imgui.get_content_region_available()
        self.w, self.h = free.x + pad.x, free.y + pad.y
        self.text_h = imgui.get_text_line_height()
        self.frame_h = imgui.get_frame_height()

    def at(self, x, y):
        imgui.set_cursor_screen_pos((self.ox + x, self.oy + y))

    def box(self, x0, y0, x1, y1, col=PANEL, rounding=3):
        self.dl.add_rect_filled(self.ox + x0, self.oy + y0, self.ox + x1, self.oy + y1, col, rounding)

    def outline(self, x0, y0, x1, y1):
        self.dl.add_rect(self.ox + x0, self.oy + y0, self.ox + x1, self.oy + y1, EDGE, 3)

    def label(self, x, y, h, text, col=TEXT):
        self.at(x, y + (h - self.text_h) / 2)
        imgui.text_colored(text, *col)

    def radio(self, x, y, text, active):
        self.at(x, y + (ROW - self.frame_h) / 2)
        return imgui.radio_button(text, active)

    def check(self, x, y, text, on):
        self.at(x, y + (ROW - self.frame_h) / 2)
        return imgui.checkbox(text, on)

    @contextlib.contextmanager
    def tall(self, x, y, width):
        """Frame padding that makes the next framed widget ENTRY high, placed at x, y, width wide."""
        self.at(x, y)
        imgui.set_next_item_width(width)
        imgui.push_style_var(imgui.STYLE_FRAME_PADDING, (6, (ENTRY - self.text_h) / 2))
        try:
            yield
        finally:
            imgui.pop_style_var()


@contextlib.contextmanager
def palette():
    for idx, col in PALETTE:
        imgui.push_style_color(idx, *col)
    try:
        yield
    finally:
        imgui.pop_style_color(len(PALETTE))


def records(s, left_w):
    x0, x1 = MARGIN + 12, MARGIN + left_w
    s.label(MARGIN, MARGIN, ROW, "Records", ACCENT)
    s.outline(MARGIN + 8, 31, x1 + GROUP_PAD, 131)
    for i, text in enumerate(("All", "Selected records")):
        y = 35 + i * 29
        s.box(x0, y, x1, y + ROW)
        if s.radio(x0 + 4, y, text, STATE["records"] == i):
            STATE["records"] = i
    # From row: the radio, a spin, "To:" and a spin share the row width
    y = 93
    s.box(x0, y, x0 + 64, y + ENTRY)
    if s.radio(x0 + 4, y, "From:", STATE["records"] == 2):
        STATE["records"] = 2
    spin = max(60, (x1 - x0 - 64 - 12 - 12 - 18 - 10) / 2)
    with s.tall(x0 + 64 + 12, y, spin):
        _, STATE["from"] = imgui.input_int("##from", STATE["from"])
    to_x = x0 + 64 + 12 + spin + 12
    s.label(to_x, y, ENTRY, "To:")
    with s.tall(to_x + 18 + 10, y, x1 - (to_x + 18 + 10)):
        _, STATE["to"] = imgui.input_int("##to", STATE["to"])


def output(s, rx, rend):
    s.label(rx, MARGIN, ROW, "Output")
    x = rx + 12
    for i, text in enumerate(("Printer", "Electronic", "File")):
        w = imgui.calc_text_size(text).x + RADIO_PAD
        s.box(x, 35, x + w, 35 + ROW)
        if s.radio(x + 4, 35, text, STATE["output"] == i):
            STATE["output"] = i
        x += w + GAP
    s.box(rx + 12, 64, rend, 64 + ROW)
    _, STATE["single_jobs"] = s.check(rx + 16, 64, "Single print jobs", STATE["single_jobs"])
    s.label(rx + 12, 93, ROW, "Save Merged Document")
    for i, text in enumerate(("Save as single document", "Save as individual documents")):
        y = 118 + i * 29
        s.box(rx + 24, y, rx + 24 + imgui.calc_text_size(text).x + RADIO_PAD, y + ROW)
        if s.radio(rx + 28, y, text, STATE["merge"] == i):
            STATE["merge"] = i
    s.box(rx + LABEL_DX, 176, rend, 176 + ROW)
    _, STATE["generate_name"] = s.check(rx + LABEL_DX + 4, 176, "Generate file name from database", STATE["generate_name"])


def merge_fields(s, rx, rend):
    """Rows from Field down to Mail format: labels in one column, fields in the next."""
    field_x, end_x = rx + FIELD_DX, rend - END_DX
    dim = STATE["output"] != 1
    s.label(rx + LABEL_DX, 205, ENTRY, "Field:")
    with s.tall(field_x, 205, rend - field_x):
        _, STATE["field"] = imgui.combo("##field", STATE["field"], FIELDS)
    s.label(rx + LABEL_DX, 245, ENTRY, "Path:")
    with s.tall(field_x, 245, end_x - field_x):
        _, STATE["path"] = imgui.input_text("##path", STATE["path"], 256)
    with s.tall(rend - BROWSE_W, 245, BROWSE_W):
        imgui.button("...", BROWSE_W, ENTRY)
    s.label(rx + LABEL_DX, 285, ENTRY, "File format:")
    with s.tall(field_x, 285, rend - field_x):
        _, STATE["file_format"] = imgui.combo("##format", STATE["file_format"], FILE_FORMATS)

    s.box(rx + LABEL_DX, 325, end_x, 325 + ROW)
    _, STATE["password"] = s.check(rx + LABEL_DX + 4, 325, "Save with password", STATE["password"])
    y = 325 + ROW + GAP
    if STATE["password"]:
        s.label(rx + LABEL_DX, y, ENTRY, "Password field:")
        with s.tall(field_x, y, end_x - field_x):
            _, STATE["password_field"] = imgui.combo("##password", STATE["password_field"], FIELDS)
        y += ENTRY + GAP
    s.label(rx + LABEL_DX, y, ENTRY, "Subject:", DIM if dim else TEXT)
    with s.tall(field_x, y, end_x - field_x):
        _, STATE["subject"] = imgui.input_text("##subject", STATE["subject"], 256)
    y += ENTRY + GAP
    s.label(rx + LABEL_DX, y, ENTRY, "Attachments:", DIM if dim else TEXT)
    with s.tall(field_x, y, end_x - field_x):
        _, STATE["attachments"] = imgui.input_text("##attachments", STATE["attachments"], 256)
    with s.tall(rend - BROWSE_W, y, BROWSE_W):
        imgui.button("...##attach", BROWSE_W, ENTRY)
    y += ENTRY + GAP
    s.label(rx + LABEL_DX, y, ROW, "Mail format:", DIM if dim else TEXT)
    for i, mail in enumerate(STATE["mail_formats"]):
        row_y = y + i * MAIL_PITCH
        s.box(field_x, row_y, end_x, row_y + ROW)
        _, mail[1] = s.check(field_x + 4, row_y, mail[0], mail[1])


def draw():
    s = Sheet()
    s.box(0, 0, s.w, s.h, BG, 0)
    with palette():
        left_w = min(max(STATE["left_width"], LEFT_MIN), s.w - 2 * MARGIN - COLUMN_GAP - LEFT_MIN)
        rx, rend = MARGIN + left_w + COLUMN_GAP, s.w - MARGIN
        records(s, left_w)
        output(s, rx, rend)
        merge_fields(s, rx, rend)
        # the button row sits on the bottom edge, whatever the window height
        by = s.h - MARGIN - ENTRY
        s.at(MARGIN, by)
        imgui.button("Help", BUTTON_W, ENTRY)
        s.at(rend - 2 * BUTTON_W - GAP, by)
        imgui.button("OK", BUTTON_W, ENTRY)
        s.at(rend - BUTTON_W, by)
        imgui.button("Cancel", BUTTON_W, ENTRY)
