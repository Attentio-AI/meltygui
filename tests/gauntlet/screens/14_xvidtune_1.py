"""The xvidtune(1) manual page: headings, paragraphs and tagged option lists."""
import functools

import meltygui_imgui as imgui

TITLE = "xvidtune(1)"
SIZE = (999, 1259)

HEAD_X = 10              # section headings
BODY_X = 98              # paragraphs and the term column
WRAP_RIGHT = 983         # paragraphs wrap at this window x
BODY_SCALE = 0.9         # the default font is wider than the Times of the original; 0.9 matches its wrap
LINE_SPACING = (8, 6)    # an 11.7 px text line plus 6 is an 18 px line pitch at BODY_SCALE
GAP = 11                 # blank line between paragraphs and blocks
HEAD_GAP = 15            # blank space above a heading
HEADING_SCALE = 2.0
HEADING_TOP = 10

# Button name: (terms in the group, description, description on the last term's line, blank line before)
BUTTONS = {
    "Left": (("Left", "Right", "Up", "Down"), "Adjust the video mode so that the display will be moved in the appropriate direction.", False, True),
    "Wider": (("Wider", "Narrower", "Shorter", "Taller"), "Adjust the video mode so that the display size is altered appropriately.", False, True),
    "Quit": (("Quit",), "Exit the program.", True, False),
    "Apply": (("Apply",), "Adjust the current video mode to match the selected settings.", True, False),
    "Auto": (("Auto",), "Cause the Up/Down/Right/Left, Wider/Narrower/Shorter/Taller, Restore, and the special S3 buttons to be applied immediately. This button can be toggled.", True, False),
    "Test": (("Test",), "Temporarily switch to the selected settings.", True, False),
    "Restore": (("Restore",), "Return the settings to their original values.", True, False),
    "Fetch": (("Fetch",), "Query the server for its current settings.", True, False),
    "Show": (("Show",), 'Print the currently selected settings to stdout in xorg.conf "Modeline" format. The primary selection is similarly set.', True, False),
    "Next": (("Next",), "Switch the Xserver to the next video mode.", True, False),
    "Prev": (("Prev",), "Switch the Xserver to the previous video mode.", True, False),
}

S3_ENTRIES = (
    (("InvertVCLK",), "Change the VCLK invert/non-invert state.", False, False),
    (("EarlySC",), "Change the Early SC state. This affects screen wrapping.", True, False),
    (("BlankDelay1", "BlankDelay2"), "Set the blank delay values. This affects screen wrapping. Acceptable values are in the range 0-7. "
     "The values may be incremented or decremented with the '+' and '-' buttons, or by pressing the '+' or '-' keys in the text field.", False, True),
)

OPTION_ENTRIES = (
    (("-show",), 'Print the current settings to stdout in xorg.conf "Modeline" format and exit.', True, True),
    (("-prev",), "Switch the Xserver to the previous video mode.", True, False),
)

STATE = {
    "s3_open": True,
    "buttons": ["Left", "Wider", "Quit", "Apply", "Auto", "Test", "Restore", "Fetch", "Show", "Next", "Prev"],
    "note": "Note: The original mode settings can be restored by pressing the 'R' key, and this can be used to restore a stable "
            "screen in situations where the screen becomes unreadable.",
    "term_width": 128,   # where the description column starts, from BODY_X
}


@functools.lru_cache(maxsize=256)
def wrap_lines(text, width):
    """Greedy word wrap; one text item per line keeps the 18 px pitch that text_wrapped would lose."""
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}" if line else word
        if line and imgui.calc_text_size(trial).x > width:
            lines.append(line)
            line = word
        else:
            line = trial
    if line:
        lines.append(line)
    return lines


def lines_at(x, text, width=WRAP_RIGHT):
    for line in wrap_lines(text, width - x):
        imgui.set_cursor_pos_x(x)
        imgui.text(line)


def heading(text, lead=HEAD_GAP):
    if lead:
        imgui.dummy(0, lead)
    imgui.set_window_font_scale(HEADING_SCALE)
    imgui.set_cursor_pos_x(HEAD_X)
    imgui.text(text)
    imgui.set_window_font_scale(BODY_SCALE)
    imgui.dummy(0, GAP)


def paragraph(text, gap=True):
    if gap:
        imgui.dummy(0, GAP)
    lines_at(BODY_X, text)


def definition(terms, desc, same_line, gap, def_x):
    if gap:
        imgui.dummy(0, GAP)
    if same_line:
        imgui.set_cursor_pos_x(BODY_X)
        imgui.text(terms[-1])
        imgui.same_line(def_x)
    else:
        for term in terms:
            imgui.set_cursor_pos_x(BODY_X)
            imgui.text(term)
    lines_at(def_x, desc)


def draw():
    def_x = BODY_X + STATE["term_width"]
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, LINE_SPACING)
    imgui.set_window_font_scale(BODY_SCALE)
    imgui.set_cursor_pos((HEAD_X, HEADING_TOP))

    heading("NAME", lead=0)
    imgui.set_cursor_pos_x(BODY_X)
    imgui.text("xvidtune - video mode tuner for Xorg")

    heading("SYNOPSIS")
    imgui.set_cursor_pos_x(BODY_X)
    imgui.text("xvidtune [ -show | -prev | -next | -unlock | -timeout sec ] [ -toolkitoption ... ]")

    heading("DESCRIPTION")
    paragraph("Xvidtune is a client interface to the X server video mode extension (XFree86-VidModeExtension).", gap=False)
    paragraph("When given one of the non-toolkit options, xvidtune provides a command line interface to either print or "
              "switch the video mode.")
    paragraph("Without any options (or with only toolkit options) it presents the user with various buttons and sliders "
              "that can be used to interactively adjust existing video modes. It will also print the settings in a format "
              "suitable for inclusion in an xorg.conf file.")
    paragraph("Normally the Xorg X servers only allow changes to be made with the XFree86-VidModeExtension from clients "
              "connected via a local connection type.")
    paragraph(STATE["note"])
    paragraph("The available buttons are:")
    for name in STATE["buttons"]:
        terms, desc, same_line, gap = BUTTONS[name]
        definition(terms, desc, same_line, gap, def_x)

    imgui.dummy(0, GAP)
    imgui.set_cursor_pos_x(BODY_X)
    imgui.set_next_item_open(STATE["s3_open"])
    STATE["s3_open"] = imgui.tree_node("For some S3-based cards (964 and 968) the following are also available:",
                                       imgui.TREE_NODE_NO_TREE_PUSH_ON_OPEN)
    if STATE["s3_open"]:
        for terms, desc, same_line, gap in S3_ENTRIES:
            definition(terms, desc, same_line, gap, def_x)

    paragraph("For S3-864/868 based cards InvertVCLK and BlankDelay1 may be useful. For S3 Trio32/Trio64 cards only "
              "InvertVCLK is available. At the moment there are no default settings available for these chips in the video "
              "mode extension and thus this feature is disabled in xvidtune. It can be enabled by setting any of the optional "
              "S3 commands in the screen section of xorg.conf, e.g. using")
    imgui.set_cursor_pos_x(def_x)
    imgui.text('blank_delay "*" 0')

    heading("OPTIONS")
    paragraph("xvidtune accepts the standard X Toolkit command line options as well as the following:", gap=False)
    for terms, desc, same_line, gap in OPTION_ENTRIES:
        definition(terms, desc, same_line, gap, def_x)
    imgui.set_window_font_scale(1.0)
    imgui.pop_style_var()
    imgui.pop_style_var()
