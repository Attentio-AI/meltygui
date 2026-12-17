import meltygui_imgui as imgui

TITLE = "sdiff(1)"           # the manual page this screen shows
SIZE = (747, 1156)

PAGE = (1.0, 1.0, 1.0, 1.0)  # paper, painted over the window background
INK = (0.0, 0.0, 0.0, 1.0)
MARGIN = (10, 10)           # where the page starts
BODY_X = 98                 # body text and option tags
DESC_X = 186                # option descriptions, on the same row when the tag is short
TAG_INLINE_W = 60           # a tag narrower than this puts its description on its row
LINE = 18                   # a text row with its spacing
ITEM_SPACE = 5              # vertical item spacing, so one text line advances by LINE
HEAD_SCALE = 2.0            # section headings are twice the body size
GAP_HEAD = 11               # heading to its body
GAP_PARA = 11               # between paragraphs
GAP_SECTION = 15            # last line of a body to the next heading

# STATE: the opening fraction of each section, 0 closed, 1 open, between is mid-slide.
STATE = {"name": 1.0, "synopsis": 1.0, "description": 1.0, "author": 1.0}

OPTIONS = [
    (("-o", ", ", "--output", "=", "FILE"), "operate interactively, sending output to FILE"),
    (("-i", ", ", "--ignore-case"), "consider upper- and lower-case to be the same"),
    (("-E", ", ", "--ignore-tab-expansion"), "ignore changes due to tab expansion"),
    (("-Z", ", ", "--ignore-trailing-space"), "ignore white space at line end"),
    (("-b", ", ", "--ignore-space-change"), "ignore changes in the amount of white space"),
    (("-W", ", ", "--ignore-all-space"), "ignore all white space"),
    (("-B", ", ", "--ignore-blank-lines"), "ignore changes whose lines are all blank"),
    (("-I", ", ", "--ignore-matching-lines", "=", "RE"), "ignore changes all whose lines match RE"),
    (("--strip-trailing-cr",), "strip trailing carriage return on input"),
    (("-a", ", ", "--text"), "treat all files as text"),
    (("-w", ", ", "--width", "=", "NUM"), "output at most NUM (default 130) print columns"),
    (("-l", ", ", "--left-column"), "output only the left column of common lines"),
    (("-s", ", ", "--suppress-common-lines"), "do not output common lines"),
    (("-t", ", ", "--expand-tabs"), "expand tabs to spaces in output"),
    (("--tabsize", "=", "NUM"), "tab stops at every NUM (default 8) print columns"),
    (("-d", ", ", "--minimal"), "try hard to find a smaller set of changes"),
    (("-H", ", ", "--speed-large-files"), "assume large files, many scattered small changes"),
    (("--diff-program", "=", "PROGRAM"), "use PROGRAM to compare files"),
    (("--help",), "display this help and exit"),
    (("-v", ", ", "--version"), "output version information and exit"),
]

# Each block is one row or paragraph of a section body. ("gap", h) is empty room of h px.
DESCRIPTION = [
    ("para", "Side-by-side merge of differences between FILE1 and FILE2."),
    ("gap", GAP_PARA),
    ("para", "Mandatory arguments to long options are mandatory for short options too."),
    *[("option", tag, desc) for tag, desc in OPTIONS],
    ("gap", GAP_PARA),
    ("para", "If a FILE is '-', read standard input. Exit status is 0 if inputs are the same, "
             "1 if different, 2 if trouble."),
]

# (heading, STATE key or None, body)
SECTIONS = [
    ("NAME", "name", [("para", "sdiff - side-by-side merge of file differences")]),
    ("SYNOPSIS", "synopsis", [("runs", ("sdiff", " [OPTION]...", " FILE1 FILE2"))]),
    ("DESCRIPTION", "description", DESCRIPTION),
    ("AUTHOR", "author", [("para", "Written by Thomas Lord.")]),
    ("REPORTING BUGS", None, []),
]


def line_height():
    return imgui.get_text_line_height()


def wrapped_height(text, width):
    return imgui.calc_text_size(text, False, width).y


def is_inline(tag):
    return imgui.calc_text_size("".join(tag)).x < TAG_INLINE_W


def advance(block, right):
    """Vertical room a block takes, the same as drawing it does."""
    kind = block[0]
    if kind == "gap":
        return block[1] + ITEM_SPACE
    if kind == "para":
        return wrapped_height(block[1], right - BODY_X) + ITEM_SPACE
    if kind == "runs":
        return LINE
    tag, desc = block[1], block[2]
    if is_inline(tag):
        return LINE
    return LINE + wrapped_height(desc, right - DESC_X) + ITEM_SPACE


def runs(pieces):
    for i, piece in enumerate(pieces):
        if i:
            imgui.same_line(0, 0)
        imgui.text(piece)


def draw_block(block, right):
    kind = block[0]
    if kind == "gap":
        imgui.dummy(0, block[1])
    elif kind == "para":
        imgui.set_cursor_pos_x(BODY_X)
        imgui.push_text_wrap_pos(right)
        imgui.text_wrapped(block[1])
        imgui.pop_text_wrap_pos()
    elif kind == "runs":
        imgui.set_cursor_pos_x(BODY_X)
        runs(block[1])
    else:
        tag, desc = block[1], block[2]
        imgui.set_cursor_pos_x(BODY_X)
        runs(tag)
        if is_inline(tag):
            imgui.same_line(DESC_X, 0)
            imgui.text(desc)
        else:
            imgui.set_cursor_pos_x(DESC_X)
            imgui.push_text_wrap_pos(right)
            imgui.text_wrapped(desc)
            imgui.pop_text_wrap_pos()


def heading(title, key):
    """A big title that also toggles its section when clicked."""
    x, y = imgui.get_cursor_screen_pos()
    imgui.set_window_font_scale(HEAD_SCALE)
    size = imgui.calc_text_size(title)
    clicked = imgui.invisible_button(title, size.x, size.y) and key is not None
    imgui.set_cursor_screen_pos((x, y))
    imgui.text(title)
    imgui.set_window_font_scale(1.0)
    if clicked:
        STATE[key] = 0.0 if STATE[key] > 0 else 1.0


def section(key, body, right):
    """Reserve the opening fraction of the body; the full body is drawn and clipped to that room."""
    blocks = [("gap", GAP_HEAD), *body, ("gap", GAP_SECTION)]
    full = sum(advance(block, right) for block in blocks)
    frac = min(1.0, max(0.0, STATE[key]))
    x, top = imgui.get_cursor_screen_pos()
    if frac > 0:
        clip = imgui.get_window_draw_list()
        clip.push_clip_rect(0, top, SIZE[0], top + full * frac, True)
        for block in blocks:
            draw_block(block, right)
        clip.pop_clip_rect()
    imgui.set_cursor_screen_pos((x, top + full * frac))


def draw():
    imgui.get_window_draw_list().add_rect_filled(0, 0, SIZE[0], SIZE[1], PAGE)
    imgui.push_style_color(imgui.COLOR_TEXT, *INK)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, ITEM_SPACE))
    imgui.set_cursor_pos(MARGIN)
    right = imgui.get_cursor_screen_pos().x + imgui.get_content_region_available().x
    for title, key, body in SECTIONS:
        heading(title, key)
        if key is not None:
            section(key, body, right)
    imgui.pop_style_var()
    imgui.pop_style_color()
