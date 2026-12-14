import meltygui_imgui as imgui

TITLE = "edgepaint.1"
SIZE = (984, 812)

# A text line is 13 px high plus the y spacing, so lines sit 18 px apart.
ITEM_SPACING = (4, 5)
PAGE_LEFT = 2             # with the window's 8 px padding, headings start at x 10
PAGE_TOP = 10
BODY_INDENT = 88          # body text at x 98
OPTION_NAME_X = 88        # option names, relative to the list
OPTION_TEXT_X = 176       # option descriptions, relative to the list (x 186)
INLINE_NAME_WIDTH = 40    # a name narrower than this shares its line with its text
OPTION_VIEW_HEIGHT = 400  # the list stops growing here and scrolls

HEADING_SCALE = 1.5
HEADING_LEAD = 15         # space above a heading that follows a text line
HEADING_TAIL = 18         # space between a heading and its body
LINKS_GAP = 25            # space between the top links and NAME
LIST_GAP = 10             # space between the option list and BUGS

LINKS = ["BUGS", "AUTHOR", "SEE ALSO"]
NAME_LINE = "edgepaint - edge coloring to disambiguate crossing edges"
SYNOPSIS = ("[ ", "options", " ] [ ", "-o outfile", " ] [ ", "files", " ]")
DESCRIPTION = (
    "edgepaint takes as input a graph in DOT format with node position information "
    "(the pos attribute) and colors the edges in a manner making it easier to tell them apart."
)
OPTIONS_INTRO = "The following options are supported:"

# (name pieces, description)
OPTIONS = [
    (("-accuracy=", "e"), "accuracy with which to find the maximally different coloring for each node with regard to its neighbors. Default e = 0.01."),
    (("-angle=", "a"), "color two edges differently if their incidence angle is less than a degrees. Default a=15."),
    (("-random_seed=", "s"), "random seed to use. s must be an integer. If s is negative, we do |s| iterations with different seeds and pick the best."),
    (("-lightness=", "l1,l2"), 'only applies for the "lab" color scheme: l1 and l2 must integers, with 0 <= l1 <= l2 <=100. By default, we use "0,70"'),
    (("-share_endpoint",), "if this option is specified, edges that shares an node are not considered in conflict if they are close to parallel but are on the opposite sides of the node (around 180 degree)."),
    (("-o ", "f"), "write output to file f (default: stdout)."),
    (("-color_scheme=", "c"), 'specifies the color scheme. This can be "rgb", "gray", "lab" (default); or a comma-separated list of RGB colors in hex (e.g., "#ff0000,#aabbed,#eeffaa") representing a palette; or a string specifying a Brewer color scheme (e.g., "accent7"; see http://www.graphviz.org/content/color-names#brewer).'),
    (("-v",), "turns on verbose mode."),
    (("-?",), "Print usage and exit."),
]

STATE = {
    "options_open": True,  # click the OPTIONS heading to fold the list
    "rows": len(OPTIONS),  # how many options are listed
    "scroll": 0.0,         # the list's scroll, written back each frame
    "description": DESCRIPTION,
}


def line(parts):
    """Text pieces drawn one after another with no gap."""
    for i, part in enumerate(parts):
        if i:
            imgui.same_line(0, 0)
        imgui.text(part)


def heading(text, lead, toggle=None):
    """A large heading. With a toggle id, returns True when it is clicked."""
    imgui.dummy(0, lead)
    imgui.set_window_font_scale(HEADING_SCALE)
    start = imgui.get_cursor_pos()
    imgui.text(text)
    end = imgui.get_cursor_pos()
    clicked = False
    if toggle:
        size = imgui.calc_text_size(text)
        imgui.set_cursor_pos(start)
        clicked = imgui.invisible_button(toggle, size.x, size.y)
        imgui.set_cursor_pos(end)
    imgui.set_window_font_scale(1.0)
    imgui.dummy(0, HEADING_TAIL)
    return clicked


def option_list(rows):
    """Draws the rows in view only, inside a scrolling child. Returns False when there is nothing to draw."""
    if not rows:
        return False
    text_width = imgui.get_content_region_available().x - OPTION_TEXT_X
    line_h = imgui.get_text_line_height()
    gap = ITEM_SPACING[1]
    layout = []  # (name, desc, inline, top, height)
    y = 0.0
    for name, desc in rows:
        name_text = "".join(name)
        inline = imgui.calc_text_size(name_text).x < INLINE_NAME_WIDTH
        desc_h = imgui.calc_text_size(desc, False, text_width).y
        if inline:
            h = max(line_h, desc_h) + gap
        else:
            h = line_h + gap + desc_h + gap
        layout.append((name, desc, inline, y, h))
        y += h
    total = y
    height = min(total, OPTION_VIEW_HEIGHT)

    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    with imgui.begin_child("options", 0, height, False):
        scroll = imgui.get_scroll_y()
        for name, desc, inline, top, h in layout:
            if top + h < scroll or top > scroll + height:
                continue
            imgui.set_cursor_pos((OPTION_NAME_X, top))
            line(name)
            if inline:
                imgui.set_cursor_pos((OPTION_TEXT_X, top))
            else:
                imgui.set_cursor_pos((OPTION_TEXT_X, top + line_h + gap))
            imgui.text_wrapped(desc)
        imgui.set_cursor_pos((0, total))
        imgui.dummy(0, 0)
        STATE["scroll"] = imgui.get_scroll_y()
    imgui.pop_style_var()
    return True


def draw():
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, ITEM_SPACING)
    imgui.indent(PAGE_LEFT)
    imgui.set_cursor_pos_y(PAGE_TOP)
    for link in LINKS:
        imgui.text(link)

    heading("NAME", LINKS_GAP)
    imgui.indent(BODY_INDENT)
    imgui.text(NAME_LINE)
    imgui.unindent(BODY_INDENT)

    heading("SYNOPSIS", HEADING_LEAD)
    imgui.indent(BODY_INDENT)
    line(SYNOPSIS)
    imgui.unindent(BODY_INDENT)

    heading("DESCRIPTION", HEADING_LEAD)
    imgui.indent(BODY_INDENT)
    imgui.text_wrapped(STATE["description"])
    imgui.unindent(BODY_INDENT)

    if heading("OPTIONS", HEADING_LEAD, "options_toggle"):
        STATE["options_open"] = not STATE["options_open"]
    lead = HEADING_LEAD
    if STATE["options_open"]:
        imgui.indent(BODY_INDENT)
        imgui.text(OPTIONS_INTRO)
        imgui.unindent(BODY_INDENT)
        if option_list(OPTIONS[: max(0, int(STATE["rows"]))]):
            lead = LIST_GAP

    heading("BUGS", lead)
    imgui.pop_style_var()
    imgui.unindent(PAGE_LEFT)
