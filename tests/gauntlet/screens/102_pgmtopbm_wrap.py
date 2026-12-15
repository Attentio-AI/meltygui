import meltygui_imgui as imgui

TITLE = "pgmtopbm"          # the manual page: pgmtopbm.1
SIZE = (1400, 920)         # the window; the page is a child window of STATE["width"] inside it

LEFT = 10                  # the page's place in the window
TOP = 10
PAGE_PAD = 6               # heading column in from the page's left edge; a section panel reaches this far out
SCROLL_GUTTER = 14         # kept clear at the right for the scroll bar: text wraps before it, scrolling or not
HEAD_X = PAGE_PAD          # heading column
BODY_X = PAGE_PAD + 88     # body text column
ITEM_X = PAGE_PAD + 176    # text after a bullet
SPACE_Y = 5                # ImGui's vertical gap between items (ITEM_SPACING below)
EXTRA = 11                 # space between blocks, beyond SPACE_Y: change it to loosen a section
SECTION_EXTRA = 15         # space after a section's last block
HEADING_SCALE = 2.0        # headings are the body text at twice its size: change it to resize them
PANEL_COLOR = (0.5, 0.5, 0.6, 0.2)  # faint, so the panel does not count as text in the check
PAGE_COLOR = (1, 1, 1, 1)
TEXT_COLOR = (0, 0, 0, 1)
BULLET_RADIUS = 2.5
LINKS = ["SEE ALSO", "DOCUMENT SOURCE"]   # the links at the top of the page
LINKS_GAP = 25             # space from the links to the NAME heading

STATE = {
    "width": 960,          # the page's width in pixels: text wraps inside it, so narrower means more lines
    "text_scale": 1.0,     # the body text size: headings and line heights follow it
    "show_bullets": True,
    "name": "pgmtopbm - convert a PGM image to PBM",
    "options": [
        "[-floyd | -fs | -threshold | -hilbert | -dither8 | -d8 | -cluster3 | -c3 | -cluster4 | -c4 | -cluster8 | -c8]",
        "[-value val]",
        "[-clump size]",
        "[-randomseed integer]",
        "[pgmfile]",
    ],
    "part_of": "This program is part of Netpbm(1).",
    "obsolete_note": ("This program is almost entirely obsolete since Netpbm 10.23 (July 2004). "
                      "Use pamditherbw(1) to do what this program used to do."),
    "dither_note": ("pgmtopbm never was the simple converter it appeared to be. It was a dithering program. "
                    "Unfortunately, it didn't do the dithering properly because it treated the PGM input samples "
                    "as if they were directly proportional to light intensity, but they are actually gamma-adjusted."),
    "backward_note": "pamditherbw is backward compatible with pgmtopbm except that it",
    "bullets": [
        "does the correct gamma adjustments.",
        ("produces PAM output instead of PBM. (Modern Netpbm programs that accept PBM input also accept PAM "
         "input, but if you need actual PBM, you can use pamtopnm with pamditherbw)."),
    ],
    "after_bullets": ("So use the manual for pamditherbw for pgmtopbm, except ignore anything that says it was added "
                      "after Netpbm Release 10.23 and ignore any options that are not shown in the synopsis above."),
    "threshold_note": ("Although pgmtopbm is mostly obsolete, the simple threshold method (specified by -threshold) is an "
                       "exception. Unlike the other conversion methods, gamma-adjustment is not an issue with simple "
                       "thresholding and pgmtopbm can produce PBM output directly. Note that even in this basic mode of "
                       "operation pgmtopbm may produce output which is slightly different from what pamditherbw does "
                       "because of differences in internal calculation."),
    "maxval_note": "If you just want to convert a PGM image with maxval 1 to PBM, use pamtopnm(1).",
}

# Where the layout changes abruptly: a word wraps onto a new line, at some width and at some text size.
BREAKS = ("width", "text_scale")


def right_edge():
    """Where text wraps, in page coordinates: the page's width less the scroll bar gutter."""
    return STATE["width"] - SCROLL_GUTTER


def heading_height():
    return imgui.get_text_line_height() * HEADING_SCALE


def advance(height, extra):
    """Cursor move after a block: its lines, ImGui's gap, then the extra dummy space and its gap."""
    return height + SPACE_Y + (extra + SPACE_Y if extra else 0)


