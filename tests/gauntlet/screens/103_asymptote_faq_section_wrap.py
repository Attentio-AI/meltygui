import meltygui_imgui as imgui

TITLE = "Asymptote FAQ, Section 2"
SIZE = (1090, 1214)

PAGE_BG = (0.98, 0.98, 0.99, 1)
INK = (0.08, 0.08, 0.10, 1)
RULE = (0.62, 0.62, 0.66, 1)
CODE_BG = (0.93, 0.94, 0.96, 1)

PAGE_MARGIN = (10, 10)      # text starts 10 px in from the page edge, left and top
H1_SCALE = 2.1              # title size
HEAD_SCALE = 1.5            # question headings
TITLE_SPACING = (8, 10)
BODY_SPACING = (8, 5)       # body line pitch: 13 px font + 5
HEAD_SPACING = (8, 7)
NAV_SPACING = (8, 4)        # nav line pitch 17
CODE_SPACING = (8, 2)       # code line pitch 15
NAV_INDENT = 40             # nav text starts 40 px in
NAV_DOT_GAP = 12            # the dot sits 12 px before the nav text
TITLE_GAP_TO_NAV = 10
PARA_GAP = 11               # extra space between two paragraphs
RULE_GAP = 20               # space from the nav list to the rule

# Change the width to move the wraps: the text column is a child window this wide.
# Texts are plain strings: edit them here, the page wraps them itself.
STATE = {
    "width": 1070,
    "title": "Asymptote FAQ - Section 2",
    "subtitle": "Questions about installation and setup",
    "questions": [
        "Q2.1. Is it possible to install Asymptote on Mac OS X?",
        "Q2.2. Why do I get the error Bad CPU type in executable on installing Asymptote from the MAC OS binary?",
        "Q2.3. What do I do if I get the error: Error: pdfetex (file pdftex.cfg): cannot open config file...texinfo.tex appears to be broken?",
        "Q2.4. What do I do if I get the error: ! Undefined control sequence. l.6 @copying?",
        "Q2.5. Is it possible to integrate Asymptote into LaTeX?",
        "Q2.6. Is it possible to integrate Asymptote into latex or pdflatex?",
        "Q2.7. Do I need the tkinter package to install an Asymptote rpm binary?",
        "Q2.8. What does the path %USERPROFILE%\\.asy\\config.asy mean?",
        "Q2.9. Why do I get the error \"string not terminated\" when I try to set settings.dir=\"C:\\asymptote\\\";?",
        "Q2.10. How do I change environment variables in Microsoft Windows, for example, in order to change the default PostScript viewer?",
        "Q2.11. Under Microsoft Windows XP, why do I get an error like \"Invalid Parameter - 432x432\"?",
        "Q2.12. Why does Asymptote freeze upon trying to draw a label with my MikTeX installation under Microsoft Windows?",
    ],
    "head_2_1": "Question 2.1. Is it possible to install Asymptote on Mac OS X?",
    "intro_2_1": "It is easy to compile Asymptote directly from the source code at http://sourceforge.net/project/showfiles.php?group_id=120000 We recommend first upgrading to the latest GNU readline library, unless you don't care about interactive readline support (in which case configure will automatically detect and disable obsolete versions of the readline library). Marius Schamshula also maintains a binary package for various MacOS X platforms http://www.hmug.org/pub/MacOS_X/X/Applications/Publishing/asymptote.",
    "head_2_2": "Question 2.2. Why do I get the error Bad CPU type in executable on installing Asymptote from the MAC OS binary?",
    "answer_2_2": "This means either that you have a binary distribution for another MAC architecture, or (according to Marius Schamschula) that you may have a missing library. The simplest solution is to compile Asymptote directly from the official source: http://sourceforge.net/project/showfiles.php?group_id=120000.",
    "head_2_3": "Question 2.3. What do I do if I get the error: Error: pdfetex (file pdftex.cfg): cannot open config file...texinfo.tex appears to be broken?",
    "answer_2_3": "Simply put https://asymptote.sourceforge.io/asymptote.pdf in the directory doc and repeat the command make all. Or, if you don't want to build a local copy of the documentation, simply proceed with make install-asy.",
    "head_2_4": "Question 2.4. What do I do if I get the error: ! Undefined control sequence. l.6 @copying?",
    "answer_2_4_open": True,    # click the 2.4 heading to fold its answer
    "answer_2_4": "Either upgrade your texinfo package or follow one of the easy work arounds in Q2.3 'What do I do if I get the error: Error: pdfetex (file pdftex.cfg): cannot open config file...texinfo.tex appears to be broken?'.",
    "head_2_5": "Question 2.5. Is it possible to integrate Asymptote into LaTeX?",
    "answer_2_5_a": "Yes, see the example latexusage.tex. Dario Teixeira has also written a detailed guide on the topic. You can download it from http://dario.dse.nl/projects/asylatex/.",
    "answer_2_5_b": "Philippe Ivaldi has contributed an Asymptote mode for Emacs users https://asymptote.sourceforge.io/doc/Editing-modes.html, which includes a lasy-mode that allows one to compile and view the output of one \\begin{asy}...\\end{asy} section at a time.",
    "head_2_6": "Question 2.6. Is it possible to integrate Asymptote into latex or pdflatex?",
    "answer_2_6": "Yes, as of version 1.14, Asymptote supports latex and pdflatex (both in EPS/PDF and inline mode), as illustrated by the example latexusage.tex:",
    "code_2_6": ["pdflatex latexusage", "asy latexusage", "pdflatex latexusage"],
    "head_2_7": "Question 2.7. Do I need the tkinter package to install an Asymptote rpm binary?",
    "answer_2_7": "No, you don't need tkinter unless you want to try out the GUI xasy. Try",
    "gap": 15,                  # space between a paragraph and a heading
}

