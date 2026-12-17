import meltygui_imgui as imgui

TITLE = "ppmwheel(1) manual page"
SIZE = (930, 1270)

MARGIN = 10              # window padding: the page's left and top edge
INDENT = 88              # body text under a heading (STATE["indent"] overrides it)
TEXT_INDENT = 88         # text after a bullet, and option descriptions, past the body indent
BULLET_W = 6             # width of the bullet dot's slot before its text
PARA_WRAP = 500          # wrap width of body paragraphs, in pixels
PPMCIRC_WRAP = 540       # the one paragraph that runs wider
HEAD_SCALE = 2.0         # headings are the body font at twice its size
RULE_GAP = 25            # space above the first heading, under the links
HEAD_ABOVE = 15          # space above a heading
HEAD_GAP = 11            # space below a heading, before its body
BLANK = 11               # space between two paragraphs (one blank line)
ITEM_SPACING = (8, 5)    # a line follows the one above after 5 pixels
PANEL_PAD = 4            # grey outline padding around each group
PANEL = (0.55, 0.57, 0.60, 1.0)
INK = (0.92, 0.92, 0.92, 1.0)   # heading and bullet colour, painted by hand
LINK = (0.40, 0.60, 1.00, 1.0)

# Runs are (text, style): "" plain, "b" bold, "i" italic, "l" link (drawn blue).
SYNOPSIS = [("ppmwheel", "b"), (" ", ""), ("diameter", "i"), (" [{-", ""), ("huevalue", "b"), (" | -", ""),
            ("huesaturation", "b"), ("}] [-", ""), ("maxval=", "b"), ("N", "i"), ("]", "")]

STATE = {
    "arguments_open": True,   # click the ARGUMENTS heading to fold its two paragraphs
    "indent": INDENT,         # body indent, from the margin
    "lead": "The color wheel is based on the HSV color model. Hues are distributed angularly around the "
            "circle and the values and saturations are distributed radially.",
    "options": [
        {"name": [("-huevalue", "b")],
         "lines": ["This selects a hue-value color wheel.",
                   "This option was new in Netpbm 10.86 (March 2019)."]},
        {"name": [("-huesaturation", "b")],
         "lines": ["This selects a hue-saturation color wheel.",
                   "This option was new in Netpbm 10.86 (March 2019)."]},
        {"name": [("-maxval=", "b"), ("N", "i")],
         "lines": ["This selects the maxval for the image. The default is 255."]},
    ],
}


def runs(parts):
    """Inline runs on one line; a run that does not fit starts the next line."""
    limit = imgui.get_content_region_available_width()
    used = 0.0
    for i, (text, style) in enumerate(parts):
        width = imgui.calc_text_size(text).x
        if i and used + width <= limit:
            imgui.same_line(0, 0)
            used += width
        else:
            used = width
        if style == "l":
            imgui.text_colored(text, *LINK)
        else:
            imgui.text(text)


def para(text, wrap=PARA_WRAP):
    """Wrapped prose; wrap=None fills the width the region has left."""
    if wrap is None:
        wrap = imgui.get_content_region_available_width()
    imgui.push_text_wrap_pos(imgui.get_cursor_screen_pos().x + wrap)
    imgui.text_wrapped(text)
    imgui.pop_text_wrap_pos()


def bullet(parts):
    """A dot in the body column, then the runs at TEXT_INDENT past it."""
    low = imgui.get_cursor_screen_pos()
    imgui.dummy(BULLET_W, imgui.get_text_line_height())
    imgui.get_window_draw_list().add_circle_filled(low.x + 3, low.y + 7, 2, INK, 8)
    imgui.same_line(TEXT_INDENT, 0)
    runs(parts)


def blank():
    imgui.dummy(0, BLANK)


def boxed(draw_body, *args):
    """Runs the body as a group, then paints its grey outline behind it on channel 0."""
    dl = imgui.get_window_draw_list()
    with imgui.begin_group():
        draw_body(*args)
    low, high = imgui.get_item_rect_min(), imgui.get_item_rect_max()
    dl.channels_set_current(0)
    dl.add_rect(low.x - PANEL_PAD, low.y - PANEL_PAD, high.x + PANEL_PAD, high.y + PANEL_PAD, PANEL)
    dl.channels_set_current(1)


