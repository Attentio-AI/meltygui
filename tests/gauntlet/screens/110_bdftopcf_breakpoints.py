import meltygui_imgui as imgui

TITLE = "bdftopcf"            # the manual page, bdftopcf(1)
SIZE = (994, 745)

PAGE_PAD = (2, 2)             # with the window's 8 px, page text starts at x 10, y 10
BODY_INDENT = 88              # body text starts at x 98
OPTION_INDENT = 84            # option table starts at x 94, its cells pad 4 px
OPTION_NAME_WIDTH = 98        # option names; descriptions start at x 196
OPTION_CELL_PAD = (4, 5)      # two 13 px lines plus 5 px each side make a 36 px row
WIDE_FROM = 800               # links stack down the page from this width up
NARROW_BELOW = 600            # below this the links fold into a More button and options become cards
CARD_PAD = 8                  # inside each option card
CARD_GAP = 8                  # between option cards
CARD_BORDER = 2               # the card border, both sides
ITEM_SPACING = 4              # ImGui's default vertical item spacing
LINK_GAP = 14                 # between links in a row
HEADING_SCALE = 2.0           # section headings are twice the body size
LINKS_GAP = 29                # space under the top links
SECTION_GAP = 13              # space between blocks (4 px item spacing each side makes 21)
OPTIONS_GAP = 24              # space between the OPTIONS heading and its table
LINK_COLOR = (0.05, 0.2, 0.85, 1.0)

LINKS = ["OPTIONS", "SEE ALSO", "AUTHOR"]
SYNOPSIS = "bdftopcf [ -pn ] [ -un ] [ -m ] [ -l ] [ -M ] [ -L ] [ -t ] [ -i ] [ -o outputfile ] fontfile.bdf"
NAME = "bdftopcf - convert X font from Bitmap Distribution Format to Portable Compiled Format"
DESCRIPTION = (
    "bdftopcf is a font compiler for the X server and font server. Fonts in Portable Compiled Format can be read "
    "by any architecture, although the file is structured to allow one particular architecture to read them "
    "directly without reformatting. This allows fast reading on the appropriate machine, but the files are still "
    "portable (but read more slowly) on other machines."
)

STATE = {
    "width": 978,             # width of the main region; the layout changes at WIDE_FROM and NARROW_BELOW
    "links_shown": True,      # the three links at the top
    "more_open": False,       # narrow only: the More button has shown the links
    "description": DESCRIPTION,
    "options": [              # [option, text] rows; a list of any length
        ["-pn", 'Sets the font glyph padding. Each glyph in the font will have each scanline padded in to a multiple of n bytes, where n is 1, 2, 4 or 8.'],
        ["-un", 'Sets the font scanline unit. When the font bit order is different from the font byte order, the scanline unit n describes what unit of data (in bytes) are to be swapped; the unit i can be 1, 2 or 4 bytes.'],
        ["-m", 'Sets the font bit order to MSB (most significant bit) first. Bits for each glyph will be placed in this order; i.e., the left most bit on the screen will be in the highest valued bit in each unit.'],
        ["-l", 'Sets the font bit order to LSB (least significant bit) first. The left most bit on the screen will be in the lowest valued bit in each unit.'],
        ["-M", 'Sets the font byte order to MSB first. All multi-byte data in the file (metrics, bitmaps and everything else) will be written most significant byte first.'],
        ["-L", 'Sets the font byte order to LSB first. All multi-byte data in the file (metrics, bitmaps and everything else) will be written least significant byte first.'],
        ["-t", 'When this option is specified, bdftopcf will convert fonts into "terminal" fonts when possible. A terminal font has each glyph image padded to the same size; the X server can usually render these types of fonts more quickly.'],
        ["-i", 'This option inhibits the normal computation of ink metrics. When a font has glyph images which do not fill the bitmap image (i.e., the "on" pixels don\'t extend to the edges of the metrics) bdftopcf computes the actual ink metrics and places them in the .pcf file; the -t option inhibits this behaviour.'],
    ],
}

# The width of the main region picks the layout: wide, medium (below WIDE_FROM) or narrow (below NARROW_BELOW).
BREAKS = ("width",)


def gap(height):
    imgui.dummy(0, height)


def heading(text, below=SECTION_GAP):
    imgui.set_window_font_scale(HEADING_SCALE)
    imgui.text(text)
    imgui.set_window_font_scale(1.0)
    gap(below)


def flow(text):
    # Words sit side by side; a word that no longer fits the region starts the next line.
    start = imgui.get_cursor_pos_x()
    right = start + imgui.get_content_region_available().x
    space = imgui.calc_text_size(" ").x
    x = start
    for i, word in enumerate(text.split()):
        w = imgui.calc_text_size(word).x
        if i and x + space + w <= right:
            imgui.same_line(0, space)
            x += space + w
        else:
            x = start + w
        imgui.text(word)


def body(text, words=False):
    imgui.indent(BODY_INDENT)
    if words:
        flow(text)
    else:
        imgui.text_wrapped(text)
    imgui.unindent(BODY_INDENT)
    gap(SECTION_GAP)


def link_labels(row):
    for i, name in enumerate(LINKS):
        if row and i:
            imgui.same_line(0, LINK_GAP)
        imgui.text_colored(name, *LINK_COLOR)


def links(width):
    if not STATE["links_shown"]:
        return
    if width >= WIDE_FROM:
        link_labels(row=False)
    elif width >= NARROW_BELOW:
        link_labels(row=True)
    else:
        if imgui.button("More"):
            STATE["more_open"] = not STATE["more_open"]
        if STATE["more_open"]:
            link_labels(row=False)
    gap(LINKS_GAP)


def card(index, name, text):
    # A bordered child sized from its text, so the border always fits what it holds.
    width = imgui.get_content_region_available().x
    inner = width - 2 * CARD_PAD - CARD_BORDER
    text_height = imgui.calc_text_size(text, wrap_width=inner).y
    height = 2 * CARD_PAD + CARD_BORDER + imgui.get_text_line_height() + ITEM_SPACING + text_height
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (CARD_PAD, CARD_PAD))
    with imgui.begin_child(f"option{index}", width, height, True):
        imgui.text(name)
        imgui.text_wrapped(text)
    imgui.pop_style_var()
    gap(CARD_GAP)


def options(rows, narrow):
    if not rows:
        return
    gap(OPTIONS_GAP)
    if narrow:
        for index, (name, text) in enumerate(rows):
            card(index, name, text)
        return
    imgui.indent(OPTION_INDENT)
    imgui.push_style_var(imgui.STYLE_CELL_PADDING, OPTION_CELL_PAD)
    if imgui.begin_table("options", 2, imgui.TABLE_NONE):
        imgui.table_setup_column("name", imgui.TABLE_COLUMN_WIDTH_FIXED, OPTION_NAME_WIDTH)
        imgui.table_setup_column("text", imgui.TABLE_COLUMN_WIDTH_STRETCH)
        for name, text in rows:
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.text(name)
            imgui.table_next_column()
            imgui.text_wrapped(text)
        imgui.end_table()
    imgui.pop_style_var()
    imgui.unindent(OPTION_INDENT)


def draw():
    width = min(STATE["width"], imgui.get_content_region_available().x)
    narrow = width < NARROW_BELOW
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, PAGE_PAD)
    with imgui.begin_child("page", width, 0):
        links(width)
        heading("NAME")
        body(NAME)
        heading("SYNOPSIS")
        body(SYNOPSIS, words=True)
        heading("DESCRIPTION")
        body(STATE["description"])
        heading("OPTIONS", below=0)
        options(STATE["options"], narrow)
    imgui.pop_style_var()
