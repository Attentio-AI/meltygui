import meltygui_imgui as imgui

TITLE = "CUpti_ActivityPCSamplingConfig Struct Reference"
SIZE = (818, 332)

STATE = {
    "fields_open": True,
    "members": [
        ("CUpti_ActivityPCSamplingPeriod", "samplingPeriod"),
        ("uint32_t", "samplingPeriod2"),
        ("uint32_t", "size"),
    ],
    "summary": "This structure defines the pc sampling configuration.",
}

# Window coordinates. Sections flow down the left column, so a closed or shorter section moves what is below it.
LEFT_X = 10
LEFT_W = 306            # column width: the field group is this wide
SUMMARY_W = 380         # the summary wraps here; lower it to wrap sooner
TITLE_X, TITLE_Y = 368, 6
TITLE_H = 46            # title block height, from its top edge
TITLE_SCALE = 1.35      # the title is set larger than the body text
BOX_PAD = 4             # space between a group outline and what it holds
SEE_RIGHT = 284         # right edge of the "See function" group

INTRO_Y = 60
GAP_INTRO = 38          # intro line to the Data Fields group
GAP_HEADING = 15        # "Data Fields" heading to its table
GAP_FIELDS = 24         # field group to "Detailed Description"
GAP_SUMMARY = 14        # heading to summary text
GAP_SEE = 12            # summary to "See function" group
GAP_FIELD_DOC = 25      # "See function" group to "Field Documentation"
TYPE_LEFT = 18          # member rows: the first type is a link at the left, later types end at TYPE_RIGHT
TYPE_RIGHT = 211
NAME_X = 219            # member names start here, or after a long type plus TYPE_GAP
TYPE_GAP = 8
ROW_GAP = 3             # space between member rows

PAGE = (0.98, 0.98, 0.99, 1.0)
INK = (0.10, 0.10, 0.12, 1.0)
LINK = (0.20, 0.31, 0.58, 1.0)
GROUP = (0.62, 0.62, 0.64, 1.0)


def outline(draw_list, origin, x0, y0, x1, y1):
    draw_list.add_rect(origin.x + x0, origin.y + y0, origin.x + x1, origin.y + y1, GROUP)


def link(text):
    imgui.text_colored(text, *LINK)


def wrap_words(text, width):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if line and imgui.calc_text_size(trial).x > width:
            lines.append(line)
            trial = word
        line = trial
    return lines + [line] if line else lines


def title_block(draw_list, origin):
    imgui.set_cursor_pos((TITLE_X, TITLE_Y))
    width = imgui.get_content_region_available().x
    parts = [("[", INK), ("CUPTI Activity API", LINK), ("]", INK)]

    imgui.set_window_font_scale(TITLE_SCALE)
    title_w = imgui.calc_text_size(TITLE).x
    imgui.set_cursor_pos((TITLE_X + (width - title_w) / 2, TITLE_Y))
    imgui.text_colored(TITLE, *INK)
    imgui.set_window_font_scale(1.0)

    part_widths = [imgui.calc_text_size(text).x for text, _ in parts]
    x = TITLE_X + (width - sum(part_widths)) / 2
    for (text, color), part_w in zip(parts, part_widths):
        imgui.set_cursor_pos((x, TITLE_Y + 25))
        imgui.text_colored(text, *color)
        x += part_w

    outline(draw_list, origin, TITLE_X - BOX_PAD, TITLE_Y - BOX_PAD, TITLE_X + width, TITLE_Y + TITLE_H)


def members_rows():
    for index, (kind, name) in enumerate(STATE["members"]):
        if index == 0:
            imgui.set_cursor_pos_x(TYPE_LEFT)
            link(kind)
        else:
            imgui.set_cursor_pos_x(TYPE_RIGHT - imgui.calc_text_size(kind).x)
            imgui.text_colored(kind, *INK)
        type_end = TYPE_LEFT + imgui.calc_text_size(kind).x if index == 0 else TYPE_RIGHT
        imgui.same_line(max(NAME_X, type_end + TYPE_GAP), 0)
        link(name)
        imgui.dummy(0, ROW_GAP)


def fields_heading():
    start = imgui.get_cursor_screen_pos()
    width = imgui.calc_text_size("Data Fields").x
    if imgui.invisible_button("fields_toggle", width, imgui.get_text_line_height()):
        STATE["fields_open"] = not STATE["fields_open"]
    imgui.set_cursor_screen_pos(start)
    imgui.text_colored("Data Fields", *INK)


def left_column(draw_list, origin):
    imgui.set_cursor_pos((LEFT_X, INTRO_Y))
    imgui.text_colored("PC sampling configuration structure.", *INK)
    imgui.same_line(0, 6)
    link("More...")
    imgui.dummy(0, GAP_INTRO)

    with imgui.begin_group():
        fields_heading()
        if STATE["fields_open"] and STATE["members"]:
            imgui.dummy(0, GAP_HEADING)
            members_rows()
    top = imgui.get_item_rect_min()
    bottom = imgui.get_item_rect_max()
    outline(draw_list, origin, LEFT_X - BOX_PAD, top.y - origin.y - BOX_PAD,
            LEFT_X + LEFT_W + BOX_PAD, bottom.y - origin.y + BOX_PAD)
    imgui.dummy(0, GAP_FIELDS)

    imgui.text_colored("Detailed Description", *INK)
    imgui.dummy(0, GAP_SUMMARY)
    for line in wrap_words(STATE["summary"], SUMMARY_W):
        imgui.text_colored(line, *INK)
    imgui.dummy(0, GAP_SEE)

    with imgui.begin_group():
        imgui.text_colored("See function ", *INK)
        imgui.same_line(0, 0)
        link("cuptiActivityConfigurePCSampling")
    top = imgui.get_item_rect_min()
    bottom = imgui.get_item_rect_max()
    outline(draw_list, origin, LEFT_X - BOX_PAD, top.y - origin.y - BOX_PAD,
            SEE_RIGHT, bottom.y - origin.y + BOX_PAD)
    imgui.dummy(0, GAP_FIELD_DOC)

    imgui.text_colored("Field Documentation", *INK)


def draw():
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, 0))
    imgui.set_cursor_pos((0, 0))
    origin = imgui.get_cursor_screen_pos()
    draw_list = imgui.get_window_draw_list()
    draw_list.add_rect_filled(origin.x, origin.y, origin.x + SIZE[0], origin.y + SIZE[1], PAGE)

    title_block(draw_list, origin)
    imgui.set_cursor_pos((LEFT_X, INTRO_Y))
    left_column(draw_list, origin)
    imgui.pop_style_var()
