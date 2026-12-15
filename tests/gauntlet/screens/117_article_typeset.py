import meltygui_imgui as imgui

TITLE = "Article reader"
SIZE = (1000, 720)

# Layout: the sidebar's width, the gap beside it and the controls' slider width
SIDEBAR_W = 200
GAP = 8
TOOLBAR_SLIDER_W = 200

# Picture and pull quote
PHOTO_RATIO = 0.4             # picture height as a share of the column width
PHOTO_ROUNDING = 3
PHOTO_COLOR = (0.85, 0.55, 0.25, 1.0)
PHOTO_HILL = (0.55, 0.35, 0.15, 1.0)
QUOTE_BAR = 4
QUOTE_INDENT = 18

# Type sizes as multiples of the reading size (STATE["scale"])
KICKER_SIZE = 0.8
HEADLINE_SIZE = 2.0
BYLINE_SIZE = 0.9
LEAD_SIZE = 1.15
BODY_SIZE = 1.0
HEADING_SIZE = 1.3
CAPTION_SIZE = 0.8
QUOTE_SIZE = 1.5

ACCENT_TEXT = (0.2, 0.45, 0.75, 1.0)
MUTED_TEXT = (0.5, 0.5, 0.56, 1.0)

# Headings shown before the body paragraph with this index
SECTIONS = {1: "Background", 3: "What happens next"}

KICKER = "CITY DESK"
BYLINE = "By Mara Ilic and Tom Okafor, 3 March 2026, 6 min read"
CAPTION = "The Hale Street depot in 2024, looking north over the turntable pit. Photo: Iris Band"
PULL_QUOTE = "The turntable pit stays open to the sky. It was the one thing everybody agreed on."

STATE = {
    "scale": 1.0,        # reading size, applied to every text in the article
    "width": 640,        # width of the article column
    "photo": True,       # picture and caption shown
    "quote": True,       # pull quote shown
    "headline": "Hale Street tram depot to become 400 homes after council vote",
    "lead": ("The city council approved the redevelopment of the old tram depot on Thursday night, ending a "
             "six-year dispute between residents, the transport authority and two developers. Construction "
             "is expected to begin in the spring of next year."),
    "paragraphs": [
        "The depot closed in 2019 when the trams moved to the new Eastern line, and the site has sat behind "
        "a chain-link fence ever since. The plan approved on Thursday includes four hundred homes, a primary "
        "school and a public square built over the old turntable pit, which the council says will be kept as "
        "a visible feature of the design.",
        "Opposition came mostly from residents of the terraces to the north, who argued that the density was "
        "too high for the narrow streets and that the parking allowance would push cars onto roads already "
        "crowded at rush hour. Their petition, signed by more than three thousand people, was discussed for "
        "two hours before the vote.",
        "Under the revised plan, a third of the homes will be sold at a discount to local buyers, and the "
        "developer has agreed to fund a new crossing at the junction with Hale Street. The transport authority "
        "will also keep a freight siding for the bus depot next door, a condition several councillors described "
        "as the decisive point.",
        "Work is scheduled to start in April. The first phase will clear the site and make the boundary wall "
        "safe, then the school and the square will be built before the housing blocks. The council will publish "
        "a progress report every quarter, and the planning committee has asked to see the traffic survey again "
        "in twelve months.",
    ],
    "related": [
        "Council approves new cycle lanes on the river road",
        "Eastern line opens two months early",
        "Parking permits rise again in the north terraces",
        "Interview: the architect behind the depot plan",
    ],
}

# The STATE numbers along which the layout changes abruptly
BREAKS = ("width",)


def fit(text, width):
    """Cut a one-line label to width, ending in '...'."""
    if imgui.calc_text_size(text).x <= width:
        return text
    while text and imgui.calc_text_size(text + "...").x > width:
        text = text[:-1]
    return text + "..."


def block(text, size, scale, color=None):
    """Wrapped text at size times the reading size; the font scale is put back after it."""
    imgui.set_window_font_scale(scale * size)
    if color:
        imgui.push_style_color(imgui.COLOR_TEXT, *color)
    imgui.text_wrapped(text)
    if color:
        imgui.pop_style_color()
    imgui.set_window_font_scale(scale)


def photo(width, scale):
    x, y = imgui.get_cursor_screen_pos()
    height = width * PHOTO_RATIO
    imgui.dummy(width, height)
    draw_list = imgui.get_window_draw_list()
    draw_list.add_rect_filled(x, y, x + width, y + height, PHOTO_COLOR, PHOTO_ROUNDING)
    draw_list.add_triangle_filled(x + width * 0.2, y + height * 0.85,
                                  x + width * 0.5, y + height * 0.3,
                                  x + width * 0.8, y + height * 0.85, PHOTO_HILL)


def pull_quote(text, scale):
    x, y = imgui.get_cursor_screen_pos()
    with imgui.begin_group():
        imgui.indent(QUOTE_INDENT)
        block(text, QUOTE_SIZE, scale)
        imgui.unindent(QUOTE_INDENT)
    height = imgui.get_item_rect_size().y
    imgui.get_window_draw_list().add_rect_filled(x, y, x + QUOTE_BAR, y + height, ACCENT_TEXT)


def draw():
    _, STATE["photo"] = imgui.checkbox("Photo", STATE["photo"])
    imgui.same_line()
    _, STATE["quote"] = imgui.checkbox("Pull quote", STATE["quote"])
    imgui.same_line()
    imgui.set_next_item_width(TOOLBAR_SLIDER_W)
    _, STATE["scale"] = imgui.slider_float("Text size", STATE["scale"], 0.6, 1.6)
    imgui.same_line()
    imgui.set_next_item_width(TOOLBAR_SLIDER_W)
    _, STATE["width"] = imgui.slider_int("Column", STATE["width"], 384, 896)
    imgui.separator()

    scale = STATE["scale"]
    avail = imgui.get_content_region_available().x
    side = STATE["width"] + GAP + SIDEBAR_W <= avail
    column = STATE["width"] if side else min(STATE["width"], avail)

    with imgui.begin_child("article", column, 0):
        block(KICKER, KICKER_SIZE, scale, ACCENT_TEXT)
        block(STATE["headline"], HEADLINE_SIZE, scale)
        block(BYLINE, BYLINE_SIZE, scale, MUTED_TEXT)
        imgui.separator()
        block(STATE["lead"], LEAD_SIZE, scale)
        if STATE["photo"]:
            photo(imgui.get_content_region_available().x, scale)
            block(CAPTION, CAPTION_SIZE, scale, MUTED_TEXT)
        if STATE["quote"]:
            pull_quote(PULL_QUOTE, scale)
        for index, text in enumerate(STATE["paragraphs"]):
            if index in SECTIONS:
                block(SECTIONS[index], HEADING_SIZE, scale)
            block(text, BODY_SIZE, scale)

    if side:
        imgui.same_line()
        with imgui.begin_child("related", SIDEBAR_W, 0, True):
            block("Related", HEADING_SIZE, scale)
            inner = imgui.get_content_region_available().x
            row_height = imgui.get_frame_height()
            for title in STATE["related"]:
                imgui.selectable(fit(title, inner), False, 0, 0, row_height)
            if not STATE["related"]:
                block("No related stories yet.", BODY_SIZE, scale, MUTED_TEXT)
