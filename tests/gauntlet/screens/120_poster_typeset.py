import meltygui_imgui as imgui

TITLE = "Conference poster"
SIZE = (1100, 800)

STATE = {
    "text_scale": 1.0,        # every size on the poster is this times a multiple below
    "main_width": 640,        # width of the poster column, centred in the window
    "show_schedule": True,    # owned by the Schedule collapsing header
    "show_footer": True,
    "sessions": [
        ("09:00 - 09:30", "Doors open, badges and coffee", "Foyer"),
        ("09:30 - 10:15", "Opening keynote: a language that feels like a notebook", "Hall B"),
        ("10:30 - 11:15", "Hot reloading a live window without losing its state", "Room 2"),
        ("11:30 - 12:15", "Designing views that stay simple as they grow", "Room 3"),
        ("13:30 - 14:15", "Panel: when the code is the data", "Hall B"),
        ("15:00 - 15:45", "Lightning talks and closing remarks", "Hall B"),
    ],
}
BREAKS = ("main_width",)  # the pillars stack into one column below about 620 px, and the title wraps

TITLE_TEXT = "MeltyGUI Days 2027: Python Screens That Stay Alive"
SUBTITLE_TEXT = "Three days on live tools, hot-swapped code and the screens that hold them together"
PILLARS = (
    ("Who it is for", "Engineers and designers who build tools for their own work and want a window that reads "
                      "like the code behind it. Bring a laptop and one screen you already use every day."),
    ("What you will learn", "Three days of sessions on state that saves itself, layouts that follow their content, "
                            "and hot-swapped code that keeps the running app alive. Every talk ends with a live demo."),
    ("Where and when", "Hall B of the Lindqvist Centre, 14 to 16 March. Doors open at nine each morning. Badges "
                       "are collected at the foyer desk, and lunch is served on the second floor."),
)
FOOTER_TEXT = ("Register before 14 February at meltygui.example/days. "
               "The first 40 students get a free place and a seat at the lunch table.")
SPARE_SESSIONS = (
    ("16:00 - 16:30", "Open office hours at the Hall B tables", "Hall B"),
    ("16:30 - 17:00", "Demo night: five screens built in an hour", "Foyer"),
    ("17:00 - 17:30", "Closing words and the plan for next year", "Hall B"),
)

TITLE_SIZE = 2.2          # multiples of text_scale
SUBTITLE_SIZE = 1.25
HEADING_SIZE = 1.15
CAPTION_SIZE = 0.9
COLUMN_MIN = 190          # width one pillar needs at text_scale 1.0 before the three stack
GAP = 24                  # between pillars and between a time, title and room
CARD_PAD = 12
CARD_ROUNDING = 6
TOOLBAR_SLIDER_W = 160

BAND = (0.12, 0.30, 0.46, 1.0)
CARD = (0.16, 0.18, 0.23, 1.0)
ACCENT = (0.96, 0.68, 0.26, 1.0)
MUTED = (0.70, 0.76, 0.84, 1.0)


def scaled(multiple):
    imgui.set_window_font_scale(STATE["text_scale"] * multiple)


def text_block(text, multiple=1.0, color=None):
    scaled(multiple)
    if color:
        imgui.push_style_color(imgui.COLOR_TEXT, *color)
    imgui.text_wrapped(text)
    if color:
        imgui.pop_style_color()


def fit_text(text, width):
    if imgui.calc_text_size(text).x <= width:
        return text
    while text and imgui.calc_text_size(text + "...").x > width:
        text = text[:-1]
    return text.rstrip() + "..."


def card(body, width, fill=CARD):
    # Content goes on channel 1, the box on channel 0 is drawn behind it once its height is known.
    # Every item resets the cursor to the indent, so the card's offset is set with indent() by the caller.
    draw_list = imgui.get_window_draw_list()
    left, top = imgui.get_cursor_screen_pos()
    wrap_x = imgui.get_cursor_pos().x + width - CARD_PAD
    draw_list.channels_split(2)
    draw_list.channels_set_current(1)
    imgui.dummy(0, CARD_PAD)
    imgui.indent(CARD_PAD)
    imgui.push_text_wrap_pos(wrap_x)
    body(width - 2 * CARD_PAD)
    imgui.pop_text_wrap_pos()
    imgui.unindent(CARD_PAD)
    imgui.dummy(0, CARD_PAD)
    bottom = imgui.get_cursor_screen_pos().y
    draw_list.channels_set_current(0)
    draw_list.add_rect_filled(left, top, left + width, bottom, fill, CARD_ROUNDING)
    draw_list.channels_merge()
    return imgui.get_cursor_pos().y


