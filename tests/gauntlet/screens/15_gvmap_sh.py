import meltygui_imgui as imgui

TITLE = "gvmap.sh"
SIZE = (999, 1028)

HEADING_SCALE = 2.0     # headings are the body font at twice the size
LINE_PITCH = 18         # text line to text line, as the manual page measures it
HEADING_GAP = 12        # space between a heading and the text under it
BLOCK_GAP = 14          # space between a block of text and the next heading
BODY_INDENT = 90        # body text and option flags
DESC_INDENT = 88        # option descriptions, one step in from the flags
DESC_X = 186            # inline descriptions start here, beside their flag
TRANSPARENT = (0, 0, 0, 0)

STATE = {
    "options_open": True,           # click OPTIONS to fold its list away
    "options": [                    # (flag, argument, text, description sits beside the flag)
        ("-a", "k", "The integer k specifies the average number of artificial points added along the bounding box of the labels. Such artificial points are added to avoid a country boundary cutting through the boundary box of the labels. Computing time is proportional to k; hence, for large graphs, a small value of k is suggested. If k = -1, a suitable value of k is automatically selected based on the graph size. By default k = -1.", True),
        ("-K", "layout", "specifies which program should be use for the initial layout. By default, sfdp is run. Also by default, the layout is passed the flag -Goverlap=prism. This can be overridden using a -g flag.", False),
        ("-T", "format", "specifies the final output format. This works the same way as the -T flag for any Graphviz layout program.", False),
        ("-N", "attr=val", "specifies the setting of a default node attribute during the rendering phase. This works the same way as the -N flag for any Graphviz layout program.", False),
        ("-G", "attr=val", "specifies the setting of a graph attribute during the rendering phase. This works the same way as the -G flag for any Graphviz layout program.", False),
        ("-E", "attr=val", "specifies the setting of a default edge attribute during the rendering phase. This works the same way as the -E flag for any Graphviz layout program.", False),
        ("-n", "attr=val", "specifies the setting of a default node attribute during the layout phase. This works the same way as the -N flag for any Graphviz layout program.", False),
        ("-g", "attr=val", "specifies the setting of a graph attribute during the layout phase. This works the same way as the -G flag for any Graphviz layout program.", False),
        ("-e", "attr=val", "specifies the setting of a default edge attribute during the layout phase. This works the same way as the -E flag for any Graphviz layout program.", False),
        ("-A", "flag", "specifies a flag to be passed to gvmap. For example, gvmap.sh -Ae -As3 causes gvmap -e -s3 to be run.", False),
        ("-v", "", "Set verbose mode.", True),
        ("-V", "", "Print version information and exit.", True),
        ("-?", "", "Print usage information and exit.", True),
    ],
    "description": "gvmap.sh takes as input a graph in DOT format, performs a layout, runs the output through gvmap and renders the output. At some point, it is hoped to integrate all of these tasks into gvmap.",
    "examples": [],                 # one line per example, shown under EXAMPLES
}


def heading(text, key=None):
    imgui.set_window_font_scale(HEADING_SCALE)
    if key is None:
        imgui.text(text)
    else:
        for color in (imgui.COLOR_HEADER, imgui.COLOR_HEADER_HOVERED, imgui.COLOR_HEADER_ACTIVE):
            imgui.push_style_color(color, *TRANSPARENT)
        if imgui.selectable(text)[0]:
            STATE[key] = not STATE[key]
        imgui.pop_style_color(3)
    imgui.set_window_font_scale(1.0)
    imgui.dummy(0, HEADING_GAP)


def wrap(text, width):
    """The words of text, set into lines no wider than width."""
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}" if line else word
        if line and imgui.calc_text_size(trial).x > width:
            lines.append(line)
            trial = word
        line = trial
    return lines + [line] if line else lines


def paragraph(text):
    imgui.indent(BODY_INDENT)
    for line in wrap(text, imgui.get_content_region_available().x):
        imgui.text(line)
    imgui.unindent(BODY_INDENT)


def option(flag, arg, text, inline):
    imgui.indent(BODY_INDENT)
    imgui.text(flag)
    if arg:
        imgui.same_line()
        imgui.text(arg)
    imgui.indent(DESC_INDENT)
    lines = wrap(text, imgui.get_content_region_available().x)
    if inline:
        imgui.same_line(DESC_X)     # the first line sits on the flag's row
    for line in lines:
        imgui.text(line)
    imgui.unindent(DESC_INDENT)
    imgui.unindent(BODY_INDENT)


def draw():
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, LINE_PITCH - 13))
    imgui.text("AUTHOR")
    imgui.separator()
    imgui.dummy(0, BLOCK_GAP)

    heading("NAME")
    paragraph("gvmap.sh - pipeline for running gvmap")
    imgui.dummy(0, BLOCK_GAP)

    heading("SYNOPSIS")
    imgui.indent(BODY_INDENT)
    imgui.text("gvmap.sh [-vV?] [ options ] [ -o outfile ] [ files ]")
    imgui.unindent(BODY_INDENT)
    imgui.dummy(0, BLOCK_GAP)

    heading("DESCRIPTION")
    paragraph(STATE["description"])
    imgui.dummy(0, BLOCK_GAP)

    heading("OPTIONS", "options_open")
    paragraph("The following options are supported:")
    if STATE["options_open"]:
        for flag, arg, text, inline in STATE["options"]:
            option(flag, arg, text, inline)
    imgui.dummy(0, BLOCK_GAP)

    heading("EXAMPLES")
    for line in STATE["examples"]:
        paragraph(line)
    imgui.pop_style_var()