def heading(text, above=HEAD_ABOVE):
    """Big heading at the margin, painted over a button so it can be clicked; returns True on click."""
    imgui.dummy(0, above)
    imgui.set_window_font_scale(HEAD_SCALE)
    size = imgui.calc_text_size(text)
    clicked = imgui.invisible_button(text, size.x, size.y)
    low = imgui.get_item_rect_min()
    imgui.get_window_draw_list().add_text(low.x, low.y, INK, text)
    imgui.set_window_font_scale(1.0)
    imgui.dummy(0, HEAD_GAP)
    return clicked


def bullet_block(head, texts):
    boxed(bullet, head)
    imgui.indent(TEXT_INDENT)
    for text in texts:
        blank()
        boxed(para, text)
    imgui.unindent(TEXT_INDENT)


def option(entry):
    boxed(runs, entry["name"])
    imgui.indent(TEXT_INDENT)
    for line in entry["lines"]:
        blank()
        boxed(para, line)
    imgui.unindent(TEXT_INDENT)


def draw():
    dl = imgui.get_window_draw_list()
    dl.channels_split(2)
    dl.channels_set_current(1)
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (MARGIN, MARGIN))
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, ITEM_SPACING)
    ind = STATE["indent"]

    runs([("DOCUMENT SOURCE", "l")])

    heading("NAME", RULE_GAP)
    imgui.indent(ind)
    runs([("ppmwheel - make a PPM image of a color wheel", "")])
    imgui.unindent(ind)

    heading("SYNOPSIS")
    imgui.indent(ind)
    boxed(runs, SYNOPSIS)
    imgui.unindent(ind)

    heading("DESCRIPTION")
    imgui.indent(ind)
    boxed(runs, [("This program is part of ", ""), ("Netpbm", "b"), ("(1).", "")])
    blank()
    boxed(para, "ppmwheel produces a PPM image of a color wheel of the specified diameter inside a white "
                "square just large enough to hold it.", None)
    blank()
    boxed(para, STATE["lead"])
    blank()
    boxed(runs, [("You can generate three kinds of color wheel:", "")])
    bullet_block([("Hue-value: Select this with a ", ""), ("-huevalue", "b"), (" option.", "")], [
        "The saturation is 100% everywhere. The value goes from zero to 100% linearly, from the center "
        "of the wheel to the edge. So the center is black.",
        "Hence, the image consists of all of the secondary colors based on the red, green, and blue "
        "primary colors. A secondary color is one that is composed of light of at most two of the three "
        "primary colors.",
    ])
    blank()
    bullet_block([("Hue-saturation: Select this with a ", ""), ("-huesaturation", "b"), (" option.", "")], [
        "The value is 100% everywhere. The saturation goes from zero to 100% linearly, from the center of "
        "the wheel to the edge. So the center is white.",
    ])
    blank()
    boxed(bullet, [("Ppmcirc: Select this by not specifying any other wheel type option.", "")])
    imgui.indent(TEXT_INDENT)
    blank()
    boxed(para, "The saturation is 100% everywhere. The value is a strange function of the distance from "
                "the center, increasing as the square root of the distance until halfway out, then decreasing "
                "as the 8th root of the distance the rest of the way. We don’t know what the point of this "
                "is, but it is what the program Ppmcirc by Peter Kirchgessner in 1995 does, and was the only "
                "option in ppmwheel from its inception in 2003 to 2019.", PPMCIRC_WRAP)
    imgui.unindent(TEXT_INDENT)
    imgui.unindent(ind)

    if heading("ARGUMENTS"):
        STATE["arguments_open"] = not STATE["arguments_open"]
    if STATE["arguments_open"]:
        imgui.indent(ind)
        boxed(para, "You must specify one non-option argument: the radius of the color wheel in pixels.")
        blank()
        boxed(para, "This is also the height and width of the output image.")
        imgui.unindent(ind)

    heading("OPTIONS")
    imgui.indent(ind)
    boxed(runs, [("In addition to the options common to all programs based on libnetpbm (most notably ", ""),
                 ("-quiet", "b"), (", see ", ""), ("Common Options", "l"), (" ), ", ""),
                 ("ppmwheel", "b"), (" recognizes the following command line options:", "")])
    for entry in STATE["options"]:
        option(entry)
    imgui.unindent(ind)

    imgui.pop_style_var(2)
    dl.channels_merge()