def header_body(inner):
    text_block(TITLE_TEXT, TITLE_SIZE)
    text_block(SUBTITLE_TEXT, SUBTITLE_SIZE, MUTED)


def pillar_body(heading, text, inner):
    text_block(heading, HEADING_SIZE, ACCENT)
    text_block(text)


def pillars(width):
    count = 3 if width >= 3 * COLUMN_MIN * STATE["text_scale"] + 2 * GAP else 1
    col_w = (width - (count - 1) * GAP) / count
    left, y = imgui.get_cursor_pos().x, imgui.get_cursor_pos().y
    for start in range(0, len(PILLARS), count):
        row_bottom = y
        for col, (heading, text) in enumerate(PILLARS[start:start + count]):
            offset = col * (col_w + GAP)
            imgui.set_cursor_pos((left, y))
            body = lambda inner, h=heading, t=text: pillar_body(h, t, inner)
            if offset:  # indent(0) means the 21 px default in ImGui, so the first column is not indented
                imgui.indent(offset)
            row_bottom = max(row_bottom, card(body, col_w))
            if offset:
                imgui.unindent(offset)
        y = row_bottom + imgui.get_text_line_height()
    imgui.set_cursor_pos((left, y))


def schedule_body(inner):
    scaled(1.0)
    if not STATE["sessions"]:
        text_block("No sessions announced yet.", CAPTION_SIZE, MUTED)
        return
    left = imgui.get_cursor_pos().x
    time_w = max(imgui.calc_text_size(when).x for when, _, _ in STATE["sessions"]) + GAP
    room_w = max(imgui.calc_text_size(room).x for _, _, room in STATE["sessions"]) + GAP
    title_x, room_x = left + time_w, left + inner - room_w
    for when, title, room in STATE["sessions"]:
        top = imgui.get_cursor_pos().y
        imgui.set_cursor_pos((left, top))
        imgui.push_style_color(imgui.COLOR_TEXT, *ACCENT)
        imgui.text(when)
        imgui.pop_style_color()
        imgui.set_cursor_pos((title_x, top))
        imgui.push_text_wrap_pos(room_x - GAP)
        imgui.text_wrapped(title)
        imgui.pop_text_wrap_pos()
        bottom = imgui.get_cursor_pos().y
        imgui.set_cursor_pos((room_x, top))
        imgui.push_style_color(imgui.COLOR_TEXT, *MUTED)
        imgui.text(room)
        imgui.pop_style_color()
        imgui.set_cursor_pos((left, bottom))


def footer_body(inner):
    scaled(CAPTION_SIZE)
    imgui.push_style_color(imgui.COLOR_TEXT, *MUTED)
    imgui.text(fit_text(FOOTER_TEXT, inner))
    imgui.pop_style_color()


def toolbar():
    imgui.set_next_item_width(TOOLBAR_SLIDER_W)
    _, STATE["text_scale"] = imgui.slider_float("Text size", STATE["text_scale"], 0.6, 1.4)
    imgui.same_line()
    imgui.set_next_item_width(TOOLBAR_SLIDER_W)
    _, STATE["main_width"] = imgui.slider_int("Width", STATE["main_width"], 360, 1040)
    imgui.same_line()
    _, STATE["show_footer"] = imgui.checkbox("Footer", STATE["show_footer"])
    imgui.same_line()
    if imgui.button("Add session"):
        STATE["sessions"].append(SPARE_SESSIONS[len(STATE["sessions"]) % len(SPARE_SESSIONS)])
    imgui.same_line()
    if imgui.button("Remove session") and STATE["sessions"]:
        STATE["sessions"].pop()


def page(width):
    scaled(1.0)
    card(header_body, width, BAND)
    pillars(width)
    scaled(HEADING_SIZE)
    imgui.set_next_item_open(STATE["show_schedule"])
    STATE["show_schedule"], _ = imgui.collapsing_header("Schedule", None)
    if STATE["show_schedule"]:
        card(schedule_body, width)
    if STATE["show_footer"]:
        imgui.dummy(0, imgui.get_text_line_height())
        card(footer_body, width)
    imgui.set_window_font_scale(1.0)


def draw():
    toolbar()
    margin = max(0.0, (imgui.get_content_region_available().x - STATE["main_width"]) / 2)
    imgui.indent(margin)
    with imgui.begin_child("poster", STATE["main_width"], 0, False):
        page(imgui.get_content_region_available().x)
    imgui.unindent(margin)
