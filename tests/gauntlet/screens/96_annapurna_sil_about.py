import meltygui_imgui as imgui

TITLE = "Annapurna SIL - About"
SIZE = (1095, 992)
STATE = {
    "main_width": 1079,         # the main region, a child window; its text wraps at its width less the padding
    "priorities": [
        "New additions to [The Unicode Standard]",
        "Requests from language communities using the fonts",
        "Needs of the linguistic and academic community",
    ],
    "show_footer": True,
}

# Sizes, in pixels. Scales are of the 13 px default font.
TITLE_SCALE = 2.2
HEADING_SCALE = 1.6
TITLE_GAP = (0, 12)         # space above and below the title
HEADING_GAP = (4, 5)        # space above and below a heading
PARA_GAP = 8                # space after a paragraph; the wider font wraps two more lines than the original
LIST_INDENT = 40
BULLET_AT = 28              # bullet centre, from the left of the content
BULLET_RADIUS = 2.5
PAGE_PAD = (2, 0)           # padding of the main region, so its text starts at x 10
ITEM_SPACING = (8, 3)       # a text line is 13 px high, so lines sit 16 px apart
SPLITTER_WIDTH = 6
MIN_MAIN_WIDTH = 200

TEXT = (0.92, 0.92, 0.92, 1.0)
STRONG = (1.0, 1.0, 1.0, 1.0)
LINK = (0.30, 0.65, 0.95, 1.0)
GREY = (0.55, 0.55, 0.58, 1.0)

# Inline markup in a paragraph: [link], {strong}.
MARKS = {"[": LINK, "{": STRONG, "]": None, "}": None}


def words(markup, base):
    """(word, colour, space before it): one entry per word, so a paragraph can wrap anywhere."""
    out, colour, space, word = [], base, False, ""
    for ch in markup + " ":
        if ch in " []{}":
            if word:
                out.append((word, colour, space))
                word, space = "", False
            if ch == " ":
                space = True
            elif ch in MARKS:
                colour = MARKS[ch] or base
        else:
            word += ch
    return out


def paragraph(markup, base=TEXT):
    """Words side by side, wrapped at the region's right edge. A run of one colour is one text item."""
    items = words(markup, base)
    left = imgui.get_cursor_pos_x()
    right = left + imgui.get_content_region_available().x
    x, line_start, i = left, True, 0

    def joined(a, b):
        text = ""
        for n in range(a, b):
            word, _, space = items[n]
            text += " " * (space and (n > a or not line_start)) + word
        return text

    while i < len(items):
        colour = items[i][1]
        end = i + 1
        while end < len(items) and items[end][1] == colour and x + imgui.calc_text_size(joined(i, end + 1)).x <= right:
            end += 1
        text = joined(i, end)
        width = imgui.calc_text_size(text).x
        if not line_start and x + width > right:
            line_start, x = True, left      # the run does not fit after the text before it: next line
            continue
        if not line_start:
            imgui.same_line(x, 0)
        imgui.text_colored(text, *colour)
        x += width
        line_start, i = False, end


def heading(text, scale, gap):
    imgui.dummy(0, gap[0])
    imgui.set_window_font_scale(scale)
    imgui.text(text)
    imgui.set_window_font_scale(1.0)
    imgui.dummy(0, gap[1])


def bullets(items, gap):
    for markup in items:
        at = imgui.get_cursor_screen_pos()
        imgui.get_window_draw_list().add_circle_filled(at.x + BULLET_AT, at.y + 7, BULLET_RADIUS, imgui.get_color_u32_rgba(*TEXT), 8)
        imgui.indent(LIST_INDENT)
        paragraph(markup)
        imgui.unindent(LIST_INDENT)
        if gap:
            imgui.dummy(0, gap)


