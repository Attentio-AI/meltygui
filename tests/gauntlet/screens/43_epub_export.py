import meltygui_imgui as imgui

TITLE = "EPUB Export"           # what the screen is
SIZE = (429, 565)              # the window it is designed for

WINDOW_PAD = (10, 10)          # the footer's Help button sits on the content edge
ITEM_GAP = (8, 6)              # between rows; with SECTION_GAP, 18 px between sections
SECTION_GAP = 6
FIELD_HEIGHT = 34              # controls, rows and footer buttons
FIELD_PAD = (8, 10.5)          # frame padding that makes a control FIELD_HEIGHT tall
HEADER_INDENT = 6
LABEL_INDENT = 18
FIELD_X = 131                  # control column, from the content start
FIELD_W = 272                  # full-width control; ends at the right padding
SIDE_W = 168                   # input beside a Browse button
BROWSE_X = 311
BROWSE_W = 92
FOOTER_W = 85
FOOTER_X = (0, 235, 324)       # Help, OK, Cancel
TEXT_MAX = 256                 # input buffer length

VERSIONS = ["EPUB 2.0", "EPUB 3.0"]
SPLITS = ["Page break", "Chapter", "Heading"]
LAYOUTS = ["Reflowable", "Fixed layout"]

STATE = {
    "general_open": True,      # the three section headers toggle these
    "customize_open": True,
    "metadata_open": True,
    "version": 1,
    "split": 0,
    "layout": 0,
    "cover": "",
    "media": "",
    "metadata": [["Identifier", ""], ["Title", ""], ["Author", ""], ["Language", ""], ["Date", ""]],
}


def header(key, title):
    """Plain heading that toggles its section; returns whether the section is open."""
    imgui.indent(HEADER_INDENT)
    clicked, _ = imgui.selectable(title, False, width=imgui.calc_text_size(title).x)
    imgui.unindent(HEADER_INDENT)
    if clicked:
        STATE[key] = not STATE[key]
    return STATE[key]


def row(text, control):
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, FIELD_PAD)
    imgui.indent(LABEL_INDENT)
    imgui.align_text_to_frame_padding()
    imgui.text(text)
    imgui.unindent(LABEL_INDENT)
    imgui.same_line(position=FIELD_X)
    control()
    imgui.pop_style_var()


def pick(key, items):
    imgui.set_next_item_width(FIELD_W)
    _, STATE[key] = imgui.combo("##" + key, STATE[key], items)


def text_box(key, width=FIELD_W):
    imgui.set_next_item_width(width)
    _, STATE[key] = imgui.input_text("##" + key, STATE[key], TEXT_MAX)


def browse(key):
    text_box(key, SIDE_W)
    imgui.same_line(position=BROWSE_X)
    imgui.button("Browse...", BROWSE_W, FIELD_HEIGHT)


def meta_box(entry):
    imgui.set_next_item_width(FIELD_W)
    _, entry[1] = imgui.input_text("##value", entry[1], TEXT_MAX)


def general_rows():
    row("Version", lambda: pick("version", VERSIONS))
    row("Split method", lambda: pick("split", SPLITS))
    row("Layout method", lambda: pick("layout", LAYOUTS))


def customize_rows():
    row("Cover image", lambda: browse("cover"))
    row("Media directory", lambda: browse("media"))


def metadata_rows():
    for i, entry in enumerate(STATE["metadata"]):
        imgui.push_id(str(i))
        row(entry[0], lambda: meta_box(entry))
        imgui.pop_id()


def section(key, title, rows):
    if header(key, title):
        rows()
    imgui.dummy(0, SECTION_GAP)


def footer():
    imgui.button("Help", FOOTER_W, FIELD_HEIGHT)
    imgui.same_line(position=FOOTER_X[1])
    imgui.button("OK", FOOTER_W, FIELD_HEIGHT)
    imgui.same_line(position=FOOTER_X[2])
    imgui.button("Cancel", FOOTER_W, FIELD_HEIGHT)


def draw():
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, WINDOW_PAD)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, ITEM_GAP)
    section("general_open", "General", general_rows)
    section("customize_open", "Customize", customize_rows)
    section("metadata_open", "Metadata", metadata_rows)
    footer()
    imgui.pop_style_var()
    imgui.pop_style_var()
