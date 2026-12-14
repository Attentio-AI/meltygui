import meltygui_imgui as imgui

TITLE = "pgmtopbm"          # the manual page: pgmtopbm.1
SIZE = (993, 838)

LEFT = 10                  # heading column, window x
TOP = 10                   # first line, window y
BODY = 98                  # body text column
ITEM = 186                 # text after a bullet
SPACE_Y = 5                # ImGui's vertical gap between items (ITEM_SPACING below)
EXTRA = 11                 # space between blocks, beyond SPACE_Y: change it to loosen a section
SECTION_EXTRA = 15         # space after a section's last block
HEADING_SCALE = 2.0        # headings are the text at twice its size: change it to resize them
PANEL_PAD = 6              # a section panel reaches this far past the heading's left edge
PANEL_COLOR = (0.5, 0.5, 0.6, 0.2)  # faint, so the panel does not count as text in the check
PAGE_COLOR = (1, 1, 1, 1)
TEXT_COLOR = (0, 0, 0, 1)
BULLET_RADIUS = 2.5
CHECK_X = 600              # the bullets checkbox, on the DESCRIPTION heading's row
LINKS = ["SEE ALSO", "DOCUMENT SOURCE"]   # the links at the top of the page
LINKS_GAP = 25             # space from the links to the NAME heading

PARAGRAPH_1 = "This program is part of Netpbm(1)."
PARAGRAPH_3 = ("pgmtopbm never was the simple converter it appeared to be. It was a dithering program. "
               "Unfortunately, it didn't do the dithering properly because it treated the PGM input samples "
               "as if they were directly proportional to light intensity, but they are actually gamma-adjusted.")
PARAGRAPH_4 = "pamditherbw is backward compatible with pgmtopbm except that it"
BULLET_1 = "does the correct gamma adjustments."
BULLET_2 = ("produces PAM output instead of PBM. (Modern Netpbm programs that accept PBM input also accept PAM "
            "input, but if you need actual PBM, you can use pamtopnm with pamditherbw).")
AFTER_BULLETS = ("So use the manual for pamditherbw for pgmtopbm, except ignore anything that says it was added "
                 "after Netpbm Release 10.23 and ignore any options that are not shown in the synopsis above.")
PARAGRAPH_5 = ("Although pgmtopbm is mostly obsolete, the simple threshold method (specified by -threshold) is an "
               "exception. Unlike the other conversion methods, gamma-adjustment is not an issue with simple "
               "thresholding and pgmtopbm can produce PBM output directly. Note that even in this basic mode of "
               "operation pgmtopbm may produce output which is slightly different from what pamditherbw does "
               "because of differences in internal calculation.")
PARAGRAPH_6 = "If you just want to convert a PGM image with maxval 1 to PBM, use pamtopnm(1)."

STATE = {
    "show_bullets": True,
    "options": [
        "[-floyd | -fs | -threshold | -hilbert | -dither8 | -d8 | -cluster3 | -c3 | -cluster4 | -c4 | -cluster8 | -c8]",
        "[-value val]",
        "[-clump size]",
        "[-randomseed integer]",
        "[pgmfile]",
    ],
    "obsolete_note": ("This program is almost entirely obsolete since Netpbm 10.23 (July 2004). "
                      "Use pamditherbw(1) to do what this program used to do."),
}


def heading_height():
    return imgui.get_text_line_height() * HEADING_SCALE


def advance(height, extra):
    """Cursor move after a block: its lines, ImGui's gap, then the extra dummy space and its gap."""
    return height + SPACE_Y + (extra + SPACE_Y if extra else 0)


def block_height(text, width):
    return imgui.calc_text_size(text, wrap_width=width).y


def heading(title, aside=None):
    x, y = imgui.get_cursor_screen_pos()
    if aside:
        imgui.set_cursor_screen_pos((x - LEFT + CHECK_X, y + 3))
        aside()
        imgui.set_cursor_screen_pos((x, y))
    imgui.set_window_font_scale(HEADING_SCALE)
    imgui.text(title)
    imgui.set_window_font_scale(1.0)
    imgui.dummy(0, EXTRA)


def section(title, blocks, aside=None):
    """A heading and its blocks on a faint panel. The panel's height is worked out from the text first."""
    blocks = list(blocks)
    text, x, _, bullet = blocks[-1]
    blocks[-1] = (text, x, SECTION_EXTRA, bullet)
    x0, y0 = imgui.get_cursor_screen_pos()
    width = imgui.get_content_region_available().x
    panel = heading_height() + SPACE_Y + EXTRA + SPACE_Y
    for text, x, extra, _ in blocks:
        panel += advance(block_height(text, width - (x - LEFT)), extra)
    origin_x, origin_y = x0 - LEFT, y0 - TOP
    draw_list = imgui.get_window_draw_list()
    draw_list.add_rect(x0 - PANEL_PAD, y0, origin_x + SIZE[0] - PANEL_PAD, y0 + panel, PANEL_COLOR)
    heading(title, aside)
    for text, x, extra, bullet in blocks:
        imgui.set_cursor_pos_x(x)
        if bullet:
            sx, sy = imgui.get_cursor_screen_pos()
            draw_list.add_circle_filled(sx - (ITEM - BODY) + 3, sy + 6, BULLET_RADIUS, TEXT_COLOR, 8)
        imgui.text_wrapped(text)
        if extra:
            imgui.dummy(0, extra)


def bullets_checkbox():
    _, STATE["show_bullets"] = imgui.checkbox("Bullets", STATE["show_bullets"])


def name_blocks():
    return [("pgmtopbm - convert a PGM image to PBM", BODY, 0, False)]


def synopsis_blocks():
    lines = ["pgmtopbm"] + STATE["options"]
    return [(line, BODY, EXTRA, False) for line in lines]


def description_blocks():
    show = STATE["show_bullets"]
    blocks = [
        (PARAGRAPH_1, BODY, EXTRA, False),
        (STATE["obsolete_note"], BODY, EXTRA, False),
        (PARAGRAPH_3, BODY, EXTRA, False),
        (PARAGRAPH_4, BODY, 0 if show else EXTRA, False),
    ]
    if show:
        blocks += [
            (BULLET_1, ITEM, 0, True),
            (BULLET_2, ITEM, EXTRA, True),
            (AFTER_BULLETS, ITEM, EXTRA, False),
        ]
    blocks += [
        (PARAGRAPH_5, BODY, EXTRA, False),
        (PARAGRAPH_6, BODY, EXTRA, False),
    ]
    return blocks


def draw():
    imgui.set_cursor_pos((LEFT, TOP))
    x0, y0 = imgui.get_cursor_screen_pos()
    draw_list = imgui.get_window_draw_list()
    draw_list.add_rect_filled(x0 - LEFT, y0 - TOP, x0 - LEFT + SIZE[0], y0 - TOP + SIZE[1], PAGE_COLOR)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (4, SPACE_Y))
    imgui.push_style_color(imgui.COLOR_TEXT, *TEXT_COLOR)

    for link in LINKS:
        imgui.text(link)
    imgui.dummy(0, LINKS_GAP)

    section("NAME", name_blocks())
    section("SYNOPSIS", synopsis_blocks())
    section("DESCRIPTION", description_blocks(), aside=bullets_checkbox)

    imgui.pop_style_color()
    imgui.pop_style_var()
