"""Edit Sections dialog: a section list beside link, write protection, hide and properties groups, buttons below."""
from contextlib import contextmanager

import meltygui_imgui as imgui

TITLE = "Edit Sections"
SIZE = (610, 483)

# The window's own 8 px padding plus PAD gives the 10 px margin. Change the margins here.
PAD = 2
ITEM_GAP = 8
ROW_GAP = 6            # space between rows
STEP = 12              # one indent: checkboxes sit one step in, fields two steps in
LEFT_W = 180           # the section list panel
COL_GAP = 12           # between the two panels
SPLIT_MIN_W = 260      # narrower than LEFT_W + COL_GAP + this, the panels stack
LIST_H = 350           # the section list box
TOP_H = 417            # the two panels: the button bar sits below them
LABEL_W = 102          # label column of a field, its gap included
CELL_GAP = 12          # between side by side controls
BROWSE_W = 92
PASSWORD_W = 104
FIELD_H = 34           # tall controls: file name, section, password, browse
FRAME_PAD = (4, 5)     # checkboxes and their labels are 23 px tall
FIELD_PAD = (6, 10)    # frame padding that makes an input or combo FIELD_H tall
BUTTON_W = 102
BUTTON_H = 34
BUTTON_GAP = 4
MIN_FIELD_W = 120      # a field narrower than this takes its own line
TEXT_LEN = 256

STATE = {
    "width": 594,           # the main region: the window's width less its padding
    "name": "",
    "sections": [],         # the list box; empty when the dialog opens
    "selected": -1,
    "link": True,
    "dde": False,
    "file_name": "",
    "section": 0,
    "protect": True,
    "with_password": False,
    "hide": True,
    "condition": "",
    "editable": True,
}


@contextmanager
def indented(steps=1):
    imgui.indent(steps * STEP)
    try:
        yield
    finally:
        imgui.unindent(steps * STEP)


@contextmanager
def tall_frames():
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, FIELD_PAD)
    try:
        yield
    finally:
        imgui.pop_style_var()


def row(cells, gap=CELL_GAP, min_fill=0):
    """Cells (width, draw) side by side. A width of None takes what the others leave, a draw of None is a spacer.
    Too narrow for that, each cell starts its own line. Change the gaps and widths at the top of the file."""
    room = imgui.get_content_region_available().x
    fixed = sum(w for w, _ in cells if w is not None)
    fill = room - fixed - gap * (len(cells) - 1)
    stacked = fill < min_fill
    slack = 0.0
    drawn = False
    for w, draw in cells:
        if w is None:
            w = room if stacked else fill
        if draw is None:
            if stacked:
                continue
            draw = lambda w: imgui.dummy(w, 0)
        if drawn and not stacked:
            imgui.same_line(0, max(0.0, gap + slack))
        draw(w)
        slack = w - imgui.get_item_rect_size().x
        drawn = True


def text_cell(label):
    return lambda w: imgui.text(label)


def button_cell(label, height=BUTTON_H):
    return lambda w: imgui.button(label, w, height)


def input_cell(key):
    def draw(w):
        imgui.set_next_item_width(w)
        _, STATE[key] = imgui.input_text(f"##{key}", STATE[key], TEXT_LEN)
    return draw


def combo_cell(key, items):
    def draw(w):
        imgui.set_next_item_width(w)
        _, STATE[key] = imgui.combo(f"##{key}", STATE[key], items)
    return draw


def checkbox(label, key):
    _, STATE[key] = imgui.checkbox(label, STATE[key])


def check_cell(label, key):
    return lambda w: checkbox(label, key)


def group_gap():
    """An empty item: with the spacing either side, two ROW_GAP between groups."""
    imgui.dummy(0, 0)


def heading(text, first=False):
    if not first:
        group_gap()
    imgui.text(text)
    group_gap()


def sections_panel(width):
    heading("Section", first=True)
    with indented():
        imgui.set_next_item_width(width - STEP)
        with tall_frames():
            _, STATE["name"] = imgui.input_text("##name", STATE["name"], TEXT_LEN)
        with imgui.begin_child("sections", width - STEP, LIST_H, True):
            for i, name in enumerate(STATE["sections"]):
                clicked, _ = imgui.selectable(name, i == STATE["selected"])
                if clicked:
                    STATE["selected"] = i


def edit_panel():
    heading("Link", first=True)
    with indented():
        checkbox("Link", "link")
        checkbox("DDE", "dde")
        if STATE["link"]:
            with indented(), tall_frames():
                row([(LABEL_W - CELL_GAP, text_cell("File name")),
                     (None, input_cell("file_name")),
                     (BROWSE_W, button_cell("Browse...", FIELD_H))], min_fill=MIN_FIELD_W)
                row([(LABEL_W - CELL_GAP, text_cell("Section")),
                     (None, combo_cell("section", STATE["sections"] or [""]))], min_fill=MIN_FIELD_W)

    heading("Write Protection")
    with indented():
        checkbox("Protect", "protect")
        with indented(), tall_frames():
            row([(None, check_cell("With password", "with_password")),
                 (PASSWORD_W, button_cell("Password...", FIELD_H))])

    heading("Hide")
    with indented():
        checkbox("Hide", "hide")
        if STATE["hide"]:
            with indented(), tall_frames():
                row([(LABEL_W - CELL_GAP, text_cell("With Condition")),
                     (None, input_cell("condition"))], min_fill=MIN_FIELD_W)

    heading("Properties")
    with indented():
        checkbox("Editable in read-only document", "editable")


def button_bar():
    cells = [(BUTTON_W, button_cell("Help")), (None, None)]
    cells += [(BUTTON_W, button_cell(label)) for label in ["OK", "Cancel", "Options...", "Remove"]]
    row(cells, gap=BUTTON_GAP)


def draw():
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (PAD, PAD))
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (ITEM_GAP, ROW_GAP))
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, FRAME_PAD)
    with imgui.begin_child("main", STATE["width"], 0, False, imgui.WINDOW_NO_SCROLLBAR):
        room = imgui.get_content_region_available().x
        edit_w = room - LEFT_W - COL_GAP
        if edit_w >= SPLIT_MIN_W:
            with imgui.begin_group():
                sections_panel(LEFT_W)
            imgui.same_line(0, COL_GAP)
            imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
            with imgui.begin_child("edit", edit_w, TOP_H, False, imgui.WINDOW_NO_SCROLLBAR):
                edit_panel()
            imgui.pop_style_var()
        else:
            sections_panel(room)
            edit_panel()
        group_gap()
        button_bar()
    imgui.pop_style_var(3)
