import contextlib

import meltygui_imgui as imgui

TITLE = "Print"
SIZE = (951, 831)

# Gaps are added to the 13 px text line: the row pitch is 13 + gap.
TOP_GAP = 19           # top block of the right column
FIELD_GAP = 19         # the bordered five-field panel
DETAIL_GAPS = (11, 16, 24)
PAD = (4, 4)
LEFT_W, LEFT_H = 244, 601
RIGHT_X = 281          # where the right column starts, from the content start
NOTE_W, NOTE_H = 155, 57
NOTE_TOP = 5           # space above the note box
NOTE_BLANK = 180       # empty space between the note box and the rule under it
FIELDS_H = 157         # four padding plus five rows
DETAIL_INDENT = 60
DETAIL_MARGIN = 12

STATE = {
    "box_open": True,   # shows the note box and the space under it in the left panel
    "left_gap": 15,     # gap between the lines of the left panel
    "intro": "Choose the printer, paper size and copies, then check the pages before sending the job now.",  # wraps when longer
    "rows": [           # the bottom list of the detail panel: one line each
        "Save this layout as the default for all jobs sent from this computer today.",
        "Print a test page on the tray before any job with more than ten copies.",
        "Keep the printer awake during the night so the first job starts quickly.",
        "Print the envelope addresses in the top corner, then the stamps on the right.",
        "Notify the team in the chat when the job has finished printing its last page.",
    ],
}

LEFT_TOP = "Printer and paper set"
NOTE_ROWS = ("Last used settings", "Print preview")
LEFT_ROWS = (
    "Send each job to the office queue",
    "Hold jobs until I release them",
    "Print the cover page first",
    "Use draft quality for drafts",
    "Count pages before a job starts",
    "Use the paper tray that fits",
    "Confirm large print runs",
    "Show the job status now",
    "Use both sides of the paper",
    "Save and close",
)
TOP_ROWS = (
    "Print in colour on A4 paper with normal margins, stapled at the top left corner of each copy.",
    "Scale the pages to fit the paper, and print the header on every page of the document.",
    "Paper size A4",
)
FIELD_ROWS = (
    "Send the job to the second floor printer, which is next to the window in the hall now.",
    "Use the 10 mm margin on each side and keep the header and footer text in place on the page.",
    "Print only the pages that have changes marked with a note in the right margin.",
    "Collate the copies so each set is complete before the next one starts printing on the tray.",
    "Stop printing if the tray runs out of paper and show a message on the screen.",
)
DETAIL_ROWS = (
    (
        "Print the first page of each section on a separate sheet of paper for reviewers.",
        "Use the low ink mode for drafts and turn it off again before the final copies.",
        "Leave a blank page at the end of every chapter so the pages can be bound.",
        "Print the file name and date in the footer of each page of the document now.",
        "Ask me to confirm the paper tray before the job starts printing its pages.",
    ),
    (
        "Hold the job in the queue until a person at the desk checks the first copy.",
        "Scale each page to fit the tray and keep the top margin the same as before.",
        "Print on the reverse side of the paper when it is loaded in the manual tray.",
        "Send a copy of the job log to the shared folder once printing has finished now.",
        "Use the fastest quality setting for drafts and the finest setting for photos.",
    ),
)


@contextlib.contextmanager
def line_gap(gap):
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, gap))
    try:
        yield
    finally:
        imgui.pop_style_var()


@contextlib.contextmanager
def panel(label, width, height, pad=PAD, border=True):
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, pad)
    try:
        with imgui.begin_child(label, width, height, border):
            yield
    finally:
        imgui.pop_style_var()


@contextlib.contextmanager
def indented(width):
    imgui.indent(width)
    try:
        yield
    finally:
        imgui.unindent(width)


def right_text(text):
    room = max(0, imgui.get_content_region_available().x - imgui.calc_text_size(text).x)
    with indented(room):
        imgui.text(text)


def text_rows(texts):
    for text in texts:
        imgui.text(text)


def draw_left():
    with panel("left", LEFT_W, LEFT_H):
        with line_gap(STATE["left_gap"]):
            right_text(LEFT_TOP)
            if STATE["box_open"]:
                imgui.dummy(0, NOTE_TOP)
                room = imgui.get_content_region_available().x - NOTE_W
                with indented(room):
                    with panel("note", NOTE_W, NOTE_H):
                        for text in NOTE_ROWS:
                            right_text(text)
                imgui.dummy(0, NOTE_BLANK)
            with line_gap(4):
                imgui.separator()
            for text in LEFT_ROWS:
                right_text(text)


def draw_right(width, height):
    with panel("right", width, height, pad=(PAD[0], 0), border=False):
        with line_gap(TOP_GAP):
            imgui.text_wrapped(STATE["intro"])
            text_rows(TOP_ROWS)
        imgui.separator()
        imgui.dummy(0, 9)
        with panel("fields", imgui.get_content_region_available().x, FIELDS_H):
            with line_gap(FIELD_GAP):
                text_rows(FIELD_ROWS)
        imgui.dummy(0, 12)
        with indented(DETAIL_INDENT):
            size = imgui.get_content_region_available()
            with panel("detail", size.x - DETAIL_MARGIN, size.y):
                with line_gap(DETAIL_GAPS[0]):
                    text_rows(DETAIL_ROWS[0])
                imgui.separator()
                imgui.dummy(0, 16)
                with line_gap(DETAIL_GAPS[1]):
                    text_rows(DETAIL_ROWS[1])
                imgui.separator()
                imgui.dummy(0, 20)
                imgui.separator()
                with line_gap(DETAIL_GAPS[2]):
                    text_rows(STATE["rows"])


def draw():
    draw_left()
    imgui.same_line(RIGHT_X)
    size = imgui.get_content_region_available()
    draw_right(size.x, size.y)
