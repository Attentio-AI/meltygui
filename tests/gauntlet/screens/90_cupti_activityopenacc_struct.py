"""CUpti_ActivityOpenAcc struct reference page: header, field table, and the detailed description."""
import contextlib

import meltygui_imgui as imgui

TITLE = "CUpti_ActivityOpenAcc Struct Reference"
SIZE = (1067, 690)

PAGE_INDENT = 2               # with the window's 8 px padding, content starts at 10, 10
TITLE_SCALE = 1.4             # the page title is larger than body text
HEADER_X, HEADER_W = 400, 360  # the title block is centred in this column
CELL_PAD_X = 4                # table cell padding; the type column is right aligned inside it
TYPE_COL_W = 190              # type column width, its text ends 196 px from the window edge
LINK_INDENT = 40              # the "See also" link sits under its label
LINK = (0.13, 0.25, 0.55, 1.0)
TEXT = (0.92, 0.92, 0.92, 1.0)

STATE = {
    "gap": 12,                # space between lines inside a section (item spacing y)
    "heading_gap": 25,        # space before a section heading; the intro uses heading_gap + gap
    "row_pad": 1.5,           # table row padding: a row is about 13 + 2 * row_pad tall
    "fields": [
        ("uint64_t", "async"), ("uint64_t", "asyncMap"), ("uint32_t", "cuContextId"),
        ("uint32_t", "cuDeviceId"), ("uint32_t", "cuProcessId"), ("uint32_t", "cuStreamId"),
        ("uint32_t", "cuThreadId"), ("uint32_t", "deviceNumber"), ("uint32_t", "deviceType"),
        ("uint64_t", "end"), ("uint32_t", "endLineNo"), ("CUpti_OpenAccEventKind", "eventKind"),
        ("uint32_t", "externalId"), ("uint32_t", "funcEndLineNo"), ("uint32_t", "funcLineNo"),
        ("uint32_t", "implicit"), ("CUpti_ActivityKind", "kind"), ("uint32_t", "lineNo"),
        ("CUpti_OpenAccConstructKind", "parentConstruct"), ("uint64_t", "start"),
        ("uint32_t", "threadId"), ("uint32_t", "version"),
    ],
    "intro": "The base activity record for OpenAcc records.",
    "detail": ("The OpenACC activity API part uses CUpti_ActivityOpenAcc as a generic representation for any "
               "OpenACC activity. The 'kind' field is used to determine the specific activity kind, and from "
               "that the CUpti_ActivityOpenAcc object can be cast to the specific OpenACC activity record type "
               "appropriate for that kind."),
    "note": ("Note that all OpenACC activity record types are padded and aligned to ensure that each member of "
             "the record is naturally aligned."),
    "see_also": "CUpti_ActivityKind",
}


@contextlib.contextmanager
def spaced(y):
    """Items inside get item spacing y; the gap after the block is y too, so set it on the last block."""
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, y))
    try:
        yield
    finally:
        imgui.pop_style_var()


def centred(text, width, color=TEXT):
    pad = (width - imgui.calc_text_size(text).x) / 2
    imgui.indent(pad)
    imgui.text_colored(text, *color)
    imgui.unindent(pad)


def type_cell(text):
    """Right aligned in the cell: painted, so the cell keeps the row's height."""
    x, y = imgui.get_cursor_screen_pos()
    right = x + TYPE_COL_W - 2 * CELL_PAD_X
    imgui.get_window_draw_list().add_text(right - imgui.calc_text_size(text).x, y, TEXT, text)


def header():
    gap = STATE["gap"]
    imgui.indent(HEADER_X)
    imgui.set_window_font_scale(TITLE_SCALE)
    with spaced(3):
        centred(TITLE, HEADER_W)
    imgui.set_window_font_scale(1.0)
    with spaced(gap):
        centred("[CUPTI Activity API]", HEADER_W, LINK)
    imgui.unindent(HEADER_X)


def fields():
    with spaced(STATE["heading_gap"]):
        imgui.push_style_var(imgui.STYLE_CELL_PADDING, (CELL_PAD_X, STATE["row_pad"]))
        if imgui.begin_table("fields", 2):
            imgui.table_setup_column("type", imgui.TABLE_COLUMN_WIDTH_FIXED, TYPE_COL_W)
            imgui.table_setup_column("name")
            for kind, name in STATE["fields"]:
                imgui.table_next_row()
                imgui.table_next_column()
                type_cell(kind)
                imgui.table_next_column()
                imgui.text_colored(name, *LINK)
            imgui.end_table()
        imgui.pop_style_var()


def draw():
    gap, heading_gap = STATE["gap"], STATE["heading_gap"]
    with imgui.begin_child("page", 0, 0, False, imgui.WINDOW_NO_SCROLLBAR):
        imgui.indent(PAGE_INDENT)
        header()
        with spaced(heading_gap + gap):
            imgui.text(STATE["intro"] + " ")
            imgui.same_line(0, 0)
            imgui.text_colored("More...", *LINK)
        with spaced(gap):
            imgui.text("Data Fields")
        fields()
        with spaced(gap):
            imgui.text("Detailed Description")
        with spaced(gap):
            imgui.text_wrapped(STATE["detail"])
        with spaced(gap):
            imgui.text_wrapped(STATE["note"])
        with spaced(1):
            imgui.text("See also:")
        with spaced(heading_gap):
            imgui.indent(LINK_INDENT)
            imgui.text_colored(STATE["see_also"], *LINK)
            imgui.unindent(LINK_INDENT)
        imgui.text("Field Documentation")
