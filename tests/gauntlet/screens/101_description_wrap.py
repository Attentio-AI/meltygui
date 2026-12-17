import meltygui_imgui as imgui

TITLE = "Description"
SIZE = (1099, 960)

NAV = "Next: Installation, Previous: Asymptote, Up: Asymptote   [Contents][Index]"
INTRO = ("Asymptote is a powerful descriptive vector graphics language that provides a mathematical coordinate-based "
         "framework for technical drawing. Labels and equations are typeset with LaTeX, for overall document consistency, "
         "yielding the same high-quality level of typesetting that LaTeX provides for scientific text. By default it "
         "produces PostScript output, but it can also generate OpenGL, PDF, SVG, WebGL, V3D, and PRC vector graphics, "
         "along with any format that the ImageMagick package can produce. You can even try it out in your Web browser "
         "without installing it, using the Asymptote Web Application")
REMOTE_LINK = "http://asymptote.ualberta.ca"
REMOTE = ("It is also possible to send remote commands to this server via the curl utility (see Command-Line Interface).")
MAJOR_ADVANTAGE = ("A major advantage of Asymptote over other graphics packages is that it is a high-level programming "
                   "language, as opposed to just a graphics program: it can therefore exploit the best features of the "
                   "script (command-driven) and graphical-user-interface (GUI) methods for producing figures. The rudimentary "
                   "GUI xasy included with the package allows one to move script-generated objects around. To make Asymptote "
                   "accessible to the average user, this GUI is currently being developed into a full-fledged interface. The "
                   "script portion of the language is now ready for general use by users who are willing to learn a few "
                   "simple Asymptote graphics commands (see Drawing commands).")
MATHEMATICAL = ("Asymptote is mathematically oriented (e.g. one can use complex multiplication to rotate a vector) and uses "
                "LaTeX to do the typesetting of labels. This is an important feature for scientific applications. It was "
                "inspired by an earlier drawing program (with a weaker syntax and capabilities) called MetaPost.")
PROVIDES = "The Asymptote vector graphics language provides:"
FEATURES = [
    "a standard for typesetting mathematical figures, just as TeX/LaTeX is the de-facto standard for typesetting equations.",
    "LaTeX typesetting of labels, for overall document consistency;",
    "the ability to generate and embed 3D vector WebGL graphics within HTML files;",
    "the ability to generate and embed 3D vector PRC graphics within PDF files;",
    "a natural coordinate-based framework for technical drawing, inspired by MetaPost, with a much cleaner, powerful C++-like programming syntax;",
    "compilation of figures into virtual machine code for speed, without sacrificing portability;",
    "the power of a script-based language coupled to the convenience of a GUI;",
    "customization using its own C++-like graphics programming language;",
    "sensible defaults for graphical features, with the ability to override;",
    "a high-level mathematically oriented interface to the PostScript language for vector graphics, including affine transforms and complex variables;",
    "functions that can create new (anonymous) functions;",
    "deferred drawing that uses the simplex method to solve overall size constraint issues between fixed-sized objects (labels and arrowheads) and objects that should scale with figure size;",
]
MORE = ("Many of the features of Asymptote are written in the Asymptote language itself. While the stock version of Asymptote "
        "is designed for mathematics typesetting needs, one can write Asymptote modules that tailor it to specific applications; "
        "for example, a scientific graphing module is available (see graph). Examples of Asymptote code and output, including "
        "animations, are available at")
GALLERY_LINK = "https://asymptote.sourceforge.io/gallery/"
EXAMPLES = ("Clicking on an example file name in this manual, like Pythagoras, will display the PDF output, whereas clicking "
            "on its .asy extension will show the corresponding Asymptote code in a separate window.")
RESOURCES = ("Links to many external resources, including an excellent user-written Asymptote tutorial can be found at")
RESOURCES_LINK = "https://asymptote.sourceforge.io/"

