import meltygui_imgui as imgui

TITLE = "Abyssinica SIL - Documentation"
SIZE = (1041, 522)

MARGIN = 10                  # page margin on every side
PAPER = (0.98, 0.98, 0.99, 1.0)
INK = (0.05, 0.05, 0.05, 1.0)
LINK_INK = (0.04, 0.52, 0.86, 1.0)

TITLE_SCALE = 2.6            # title size, times the 13 px default font
TITLE_BOX = 45               # room the title takes
LINE_BOX = 19                # room one text line takes
TEXT_TOP = 3                 # where a glyph starts inside its line box
PARA_LINE = 23               # pitch of wrapped paragraph lines
ROW_PITCH = 22.4             # pitch of contents rows
TITLE_GAP = 22
PARA_GAP = 19
FOOTER_GAP = 36
BULLET_DX = 12               # bullet centre, left of the row text
BULLET_DY = 9.5
BULLET_R = 2.5

PARAGRAPH = [
    ("This documentation is a set of HTML pages that can be viewed in any modern web browser. "
     "PDF versions of these pages are also provided. This content, plus download links and a contact form, "
     "are available from the ", False),
    ("Abyssinica SIL site", True),
    (".", False),
]
NOTES = [
    ("Additional information is also provided in other project files: ", False),
    ("README.txt", True), (", ", False), ("OFL.txt", True), (", ", False), ("OFL-FAQ.txt", True),
    (", and ", False), ("FONTLOG.txt", True), (".", False),
]
FOOTER = [
    ("This guide is from the ", False), ("Abyssinica SIL project", True),
    (" version 2.201 and is copyright (c) 2000-2023 SIL International.", False),
]

STATE = {
    "intro": "Thank you for your interest in the Abyssinica SIL font. This font supports the broad variety "
             "of writing systems that use the Ethiopic script.",
    "contents": [
        ["About", "Information about this project and SIL International"],
        ["Resources", "Help with installation and use"],
        ["FAQ", "Common questions and answers"],
        ["Design", "History and background of the design"],
        ["Character set support", "Details of Unicode characters that are supported"],
        ["Type Sample", "Type sample demonstrating all the characters in this font"],
        ["Font features", "Using smart font features"],
        ["Support", "How to get additional support"],
        ["Developer information", "How to modify and build the fonts"],
        ["Versions", "Sources for alternate versions"],
        ["Version history", "Complete version history"],
    ],
    "list_indent": 40,       # left edge of the contents list, from the page margin
    "show_notes": True,      # the "Additional information" paragraph
}


def flow(pieces, width):
    """Word-wrap (text, is_link) pieces into lines of (x, word, is_link)."""
    space = imgui.calc_text_size(' ').x
    lines, line, x = [], [], 0.0
    for text, link in pieces:
        for k, part in enumerate(text.split(' ')):
            if k:
                x += space
            if not part:
                continue
            size = imgui.calc_text_size(part).x
            if line and x + size > width:
                lines.append(line)
                line, x = [], 0.0
            line.append((x, part, link))
            x += size
    if line:
        lines.append(line)
    return lines


def reserve(lines, pitch, gap):
    """Take the room of wrapped lines below a gap; returns the top left corner to paint them from."""
    x, y = imgui.get_cursor_screen_pos()
    if not lines:
        return x, y
    height = gap + (len(lines) - 1) * pitch + LINE_BOX
    imgui.dummy(imgui.get_content_region_available().x, height)
    return x, y + gap


def paint(lines, x, y, pitch):
    draw = imgui.get_window_draw_list()
    for i, line in enumerate(lines):
        for dx, word, link in line:
            draw.add_text(x + dx, y + i * pitch + TEXT_TOP, LINK_INK if link else INK, word)


def draw():
    left, top = imgui.get_window_position()
    imgui.get_window_draw_list().add_rect_filled(left, top, left + SIZE[0], top + SIZE[1], PAPER)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, 0))
    imgui.set_cursor_pos((MARGIN, MARGIN))
    width = imgui.get_content_region_available().x

    # Title, at the scaled font
    imgui.set_window_font_scale(TITLE_SCALE)
    x, y = imgui.get_cursor_screen_pos()
    imgui.dummy(width, TITLE_BOX)
    imgui.get_window_draw_list().add_text(x, y, INK, TITLE)
    imgui.set_window_font_scale(1.0)

    lines = flow([(STATE["intro"], False)], width)
    paint(lines, *reserve(lines, PARA_LINE, TITLE_GAP), PARA_LINE)

    lines = flow(PARAGRAPH, width)
    paint(lines, *reserve(lines, PARA_LINE, PARA_GAP), PARA_LINE)

    # Contents list: one row per entry, bullet and wrapped text
    indent = STATE["list_indent"]
    lines, row_starts = [], []
    for name, text in STATE["contents"]:
        row_starts.append(len(lines))
        lines += flow([(name, True), (" - " + text, False)], width - indent)
    x, y = reserve(lines, ROW_PITCH, PARA_GAP)
    paint(lines, x + indent, y, ROW_PITCH)
    draw_list = imgui.get_window_draw_list()
    for start in row_starts:
        draw_list.add_circle_filled(x + indent - BULLET_DX, y + start * ROW_PITCH + BULLET_DY, BULLET_R, INK, 8)

    if STATE["show_notes"]:
        lines = flow(NOTES, width)
        paint(lines, *reserve(lines, PARA_LINE, PARA_GAP), PARA_LINE)

    lines = flow(FOOTER, width)
    paint(lines, *reserve(lines, PARA_LINE, FOOTER_GAP), PARA_LINE)

    imgui.pop_style_var()
