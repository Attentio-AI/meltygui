import meltygui_imgui as imgui

TITLE = "Gentium - Documentation"
SIZE = (1060, 566)

TOP = 10                 # first line below the window's top edge
LEFT = 10                # text left edge
RIGHT_MARGIN = 10        # room kept at the window's right edge, where paragraphs wrap
LINE = 22.3              # line pitch of the body text
BULLET_X = 38            # bullet centre, and BULLET_DY below the row top
BULLET_DY = 8
BULLET_RADIUS = 2.5
LIST_LEFT = 50           # bullet rows start here
TITLE_SCALE = 2.75       # heading font scale, the default font is 13 px
TITLE_HEIGHT = 45
TITLE_GAP = 22           # heading bottom to the first paragraph
FOOTER_GAP = 32          # before the last paragraph

PAGE = (1, 1, 1, 1)
INK = (0, 0, 0, 1)
LINK = (0.04, 0.58, 0.85, 1)

INTRO = ("Thank you for your interest in the Gentium fonts. This project is intended to provide a free and open font "
         "family for all current languages and writing systems that use Latin, Cyrillic, and Greek scripts. It supports "
         "almost the complete range of Unicode characters for these scripts, including a comprehensive range of "
         "diacritics and a large set of symbols useful for linguistics and literacy work. Smart font routines "
         "automatically adjust the position of diacritics to support and optimize arbitrary base+diacritic combinations.")

CONTENTS = [
    ("About", "Information about this project and SIL International"),
    ("Resources", "Help with installation and use"),
    ("FAQ", "Common questions and answers"),
    ("Design", "History and background of the design"),
    ("Character set support", "Details of Unicode characters that are supported"),
    ("Font features", "Using smart font features"),
    ("Support", "How to get additional support"),
    ("Developer information", "How to modify and build the fonts"),
    ("Versions", "Sources for alternate versions"),
    ("Version history", "Complete version history"),
]

# STATE: what changes at run time. show_contents hides the bullet list, para_gap sets the space between blocks,
# intro and CONTENTS can be edited in place (a longer intro wraps onto more lines, a shorter list has fewer rows).
STATE = {
    "show_contents": True,
    "para_gap": 16,
    "intro": INTRO,
    "contents": [list(item) for item in CONTENTS],
}


def tokens(runs):
    """Words of the styled runs, each with whether a space comes before it."""
    out, space = [], False
    for text, color in runs:
        for i, part in enumerate(text.split(' ')):
            space = space or i > 0
            if part:
                out.append((part, color, space))
                space = False
    return out


def flow(pen, runs, left, y, right):
    """Paint styled runs word by word from (left, y), wrapping at right. Returns the y below the last line."""
    x, space_width = left, imgui.calc_text_size(' ').x
    for word, color, space in tokens(runs):
        width = imgui.calc_text_size(word).x
        gap = space_width if space and x > left else 0
        if x > left and x + gap + width > right:
            x, y, gap = left, y + LINE, 0
        pen.add_text(x + gap, y, color, word)
        x += gap + width
    return y + LINE


def reserve(name, left, y, width, height):
    """Takes the room of a painted block in the layout and returns whether it was clicked."""
    imgui.set_cursor_screen_pos((left, y))
    return imgui.invisible_button(name, width, height)


def paragraph(pen, name, runs, left, y, right):
    bottom = flow(pen, runs, left, y, right)
    reserve(name, left, y, right - left, bottom - y)
    return bottom


def draw():
    pen = imgui.get_window_draw_list()
    ox, oy = imgui.get_window_position()
    left, right = ox + LEFT, ox + imgui.get_window_width() - RIGHT_MARGIN
    pen.add_rect_filled(ox, oy, ox + imgui.get_window_width(), oy + imgui.get_window_height(), PAGE)

    top = oy + TOP
    imgui.set_window_font_scale(TITLE_SCALE)
    pen.add_text(left, top, INK, TITLE)
    imgui.set_window_font_scale(1.0)
    if reserve("title", left, top, right - left, TITLE_HEIGHT):
        STATE["show_contents"] = not STATE["show_contents"]

    gap = STATE["para_gap"]
    y = paragraph(pen, "intro", [(STATE["intro"], INK)], left, top + TITLE_HEIGHT + TITLE_GAP, right) + gap
    y = paragraph(pen, "docs", [
        ("This documentation is a set of HTML pages that can be viewed in any modern web browser. PDF versions of "
         "these pages are also provided. This content, plus download links and a contact form, are available from the ", INK),
        ("Gentium site", LINK),
        (".", INK),
    ], left, y, right) + gap

    if STATE["show_contents"] and STATE["contents"]:
        for i, (name, text) in enumerate(STATE["contents"]):
            pen.add_circle_filled(ox + BULLET_X, y + BULLET_DY, BULLET_RADIUS, INK)
            y = paragraph(pen, f"item{i}", [(name, LINK), (" - " + text, INK)], ox + LIST_LEFT, y, right)
        y += gap

    y = paragraph(pen, "files", [
        ("Additional information is also provided in other project files: ", INK),
        ("README.txt", LINK), (", ", INK),
        ("OFL.txt", LINK), (", ", INK),
        ("OFL-FAQ.txt", LINK), (", and ", INK),
        ("FONTLOG.txt", LINK), (".", INK),
    ], left, y, right) + FOOTER_GAP
    paragraph(pen, "guide", [
        ("This guide is from the ", INK),
        ("Gentium project", LINK),
        (" version 6.200 and is copyright © 2003-2023 SIL International.", INK),
    ], left, y, right)