HEADING = "1 Description"
HEADING_SCALE = 1.6          # the heading is set larger than body text
HEADING_GAP = 21             # space from the heading to the first block
TOP = 10                     # window y of the nav line
LEFT = 10                    # text column start
LIST_INDENT = 40             # bullet text and the links sit this far in from the column
LINE_SPACING = 5             # 13 px line + 5 = the 18 px line pitch
PANEL_PAD = 2                # panel edge to its text, top and bottom
PANEL_RIGHT = 8              # text and panels stop this far short of the page's right edge
BLOCK_GAP = 16               # default STATE["gap"]: space between blocks
PANEL_FILL = (0.6, 0.65, 0.8, 0.04)   # alpha stays low: a faint panel, not a solid box
PANEL_EDGE = (0.6, 0.65, 0.8, 0.2)
LINK_COLOR = (0.35, 0.6, 1.0, 1.0)
BULLET_COLOR = (0.85, 0.85, 0.9, 1.0)
BULLET_RADIUS = 2.5
BULLET_DROP = 7              # bullet centre below the line top

STATE = {
    "width": 1080,               # the page region, a child window this wide: narrowing it wraps the text
    "nav": NAV,
    "intro": INTRO,              # longer text wraps onto more lines
    "show_remote": True,         # the link and the curl paragraph
    "remote_link": REMOTE_LINK,
    "remote": REMOTE,
    "major_advantage": MAJOR_ADVANTAGE,
    "mathematical": MATHEMATICAL,
    "provides": PROVIDES,
    "features": list(FEATURES),  # one row per bullet
    "more": MORE,
    "gallery_link": GALLERY_LINK,
    "examples": EXAMPLES,
    "resources": RESOURCES,
    "resources_link": RESOURCES_LINK,
    "gap": BLOCK_GAP,            # space between blocks
}

# STATE numbers where the layout jumps: a word wraps onto a new line and everything below moves.
BREAKS = ("width",)


def block(lines, indent=0, bullets=False):
    """A panel of wrapped lines: painted first at the height its lines take, then the text laid over it."""
    lines = [line for line in lines if line]
    if not lines:
        return
    x0, y0 = imgui.get_cursor_screen_pos()
    right = x0 + imgui.get_content_region_available().x - PANEL_RIGHT
    x = x0 + indent
    width = right - x
    heights = [imgui.calc_text_size(line, wrap_width=width).y for line in lines]
    height = sum(heights) + LINE_SPACING * (len(lines) - 1) + 2 * PANEL_PAD
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(x, y0, right, y0 + height, PANEL_FILL)
    draw.add_rect(x, y0, right, y0 + height, PANEL_EDGE)
    imgui.set_cursor_screen_pos((x0, y0 + PANEL_PAD))
    if indent:
        imgui.indent(indent)
    imgui.push_text_wrap_pos(right)
    for line in lines:
        if bullets:
            cx, cy = imgui.get_cursor_screen_pos()
            draw.add_circle_filled(cx - 10, cy + BULLET_DROP, BULLET_RADIUS, BULLET_COLOR, 8)
        imgui.text(line)
    imgui.pop_text_wrap_pos()
    if indent:
        imgui.unindent(indent)
    imgui.set_cursor_screen_pos((x0, y0 + height))
    imgui.dummy(0, STATE["gap"])


def link_block(line, indent=0):
    imgui.push_style_color(imgui.COLOR_TEXT, *LINK_COLOR)
    block([line], indent)
    imgui.pop_style_color()


def draw():
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, LINE_SPACING))
    with imgui.begin_child("page", STATE["width"], 0, False):
        imgui.set_cursor_pos((LEFT, TOP))
        imgui.text(STATE["nav"])
        imgui.separator()
        imgui.set_window_font_scale(HEADING_SCALE)
        imgui.text(HEADING)
        imgui.set_window_font_scale(1.0)
        imgui.dummy(0, HEADING_GAP)

        block([STATE["intro"]])
        if STATE["show_remote"]:
            link_block(STATE["remote_link"])
            block([STATE["remote"]])
        block([STATE["major_advantage"]])
        block([STATE["mathematical"]])
        block([STATE["provides"]])
        block(STATE["features"], indent=LIST_INDENT, bullets=True)
        block([STATE["more"]])
        link_block(STATE["gallery_link"], indent=LIST_INDENT)
        block([STATE["examples"]])
        block([STATE["resources"]])
        link_block(STATE["resources_link"], indent=LIST_INDENT)
    imgui.pop_style_var()