def page():
    heading(TITLE, TITLE_SCALE, TITLE_GAP)
    heading("About this project", HEADING_SCALE, HEADING_GAP)
    paragraph("This project is intended to provide a free and open font family for all current languages and writing "
              "systems that use the Devanagari script. It also includes a large set of ligatures useful for linguistics "
              "and literacy work. Smart font routines automatically produce these ligatures. In addition, user-selectable "
              "features are included to choose variant characters or ligatures.")
    imgui.dummy(0, PARA_GAP)
    paragraph("For more information on the visual characteristics of the font family see [Design].")
    imgui.dummy(0, PARA_GAP)
    paragraph("For a complete list of characters included in Annapurna, see [Character Set Support].")
    imgui.dummy(0, PARA_GAP)
    paragraph("For variant glyphs and features supported in Akatab, see [Font Features].")
    imgui.dummy(0, PARA_GAP)

    heading("Future plans", HEADING_SCALE, HEADING_GAP)
    paragraph("These fonts are actively maintained and improved, and recent changes to their development process will "
              "enable more frequent releases.")
    imgui.dummy(0, PARA_GAP)
    paragraph("The highest priorities for future additions and enhancements are mainly driven by:")
    bullets(STATE["priorities"], 0)
    imgui.dummy(0, PARA_GAP)
    paragraph("Please send us your requests using the [form on the font website]. If you are interested in helping us "
              "make the fonts better see the [Developer] page.")
    imgui.dummy(0, PARA_GAP)

    heading("Announcement list", HEADING_SCALE, HEADING_GAP)
    paragraph("If you wish to receive announcements about updates to any of our SIL fonts, please subscribe to our "
              "[SIL Font News Announcement List]. This is an announcement-only list with messages approximately once a "
              "month. It does not allow any discussion.")
    imgui.dummy(0, PARA_GAP)
    paragraph("You can subscribe using either of the two following options.")
    imgui.dummy(0, PARA_GAP)
    bullets([
        "If you use a Google profile and join the group, you will be able to access the group and control your "
        "subscription and notification options with a web browser. Make sure you are logged in to your Google profile "
        "and go to the [SIL Font News Google Group]. Click on {Join group}.",
        "If you would rather not use a Google profile, you can subscribe any email address by sending a message to "
        "[sil-font-news+subscribe@groups.sil.org] and following the instructions you get in the confirmation message.",
    ], PARA_GAP)
    paragraph("Our font announcements are also available through Twitter [@silfonts].")
    imgui.dummy(0, PARA_GAP)

    heading("Supporting the project", HEADING_SCALE, HEADING_GAP)
    paragraph("These fonts are provided at no cost, however they are expensive to produce and maintain. Please consider "
              "donating to SIL's font development efforts to support future development. Go to [SIL's Give Direct page] "
              "and designate your gift for {Scripts & Fonts}. {Thank you!}")
    imgui.dummy(0, PARA_GAP)

    heading("About SIL International", HEADING_SCALE, HEADING_GAP)
    paragraph("[SIL International] is a global, faith-based nonprofit that works with local communities around the world "
              "to develop language solutions that expand possibilities for a better life.")
    imgui.dummy(0, PARA_GAP)
    paragraph("We are involved in approximately 1,350 active language projects in 104 countries. These projects impact "
              "more than 1.1 billion people within 1,600 local communities. SIL's work brings together more than 4,300 "
              "staff from 89 countries who work alongside thousands more local partners and community volunteers "
              "worldwide. Our services are available without regard to religious belief, political ideology, gender, "
              "race or ethnic background.")
    imgui.dummy(0, PARA_GAP)
    paragraph("Our Vision: We long to see people flourishing in community using the languages they value most.")
    imgui.dummy(0, PARA_GAP)
    paragraph("Our Mission: Inspired by God's love, we advocate, build capacity, and work with local communities to apply "
              "language expertise that advances meaningful development, education, and engagement with Scripture.")
    imgui.dummy(0, PARA_GAP)
    paragraph("[SIL Language Technology] supports these activities by developing [software], [fonts], and "
              "[keyboard technologies].")
    if STATE["show_footer"]:
        imgui.dummy(0, PARA_GAP)
        paragraph("This guide is from the [Annapurna SIL project] version 2.000 and is copyright © 1997-2023 SIL "
                  "International.", GREY)


def main_region():
    """The main region is a child window of STATE's width. Its right edge is a strip to drag the width with."""
    left, top = imgui.get_cursor_pos_x(), imgui.get_cursor_pos_y()
    height = imgui.get_content_region_available().y
    width = STATE["main_width"]
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, PAGE_PAD)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, ITEM_SPACING)
    with imgui.begin_child("main", width, height, False, imgui.WINDOW_NO_SCROLLBAR):
        page()
    imgui.pop_style_var(2)
    imgui.set_cursor_pos((left + width - SPLITTER_WIDTH, top))
    imgui.invisible_button("main width", SPLITTER_WIDTH, height)
    if imgui.is_item_active():
        STATE["main_width"] = max(MIN_MAIN_WIDTH, STATE["main_width"] + int(imgui.get_io().mouse_delta.x))


def draw():
    main_region()
