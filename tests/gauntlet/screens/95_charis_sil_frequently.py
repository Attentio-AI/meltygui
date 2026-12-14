import functools

import meltygui_imgui as imgui

TITLE = "Charis SIL - Frequently Asked Questions"
SIZE = (1094, 902)

PAD = 10                          # the page margin, left, top and right
TITLE_SCALE = 2.6                 # the title is the 13 px font scaled up
TITLE_GAP = 15                    # title to intro, in px of blank space
INTRO_GAP = 13                    # intro to the scrolling body
BODY_HEIGHT = 781                 # the body runs to the bottom margin
LINE_PITCH = 22.4                 # body text lines, as the original spaces them
HEAD_GAP = 6                      # a question to its answer

NAV_TOP = 4                       # first nav row, inside the body
NAV_PITCH = 22.4                  # one nav row: a section name or a link
NAV_GAP = 16                      # nav to the text after it
NAV_HEAD_X, NAV_LINK_X = 40, 80   # indents of section names and links
FRAME_LEFT, FRAME_PAD = 36, 4     # grey outline of each section
RULE_COLOR = (0.5, 0.5, 0.56, 1.0)

NAV = [
    ("SIL fonts in general", [
        "How can I type...?", "How can I use font features?", "Will you add support for character...?",
        "Will you add support for script...?", "WIll you help me...?"]),
    ("SIL's Latin, Cyrillic, and Greek fonts.", [
        "How can I type IPA symbols?", "How do I use both a single-story and double-story 'a' in italic?",
        "Why don't my diacritics position properly?", "Why is the line spacing so much looser that other fonts?"]),
    ("The SIL Open Font License (OFL-FAQ)", [
        "Can I use this font for...?", "Can I modify the font and then include it in...",
        "If I use the font on a web page do I have to include an acknowledgement?",
        "The full OFL-FAQ.txt is also included in the font package."]),
]

HERE = "Here are a few of the most frequently asked questions specifically regarding Charis SIL:"
FOOTER = ("This guide is from the Charis SIL project version 6.200 and is copyright (c) 1997-2023 SIL International.")

STATE = {
    "intro": "Many questions can be answered by consulting the following FAQ pages. "
             "Here are a few sample questions answered in each FAQ:",
    "nav_open": True,             # the section list above the questions
    "scroll": 0.0,                # the body's scroll, mirrored from ImGui each frame
    "section_gap": 20.0,          # blank space before each question and before the footer
    "faq": [
        {"q": "Why does the font have some Greek characters, but not all?",
         "a": "Although Charis SIL includes some Greek characters, it is not intended to provide general support "
              "for the Greek language. The Greek characters that are included are there to support various "
              "notational systems (linguistic, logical, mathematical). Other fonts, such as Gentium Plus, provide "
              "complete Greek script support."},
        {"q": "Will you add full Greek script support?",
         "a": "We have no plans to do that, however the OFL licensing allows anyone to add Greek support and freely "
              "distribute the font to others. It is even possible to contribute that work back to the project and "
              "share it with others."},
        {"q": "Isn't Charis SIL just a copy of Charter?",
         "a": "Charis SIL is very closely based on the design of Bitstream Charter. However the glyphs were completely "
              "redrawn based only on visual reference to Charter. There are some significant design differences in "
              "the serif structure, proportions, diacritics, and Cyrillic. The design was also adjusted and extended "
              "to cover a much wider range of characters and publishing needs."},
    ],
}


def nav_sections():
    """Rows as (y, x, text) per section, at a fixed pitch; returns the sections and the nav's bottom."""
    sections, y = [], NAV_TOP
    for head, links in NAV:
        rows = [(y, NAV_HEAD_X, head)]
        for link in links:
            y += NAV_PITCH
            rows.append((y, NAV_LINK_X, link))
        sections.append(rows)
        y += NAV_PITCH
    return sections, y


def draw_nav(ox, oy, scroll, view):
    """Outlines for every section, then only the rows inside the body's view."""
    sections, bottom = nav_sections()
    draw_list = imgui.get_window_draw_list()
    for rows in sections:
        head_y, last_y = rows[0][0], rows[-1][0]
        right = max(x + imgui.calc_text_size(text).x for _, x, text in rows) + FRAME_PAD
        rule = head_y + 19
        draw_list.add_rect(ox + FRAME_LEFT, oy + head_y - FRAME_PAD, ox + right, oy + last_y + NAV_PITCH,
                           RULE_COLOR)
        draw_list.add_line(ox + FRAME_LEFT, oy + rule, ox + right, oy + rule, RULE_COLOR)
        draw_list.add_line(ox + NAV_LINK_X - 4, oy + rule, ox + NAV_LINK_X - 4, oy + last_y + NAV_PITCH, RULE_COLOR)
    for rows in sections:
        for y, x, text in rows:
            if scroll <= y + NAV_PITCH and y <= scroll + view:
                imgui.set_cursor_pos((x, y))
                imgui.text(text)
    return bottom


@functools.lru_cache(maxsize=256)
def wrap(text, width):
    """Greedy word wrap, measured in the font ImGui draws with."""
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}" if line else word
        if line and imgui.calc_text_size(trial).x > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line] if line else lines


def paragraph(text):
    """Each line is placed at LINE_PITCH, as the original's lines are."""
    x, y = imgui.get_cursor_pos()
    lines = wrap(text, imgui.get_content_region_available().x)
    for i, line in enumerate(lines):
        imgui.set_cursor_pos((x, y + i * LINE_PITCH))
        imgui.text(line)
    imgui.set_cursor_pos((x, y + len(lines) * LINE_PITCH))


def body():
    ox, oy = imgui.get_cursor_screen_pos()
    scroll = imgui.get_scroll_y()
    STATE["scroll"] = scroll
    y = NAV_TOP
    if STATE["nav_open"]:
        y = draw_nav(ox, oy, scroll, imgui.get_window_height()) + NAV_GAP
    imgui.set_cursor_pos((0, y))
    paragraph(HERE)
    for block in STATE["faq"]:
        imgui.dummy(0, STATE["section_gap"])
        imgui.text(block["q"])
        imgui.dummy(0, HEAD_GAP)
        paragraph(block["a"])
    imgui.dummy(0, STATE["section_gap"])
    paragraph(FOOTER)


def draw():
    imgui.set_cursor_pos((PAD, PAD))
    imgui.set_window_font_scale(TITLE_SCALE)
    imgui.text(TITLE)
    imgui.set_window_font_scale(1.0)
    imgui.dummy(0, TITLE_GAP)
    imgui.text_wrapped(STATE["intro"])
    imgui.dummy(0, INTRO_GAP)
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    with imgui.begin_child("body", 0, BODY_HEIGHT, False):
        body()
    imgui.pop_style_var()
