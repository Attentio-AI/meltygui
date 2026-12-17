import meltygui_imgui as imgui

TITLE = "Asymptote FAQ, Section 2"
SIZE = (1090, 1214)

PAGE_BG = (0.98, 0.98, 0.99, 1)
INK = (0.08, 0.08, 0.10, 1)
RULE = (0.62, 0.62, 0.66, 1)
CODE_BG = (0.93, 0.94, 0.96, 1)

H1_SCALE = 2.1          # title size, see the title's text_wrapped line pitch of 37
HEAD_SCALE = 1.5        # question headings
BODY_SPACING = (8, 5)   # body line pitch 18: 13 px font + 5
HEAD_SPACING = (8, 7)   # heading line pitch 27
CODE_SPACING = (8, 2)   # code line pitch 15
NAV_INDENT = 40         # nav text starts 40 px in, its dot 12 px before that
LEFT_INSET = 2          # window padding 8 + 2 = 10 px margin
TITLE_GAP_TO_NAV = 10   # spacing after the title, before the nav list
PARA_GAP = 11           # extra space between two paragraphs
RULE_GAP = 20           # space from the nav list to the rule

STATE = {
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
    "intro_2_1": "It is easy to compile Asymptote directly from the source code at http://sourceforge.net/project/showfiles.php?group_id=120000 We recommend first upgrading to the latest GNU readline library, unless you don't care about interactive readline support (in which case configure will automatically detect and disable obsolete versions of the readline library). Marius Schamshula also maintains a binary package for various MacOS X platforms http://www.hmug.org/pub/MacOS_X/X/Applications/Publishing/asymptote.",
    "answer_2_4_open": True,   # click the 2.4 heading to fold its answer
    "gap": 15,                  # space between a paragraph and a heading
}

ANSWER_2_2 = "This means either that you have a binary distribution for another MAC architecture, or (according to Marius Schamschula) that you may have a missing library. The simplest solution is to compile Asymptote directly from the official source: http://sourceforge.net/project/showfiles.php?group_id=120000."
ANSWER_2_3 = "Simply put https://asymptote.sourceforge.io/asymptote.pdf in the directory doc and repeat the command make all. Or, if you don't want to build a local copy of the documentation, simply proceed with make install-asy."
ANSWER_2_4 = "Either upgrade your texinfo package or follow one of the easy work arounds in Q2.3 'What do I do if I get the error: Error: pdfetex (file pdftex.cfg): cannot open config file...texinfo.tex appears to be broken?'."
ANSWER_2_5_A = "Yes, see the example latexusage.tex. Dario Teixeira has also written a detailed guide on the topic. You can download it from http://dario.dse.nl/projects/asylatex/."
ANSWER_2_5_B = "Philippe Ivaldi has contributed an Asymptote mode for Emacs users https://asymptote.sourceforge.io/doc/Editing-modes.html, which includes a lasy-mode that allows one to compile and view the output of one \\begin{asy}...\\end{asy} section at a time."
ANSWER_2_6 = "Yes, as of version 1.14, Asymptote supports latex and pdflatex (both in EPS/PDF and inline mode), as illustrated by the example latexusage.tex:"
CODE_2_6 = ["pdflatex latexusage", "asy latexusage", "pdflatex latexusage"]
ANSWER_2_7 = "No, you don't need tkinter unless you want to try out the GUI xasy. Try"


def wrapped(text):
    # One text item per line, so the item spacing sets the line pitch; wraps at the window width.
    width = imgui.get_content_region_available().x
    line = ""
    for word in text.split(" "):
        trial = word if not line else line + " " + word
        if line and imgui.calc_text_size(trial).x > width:
            imgui.text(line)
            line = word
        else:
            line = trial
    imgui.text(line)


def heading(text):
    imgui.set_window_font_scale(HEAD_SCALE)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, HEAD_SPACING)
    wrapped(text)
    imgui.pop_style_var()
    imgui.set_window_font_scale(1.0)


def clickable_heading(text, opened):
    imgui.set_window_font_scale(HEAD_SCALE)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, HEAD_SPACING)
    clicked, _ = imgui.selectable(text, False)
    imgui.pop_style_var()
    imgui.set_window_font_scale(1.0)
    return opened != clicked


def gap(height=None):
    imgui.dummy(0, STATE["gap"] if height is None else height)


def para(text):
    wrapped(text)


def nav(questions):
    dl = imgui.get_window_draw_list()
    imgui.indent(NAV_INDENT)
    for question in questions:
        x, y = imgui.get_cursor_screen_pos()
        dl.add_circle_filled(x - 12, y + 7, 2.5, INK, 8)
        imgui.text(question)
    imgui.unindent(NAV_INDENT)


def rule():
    dl = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    dl.add_line(x - LEFT_INSET, y, x + imgui.get_content_region_available().x, y, RULE)
    imgui.dummy(0, 1)


def code_block(lines):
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


def draw():
    dl = imgui.get_window_draw_list()
    x, y = imgui.get_window_position()
    dl.add_rect_filled(x, y, x + SIZE[0], y + SIZE[1], PAGE_BG)
    imgui.push_style_color(imgui.COLOR_TEXT, *INK)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, BODY_SPACING)

    imgui.indent(LEFT_INSET)
    imgui.dummy(0, LEFT_INSET)

    imgui.set_window_font_scale(H1_SCALE)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, 10))
    imgui.text("Asymptote FAQ - Section 2")
    imgui.text("Questions about installation and setup")
    imgui.pop_style_var()
    imgui.set_window_font_scale(1.0)

    imgui.dummy(0, TITLE_GAP_TO_NAV)
    nav(STATE["questions"])
    rule()
    gap(RULE_GAP)

    opened = STATE["answer_2_4_open"]
    heading("Question 2.1. Is it possible to install Asymptote on Mac OS X?")
    gap()
    para(STATE["intro_2_1"])
    gap()
    heading("Question 2.2. Why do I get the error Bad CPU type in executable on installing Asymptote from the MAC OS binary?")
    gap()
    para(ANSWER_2_2)
    gap()
    heading("Question 2.3. What do I do if I get the error: Error: pdfetex (file pdftex.cfg): cannot open config file...texinfo.tex appears to be broken?")
    gap()
    para(ANSWER_2_3)
    gap()
    STATE["answer_2_4_open"] = clickable_heading("Question 2.4. What do I do if I get the error: ! Undefined control sequence. l.6 @copying?", opened)
    if STATE["answer_2_4_open"]:
        gap()
        para(ANSWER_2_4)
    gap()
    heading("Question 2.5. Is it possible to integrate Asymptote into LaTeX?")
    gap()
    para(ANSWER_2_5_A)
    imgui.dummy(0, PARA_GAP)
    para(ANSWER_2_5_B)
    gap()
    heading("Question 2.6. Is it possible to integrate Asymptote into latex or pdflatex?")
    gap()
    para(ANSWER_2_6)
    gap(8)
    code_block(CODE_2_6)
    gap()
    heading("Question 2.7. Do I need the tkinter package to install an Asymptote rpm binary?")
    gap()
    para(ANSWER_2_7)

    imgui.unindent(LEFT_INSET)
    imgui.pop_style_var()
    imgui.pop_style_color()