def block_height(text, x):
    return imgui.calc_text_size(text, wrap_width=right_edge() - x).y


def heading(title, aside=None):
    x, y = imgui.get_cursor_pos()
    if aside:
        aside()
        imgui.set_cursor_pos((x, y))
    imgui.set_window_font_scale(STATE["text_scale"] * HEADING_SCALE)
    imgui.text(title)
    imgui.set_window_font_scale(STATE["text_scale"])
    imgui.dummy(0, EXTRA)


def section(title, blocks, aside=None):
    """A heading and its blocks on a faint panel. The panel's height is worked out from the wrapped text first."""
    blocks = list(blocks)
    text, x, _, bullet = blocks[-1]
    blocks[-1] = (text, x, SECTION_EXTRA, bullet)
    imgui.set_cursor_pos_x(HEAD_X)
    x0, y0 = imgui.get_cursor_screen_pos()
    panel = heading_height() + SPACE_Y + EXTRA + SPACE_Y
    for text, x, extra, _ in blocks:
        panel += advance(block_height(text, x), extra)
    draw_list = imgui.get_window_draw_list()
    page_x = x0 - PAGE_PAD
    draw_list.add_rect(page_x, y0, page_x + right_edge() + PAGE_PAD, y0 + panel, PANEL_COLOR)
    heading(title, aside)
    for text, x, extra, bullet in blocks:
        imgui.set_cursor_pos_x(x)
        if bullet:
            sx, sy = imgui.get_cursor_screen_pos()
            draw_list.add_circle_filled(sx - (ITEM_X - BODY_X) + 3, sy + 6, BULLET_RADIUS, TEXT_COLOR, 8)
        imgui.text_wrapped(text)
        if extra:
            imgui.dummy(0, extra)


def bullets_checkbox():
    """The DESCRIPTION heading row's checkbox, right-aligned to the text edge so it follows the width."""
    width = imgui.get_frame_height() + imgui.get_style().item_inner_spacing.x + imgui.calc_text_size("Bullets").x
    x, y = imgui.get_cursor_pos()
    imgui.set_cursor_pos((right_edge() - width, y + 3))
    _, STATE["show_bullets"] = imgui.checkbox("Bullets", STATE["show_bullets"])


def name_blocks():
    return [(STATE["name"], BODY_X, 0, False)]


def synopsis_blocks():
    lines = ["pgmtopbm"] + STATE["options"]
    return [(line, BODY_X, EXTRA, False) for line in lines]


def description_blocks():
    show = STATE["show_bullets"]
    bullets = STATE["bullets"]
    blocks = [
        (STATE["part_of"], BODY_X, EXTRA, False),
        (STATE["obsolete_note"], BODY_X, EXTRA, False),
        (STATE["dither_note"], BODY_X, EXTRA, False),
        (STATE["backward_note"], BODY_X, 0 if show else EXTRA, False),
    ]
    if show:
        blocks += [(text, ITEM_X, EXTRA if i == len(bullets) - 1 else 0, True) for i, text in enumerate(bullets)]
        blocks += [(STATE["after_bullets"], ITEM_X, EXTRA, False)]
    blocks += [
        (STATE["threshold_note"], BODY_X, EXTRA, False),
        (STATE["maxval_note"], BODY_X, EXTRA, False),
    ]
    return blocks


def draw():
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (4, SPACE_Y))
    imgui.push_style_color(imgui.COLOR_CHILD_BACKGROUND, *PAGE_COLOR)
    imgui.push_style_color(imgui.COLOR_TEXT, *TEXT_COLOR)
    imgui.set_cursor_pos((LEFT, TOP))

    with imgui.begin_child("page", STATE["width"], SIZE[1] - 2 * TOP, False):
        imgui.set_window_font_scale(STATE["text_scale"])
        imgui.push_text_wrap_pos(right_edge())
        imgui.set_cursor_pos_x(HEAD_X)
        for link in LINKS:
            imgui.text(link)
        imgui.dummy(0, LINKS_GAP)

        section("NAME", name_blocks())
        section("SYNOPSIS", synopsis_blocks())
        section("DESCRIPTION", description_blocks(), aside=bullets_checkbox)

        imgui.pop_text_wrap_pos()
        imgui.set_window_font_scale(1.0)

    imgui.pop_style_color()
    imgui.pop_style_color()
    imgui.pop_style_var()
    imgui.pop_style_var()
