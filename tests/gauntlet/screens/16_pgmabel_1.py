import meltygui_imgui as imgui

TITLE = "pgmabel(1)"       # the manual page, as the window title
SIZE = (995, 1044)

STATE = {
    "options_open": True,   # click the OPTIONS heading to fold its body
    "example_open": True,   # click the EXAMPLE heading to fold its body
    "option_column": 88,    # x distance from the body to the option descriptions
    "description": "pgmabel reads as input a PGM image, which it assumes to be an image of a rotational symmetric "
                   "transparent object. The image must have a vertical symmetry axis. pgmabel produces as output an "
                   "image of a cross-section of the image.",
    "options": [
        ["-help", "", "Prints a help message."],
        ["-axis", "axis", "Position of the axis of symmetry in the image in pixels from the left edge of the image. "
                          "Default is the center of the image."],
        ["-factor", "factor", "User defined factor for enhancement of the output. Use a factor less than 1 for "
                              "decreasing gary values. Default is 1.0."],
        ["-pixsize", "pixsize", "The size of a pixel for getting scale invariant. Default is 0.1."],
        ["-left", "", "Calculate only the left side of the image. You cannot specify both left and right."],
        ["-right", "", "Analogous to -left."],
        ["-verbose", "", "print information about the calculation."],
    ],
}

PAGE_PAD = 10            # window padding: the page starts at (10, 10)
X_HEAD = 0               # headings, from the page's left edge
X_BODY = 88              # body text and option names
HEADING_SCALE = 1.7      # headings are larger than body text
LINE = 18                # pitch of one text line
PARA = 16                # extra space between paragraphs
SECTION = 20             # extra space before a heading
HEADING_GAP = 21         # space between a heading and its body
RULE_GAP = 12            # space above and below the rule under the top links
INK = (0.08, 0.08, 0.08, 1.0)
LINK = (0.0, 0.2, 0.85, 1.0)
RULE = (0.0, 0.0, 0.0, 0.2)
PAPER = (0.98, 0.98, 0.98, 1.0)


def wrap(text, width):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}" if line else word
        if line and imgui.calc_text_size(trial).x > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line]


class Page:
    def __init__(self):
        self.dl = imgui.get_window_draw_list()
        self.x, self.y = imgui.get_cursor_screen_pos()
        self.right = self.x + imgui.get_content_region_available().x

    def text(self, x, text, col=INK):
        self.dl.add_text(self.x + x, self.y, col, text)
        return imgui.calc_text_size(text).x

    def lines(self, x, text, width, col=INK):
        for line in wrap(text, width):
            self.text(x, line, col)
            self.y += LINE

    def heading(self, text, key=None):
        imgui.set_window_font_scale(HEADING_SCALE)
        height = imgui.get_text_line_height()
        width = self.text(X_HEAD, text)
        if key:
            imgui.set_cursor_screen_pos((self.x + X_HEAD, self.y))
            if imgui.invisible_button(key, width, height):
                STATE[key] = not STATE[key]
        imgui.set_window_font_scale(1.0)
        self.y += height + HEADING_GAP

    def rule(self):
        self.y += RULE_GAP
        self.dl.add_line(self.x, self.y, self.right, self.y, RULE)
        self.y += RULE_GAP + 6


def option(page, name, arg, text, body_width):
    tag = f"{name} {arg}" if arg else name
    desc_x = X_BODY + STATE["option_column"]
    desc_width = body_width - STATE["option_column"]
    tag_width = page.text(X_BODY, tag)
    if tag_width <= STATE["option_column"] // 2:
        # short tags keep their description on the same line
        if arg:
            page.text(X_BODY + imgui.calc_text_size(name + " ").x, arg, LINK)
        lines = wrap(text, desc_width)
        page.text(desc_x, lines[0])
        page.y += LINE
        for line in lines[1:]:
            page.text(desc_x, line)
            page.y += LINE
        return
    page.y += LINE
    page.lines(desc_x, text, desc_width)


def draw():
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (PAGE_PAD, PAGE_PAD))
    page = Page()
    body_width = page.right - page.x - X_BODY
    wx, wy = imgui.get_window_position()
    page.dl.add_rect_filled(wx, wy, wx + SIZE[0], wy + SIZE[1], PAPER)

    page.text(X_HEAD, "HISTORY", LINK)
    page.y += LINE
    page.text(X_HEAD, "DOCUMENT SOURCE", LINK)
    page.y += LINE
    page.rule()

    page.heading("NAME")
    page.lines(X_BODY, "pgmabel - create cross section using Abel Integration for Deconvolution", body_width)
    page.y += SECTION

    page.heading("SYNOPSIS")
    page.lines(X_BODY, "pgmabel [-help] [-axis axis] [-factor factor] [-pixsize pixsize] "
                       "[-left | -right] [-verbose] [filespec]", body_width)
    page.y += SECTION

    page.heading("DESCRIPTION")
    page.lines(X_BODY, "This program is part of Netpbm(1).", body_width)
    page.y += PARA
    page.lines(X_BODY, STATE["description"], body_width)
    page.y += PARA
    page.lines(X_BODY, "pgmabel does the calculation by performing the Abel Integration for Deconvolution of an "
                       "axial-symmetrical image by solving the system of linear equations.", body_width)
    page.y += PARA
    page.lines(X_BODY, "After integration, pgmabel weights all gray-values of one side by the surface area of the "
                       "calculated ring in square pixels divided by 4*factor multiplied by the size of one pixel "
                       "(pixsize). With the -verbose option, pgmabel prints the weighting factors.", body_width)
    page.y += PARA
    page.lines(X_BODY, "Where the calculation generates a negative result, the output is black.", body_width)
    page.y += PARA
    page.lines(X_BODY, "The computation is unstable against periodic structures with size 2 in the vertical direction.",
               body_width)
    page.y += SECTION

    page.heading("OPTIONS", "options_open")
    if STATE["options_open"]:
        page.lines(X_BODY, "In addition to the options common to all programs based on libnetpbm (most notably -quiet, "
                           "see Common Options ), pgmabel recognizes the following command line options:", body_width)
        page.y += PARA
        page.lines(X_BODY, "You can abbreviate any option to its shortest unique prefix.", body_width)
        for name, arg, text in STATE["options"]:
            option(page, name, arg, text, body_width)
        page.y += SECTION

    page.heading("EXAMPLE", "example_open")
    if STATE["example_open"]:
        page.lines(X_BODY, "Rotate a PGM image to get an image with a vertical axis of symmetry, then calculate the "
                           "cross section:", body_width)
        page.y += PARA
        page.lines(X_BODY, "pnmrotate 90 file.pgm | pgmabel -axis 140 >cross_section.pgm", body_width)
        page.y += SECTION

    page.heading("SEE ALSO")

    imgui.set_cursor_screen_pos((page.x, page.y))
    imgui.dummy(1, 1)

    imgui.pop_style_var()
