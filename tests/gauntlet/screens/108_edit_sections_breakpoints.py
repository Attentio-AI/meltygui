"""Edit Sections dialog: a section list beside link, write protection, hide and properties groups, buttons below.
Narrower, the list moves on top, labels move above their fields and the buttons fold into More."""
from contextlib import contextmanager

import meltygui_imgui as imgui

TITLE = "Edit Sections"
SIZE = (610, 483)

# The window's own 8 px padding plus PAD gives the 10 px margin. Change the margins here.
PAD = 2
ITEM_GAP = 8
ROW_GAP = 6            # space between rows
STEP = 12              # one indent: checkboxes sit one step in, fields two steps in
LEFT_W = 180           # the section list panel, wide layout
COL_GAP = 12           # between the two panels, wide layout
WIDE_W = 560           # main region at or above this: the section list sits beside the edit panel
NARROW_W = 440         # below this the button row is one More button
LIST_H = 350           # the section list box, wide layout
LIST_STACKED_H = 110   # the section list box once it moves on top
TOP_H = 417            # the two panels, wide layout: the button bar sits below them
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
TEXT_LEN = 256

# "width" is the main region (the window's width less its padding). Its layout changes at WIDE_W and NARROW_W.
BREAKS = ("width",)

STATE = {
    "width": 594,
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

ALL_ACTIONS = ["Help", "OK", "Cancel", "Options...", "Remove"]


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


def row(cells, gap=CELL_GAP):
    """Cells (width, draw) side by side. A width of None takes what the others leave, a draw of None is a spacer."""
    room = imgui.get_content_region_available().x
    fixed = sum(w for w, _ in cells if w is not None)
    fill = room - fixed - gap * (len(cells) - 1)
    slack = 0.0
    for i, (w, draw) in enumerate(cells):
        if w is None:
            w = fill
        if i:
            imgui.same_line(0, max(0.0, gap + slack))
        if draw is None:
            imgui.dummy(w, 0)
        else:
            draw(w)
        slack = w - imgui.get_item_rect_size().x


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


def field(label, cells, stacked):
    """A label beside its controls, or above them when stacked."""
    if stacked:
        imgui.text(label)
        row(cells)
    else:
        row([(LABEL_W - CELL_GAP, text_cell(label))] + cells)


def group_gap():
    """An empty item: with the spacing either side, two ROW_GAP between groups."""
    imgui.dummy(0, 0)


def heading(text, first=False):
    if not first:
        group_gap()
    imgui.text(text)
    group_gap()


def sections_panel(width, list_h):
    heading("Section", first=True)
    with indented():
        imgui.set_next_item_width(width - STEP)
        with tall_frames():
            _, STATE["name"] = imgui.input_text("##name", STATE["name"], TEXT_LEN)
        with imgui.begin_child("sections", width - STEP, list_h, True):
            for i, name in enumerate(STATE["sections"]):
                clicked, _ = imgui.selectable(name, i == STATE["selected"])
                if clicked:
                    STATE["selected"] = i


def edit_panel(stacked):
    heading("Link", first=True)
    with indented():
        checkbox("Link", "link")
        checkbox("DDE", "dde")
        if STATE["link"]:
            with indented(), tall_frames():
                field("File name", [(None, input_cell("file_name")),
                                    (BROWSE_W, button_cell("Browse...", FIELD_H))], stacked)
                field("Section", [(None, combo_cell("section", STATE["sections"] or [""]))], stacked)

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
                field("With Condition", [(None, input_cell("condition"))], stacked)

    heading("Properties")
    with indented():
        checkbox("Editable in read-only document", "editable")


def more_button(actions, width):
    """A More... button; its menu opens under it and holds the actions that did not fit the row."""
    if imgui.button("More...", width, BUTTON_H):
        imgui.open_popup("more_menu")
    x, bottom = imgui.get_item_rect_min().x, imgui.get_item_rect_max().y
    imgui.set_next_window_position(x, bottom + 2)
    if imgui.begin_popup("more_menu"):
        for label in actions:
            clicked, _ = imgui.selectable(label, False)
            if clicked:
                imgui.close_current_popup()
        imgui.end_popup()


def button_bar(width):
    if width >= WIDE_W:
        cells = [(BUTTON_W, button_cell("Help")), (None, None)]
        cells += [(BUTTON_W, button_cell(label)) for label in ["OK", "Cancel", "Options...", "Remove"]]
        row(cells, gap=BUTTON_GAP)
    elif width >= NARROW_W:
        row([(BUTTON_W, button_cell("Help")), (None, None),
             (BUTTON_W, button_cell("OK")), (BUTTON_W, button_cell("Cancel")),
             (BUTTON_W, lambda w: more_button(["Options...", "Remove"], w))], gap=BUTTON_GAP)
    else:
        row([(None, None), (BUTTON_W, lambda w: more_button(ALL_ACTIONS, w))], gap=BUTTON_GAP)


def wide_body():
    room = imgui.get_content_region_available().x
    edit_w = room - LEFT_W - COL_GAP
    with imgui.begin_group():
        sections_panel(LEFT_W, LIST_H)
    imgui.same_line(0, COL_GAP)
    with imgui.begin_child("edit", edit_w, TOP_H, False, imgui.WINDOW_NO_SCROLLBAR):
        edit_panel(stacked=False)


def stacked_body():
    sections_panel(imgui.get_content_region_available().x, LIST_STACKED_H)
    edit_panel(stacked=True)


def draw():
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (PAD, PAD))
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (ITEM_GAP, ROW_GAP))
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, FRAME_PAD)
    with imgui.begin_child("main", STATE["width"], 0, False, imgui.WINDOW_NO_SCROLLBAR):
        room = imgui.get_content_region_available().x
        body_h = imgui.get_content_region_available().y - BUTTON_H - ROW_GAP
        imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
        with imgui.begin_child("body", room, body_h, False):
            if STATE["width"] >= WIDE_W:
                wide_body()
            else:
                stacked_body()
        imgui.pop_style_var()
        button_bar(STATE["width"])
    imgui.pop_style_var(3)