BREAKS = ("width",)


def gap(height=None):
    imgui.dummy(0, STATE["gap"] if height is None else height)


def heading(text):
    imgui.set_window_font_scale(HEAD_SCALE)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, HEAD_SPACING)
    imgui.text_wrapped(text)
    imgui.pop_style_var()
    imgui.set_window_font_scale(1.0)


def folding_heading(text, opened):
    # An invisible button covers the wrapped heading; the text is drawn over it at the same spot.
    imgui.set_window_font_scale(HEAD_SCALE)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, HEAD_SPACING)
    x, y = imgui.get_cursor_screen_pos()
    width = imgui.get_content_region_available().x
    height = imgui.calc_text_size(text, wrap_width=width).y
    clicked = imgui.invisible_button("toggle_2_4", width, height)
    imgui.set_cursor_screen_pos((x, y))
    imgui.text_wrapped(text)
    imgui.pop_style_var()
    imgui.set_window_font_scale(1.0)
    return opened != clicked


def nav(questions):
    dl = imgui.get_window_draw_list()
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, NAV_SPACING)
    imgui.indent(NAV_INDENT)
    for question in questions:
        x, y = imgui.get_cursor_screen_pos()
        dl.add_circle_filled(x - NAV_DOT_GAP, y + 7, 2.5, INK, 8)
        imgui.text_wrapped(question)
    imgui.unindent(NAV_INDENT)
    imgui.pop_style_var()


def rule():
    dl = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    dl.add_line(x, y, x + imgui.get_content_region_available().x, y, RULE)
    imgui.dummy(0, 1)


def code_block(lines):
    if not lines:
        return
    dl = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    width = max(imgui.calc_text_size(line).x for line in lines)
    dl.channels_split(2)
    dl.channels_set_current(1)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, CODE_SPACING)
    for line in lines:
        imgui.text(line)
    imgui.pop_style_var()
    bottom = imgui.get_item_rect_max().y
    dl.channels_set_current(0)
    dl.add_rect_filled(x - 4, y - 3, x + width + 6, bottom + 3, CODE_BG, 3)
    dl.channels_merge()


def page():
    imgui.push_style_color(imgui.COLOR_TEXT, *INK)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, TITLE_SPACING)
    imgui.set_window_font_scale(H1_SCALE)
    imgui.text_wrapped(STATE["title"])
    imgui.text_wrapped(STATE["subtitle"])
    imgui.set_window_font_scale(1.0)
    imgui.pop_style_var()

    imgui.dummy(0, TITLE_GAP_TO_NAV)
    nav(STATE["questions"])
    rule()
    gap(RULE_GAP)

    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, BODY_SPACING)
    heading(STATE["head_2_1"])
    gap()
    imgui.text_wrapped(STATE["intro_2_1"])
    gap()
    heading(STATE["head_2_2"])
    gap()
    imgui.text_wrapped(STATE["answer_2_2"])
    gap()
    heading(STATE["head_2_3"])
    gap()
    imgui.text_wrapped(STATE["answer_2_3"])
    gap()
    STATE["answer_2_4_open"] = folding_heading(STATE["head_2_4"], STATE["answer_2_4_open"])
    if STATE["answer_2_4_open"]:
        gap()
        imgui.text_wrapped(STATE["answer_2_4"])
    gap()
    heading(STATE["head_2_5"])
    gap()
    imgui.text_wrapped(STATE["answer_2_5_a"])
    imgui.dummy(0, PARA_GAP)
    imgui.text_wrapped(STATE["answer_2_5_b"])
    gap()
    heading(STATE["head_2_6"])
    gap()
    imgui.text_wrapped(STATE["answer_2_6"])
    gap(8)
    code_block(STATE["code_2_6"])
    gap()
    heading(STATE["head_2_7"])
    gap()
    imgui.text_wrapped(STATE["answer_2_7"])
    imgui.pop_style_var()
    imgui.pop_style_color()


def draw():
    dl = imgui.get_window_draw_list()
    x, y = imgui.get_window_position()
    dl.add_rect_filled(x, y, x + SIZE[0], y + SIZE[1], PAGE_BG)
    imgui.set_cursor_pos(PAGE_MARGIN)
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    with imgui.begin_child("page", STATE["width"], 0, False):
        imgui.pop_style_var()
        page()
