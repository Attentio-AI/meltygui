import meltygui_imgui as imgui

TITLE = "Dinner Menu"
SIZE = (800, 720)

# Layout values: change these to tune the menu
CARD_PADDING = 16          # inner margin of the menu card
DISH_GAP = 12              # gap between a dish name and its price
DISH_SPACING = 0.5         # gap between one dish and the next, in text lines
STACK_BELOW = 480          # below this card width the price drops under the name
HEAD_SCALE = 1.25          # section headings, relative to the text scale
TITLE_SCALE = 1.7          # restaurant name, relative to the text scale
CAPTION_SCALE = 0.9        # captions and footer, relative to the text scale
FOOTER_GAP = 1.0           # space between the card and the footer note, in text lines

PAPER = (0.98, 0.96, 0.90, 1.0)
INK = (0.18, 0.15, 0.12, 1.0)
MUTED = (0.45, 0.40, 0.34, 1.0)

# Each section: (heading, key of its open flag and its dish list)
SECTIONS = (("Antipasti", "starters"), ("Pasta and Mains", "mains"), ("Dolci", "desserts"))

STATE = {
    "scale": 1.0,              # text scale of the whole screen
    "width": 560,              # width of the menu card
    "open_starters": True,
    "open_mains": True,
    "open_desserts": True,
    "starters": [
        ("Burrata", "$14", "Creamy burrata, heirloom tomatoes, basil oil and toasted sourdough."),
        ("Octopus", "$16", "Charred octopus on white bean puree with lemon, chili and parsley."),
        ("Beef carpaccio", "$15", "Thin slices of beef, rocket, shaved parmesan and truffle dressing."),
    ],
    "mains": [
        ("Tagliatelle al ragu", "$22", "Slow cooked veal and pork ragu with fresh egg pasta and grana."),
        ("Risotto with saffron", "$21", "Carnaroli rice, saffron from Abruzzo, butter and aged parmesan."),
        ("Sea bass", "$28", "Whole roasted sea bass, fennel salad, olives and blood orange."),
        ("Ribeye", "$34", "Dry aged ribeye from the grill with rosemary potatoes and salsa verde."),
    ],
    "desserts": [
        ("Tiramisu", "$9", "Espresso soaked savoiardi, mascarpone cream and cocoa."),
        ("Panna cotta", "$8", "Vanilla panna cotta with seasonal berries and almond crumble."),
    ],
    "footer": "Prices include tax. A 12% service charge is added for tables of six or more. "
              "Please tell us about any allergies before ordering.",
}

BREAKS = ("width",)


def fit_text(text, max_width):
    """Cut text to max_width, ending in '...' when it does not fit."""
    if imgui.calc_text_size(text).x <= max_width:
        return text
    cut = len(text)
    while cut > 0 and imgui.calc_text_size(text[:cut] + "...").x > max_width:
        cut -= 1
    return text[:cut] + "..."


def dish(name, price, text, card_w):
    price_w = imgui.calc_text_size(price).x
    if card_w < STACK_BELOW:
        imgui.text(fit_text(name, card_w))
        imgui.text(price)
    else:
        start_x = imgui.get_cursor_pos().x
        imgui.text(fit_text(name, card_w - price_w - DISH_GAP))
        imgui.same_line(start_x + card_w - price_w)
        imgui.text(price)
    imgui.push_style_color(imgui.COLOR_TEXT, *MUTED)
    imgui.text_wrapped(text)
    imgui.pop_style_color()


def section(heading, key, card_w):
    open_key = "open_" + key
    imgui.spacing()
    imgui.set_window_font_scale(STATE["scale"] * HEAD_SCALE)
    imgui.set_next_item_open(STATE[open_key])
    STATE[open_key], _ = imgui.collapsing_header(heading, None)
    imgui.set_window_font_scale(STATE["scale"])
    if not STATE[open_key]:
        return
    dishes = STATE[key]
    if not dishes:
        imgui.text_colored("Nothing on the menu this evening.", *MUTED)
        return
    for index, (name, price, text) in enumerate(dishes):
        if index:
            imgui.dummy(0, DISH_SPACING * imgui.get_text_line_height())
        dish(name, price, text, card_w)


def draw():
    scale = STATE["scale"]
    imgui.set_window_font_scale(scale * TITLE_SCALE)
    imgui.text("Trattoria Alba")
    imgui.set_window_font_scale(scale * CAPTION_SCALE)
    imgui.text_colored("Dinner, served 17:00 to 22:30", *MUTED)
    imgui.set_window_font_scale(scale)
    imgui.separator()

    avail = imgui.get_content_region_available()
    card_w = min(STATE["width"], avail.x)
    imgui.set_window_font_scale(scale * CAPTION_SCALE)
    footer_h = imgui.calc_text_size(STATE["footer"], wrap_width=card_w).y
    imgui.set_window_font_scale(scale)
    card_h = max(1, avail.y - footer_h - FOOTER_GAP * imgui.get_text_line_height())

    left = (avail.x - card_w) / 2
    imgui.indent(left)
    imgui.push_style_color(imgui.COLOR_CHILD_BACKGROUND, *PAPER)
    imgui.push_style_color(imgui.COLOR_TEXT, *INK)
    with imgui.begin_child("menu", card_w, card_h, False):
        imgui.indent(CARD_PADDING)
        imgui.dummy(0, CARD_PADDING)
        inner_w = imgui.get_content_region_available().x - CARD_PADDING
        for heading, key in SECTIONS:
            section(heading, key, inner_w)
    imgui.pop_style_color(2)

    imgui.spacing()
    imgui.set_window_font_scale(scale * CAPTION_SCALE)
    imgui.push_text_wrap_pos(imgui.get_cursor_pos().x + card_w)
    imgui.text_colored(STATE["footer"], *MUTED)
    imgui.pop_text_wrap_pos()
    imgui.set_window_font_scale(1.0)
    imgui.unindent(left)
