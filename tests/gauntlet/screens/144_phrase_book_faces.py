import meltygui_imgui as imgui

TITLE = "Phrase Book"            # what the screen is
SIZE = (880, 720)               # the window it is designed for

# Layout values: change them here
FOOTER_HEIGHT = 40              # room kept under the phrase list for the footer line
MIN_LIST_HEIGHT = 120
RUN_GAP = 6                     # space between two faces on one line
ROW_GAP = 8                     # space after a phrase, a panel or a section
SECTION_GAP = 12
PANEL_PAD = 8                   # matches the window padding of a child
PHRASE_INDENT = 22              # phrases sit under their section heading
TOTAL_PAGES = 14
SIZES = ("small", "medium", "large")

ACCENT = (0.14, 0.40, 0.68, 1.0)
MUTED = (0.42, 0.45, 0.50, 1.0)
GOLD = (0.86, 0.60, 0.08, 1.0)
RUSSIAN = (0.55, 0.12, 0.14, 1.0)
TIP_BG = (0.93, 0.95, 0.99, 1.0)
INK = (0.12, 0.13, 0.16, 1.0)   # text on the light tip panel

# Icon glyphs: from the "icons" face, see API.md for the names
ICON = {
    "book": "", "comment": "", "star": "", "bell": "",
    "chevron_down": "", "chevron_right": "", "bolt": "",
    "heart": "", "map": "", "cart": "",
}

# Each size of a role is its own face: "bold" + sized("bold") picks bold-small, bold-medium or bold-large
FONTS = {
    "title-small": ("serif-bold", 22), "title-medium": ("serif-bold", 26), "title-large": ("serif-bold", 30),
    "body-small": ("sans", 13), "body-medium": ("sans", 15), "body-large": ("sans", 17),
    "bold-small": ("sans-bold", 13), "bold-medium": ("sans-bold", 15), "bold-large": ("sans-bold", 17),
    "russian-small": ("serif", 13, "cyrillic"), "russian-medium": ("serif", 15, "cyrillic"),
    "russian-large": ("serif", 17, "cyrillic"),
    "pron-small": ("serif-italic", 13), "pron-medium": ("serif-italic", 15), "pron-large": ("serif-italic", 17),
    "caption": ("sans-light", 12),
    "figure": ("mono", 13),
    "icon": ("icons", 15),
    "icon-title": ("icons", 22),
}
FONT = {}
IMAGES = {}
IMAGE = {}

# (key, icon, heading, first page, phrases as (English, note, Russian, pronunciation))
SECTIONS = [
    ("greetings", "comment", "Greetings", 2, [
        ("Good morning", "", "Доброе утро", "DOH-bro-ye OO-tro"),
        ("Hello", "formal", "Здравствуйте", "zdra-STVOO-ye-tye"),
        ("Thank you", "", "Спасибо", "spa-SEE-bo"),
        ("Goodbye", "", "До свидания", "da svi-DAH-nya"),
    ]),
    ("transport", "map", "Getting around", 5, [
        ("Where is the station?", "", "Где вокзал?", "gdye vuh-ZAL"),
        ("How much is a ticket to the centre?", "about 60 RUB", "Сколько стоит билет до центра?",
         "SKOL-ka STO-it bi-LYET do TSEN-tra"),
        ("Please call a taxi.", "", "Вызовите такси, пожалуйста.", "VY-zo-vi-tye tak-SEE, pa-ZHAH-lo-sta"),
    ]),
    ("dining", "heart", "Eating out", 8, [
        ("A table for two, please.", "", "Столик на двоих, пожалуйста.", "STO-lik na dva-EEKH, pa-ZHAH-lo-sta"),
        ("The bill, please.", "", "Счёт, пожалуйста.", "shchot, pa-ZHAH-lo-sta"),
        ("I am vegetarian.", "", "Я вегетарианец.", "ya vi-gi-ta-ree-AH-nyets"),
    ]),
    ("shopping", "cart", "Shopping", 11, [
        ("How much is this?", "", "Сколько это стоит?", "SKOL-ka E-ta STO-it?"),
        ("Do you take cards?", "Visa, Mastercard", "Вы принимаете карты?", "vy pri-ni-MA-ye-tye KAR-ty?"),
        ("Can I try it on?", "", "Можно примерить?", "MOZH-na pree-MYE-rit"),
    ]),
    ("emergencies", "bolt", "Emergencies", 13, [
        ("Help!", "", "Помогите!", "pa-ma-GI-tye"),
        ("Call an ambulance.", "", "Вызовите скорую помощь.", "VY-zo-vi-tye SKO-ru-yu PO-mosh"),
        ("I have lost my passport.", "", "Я потерял паспорт.", "ya pa-tye-ri-AL PAS-part"),
    ]),
]

STATE = {
    "size": "medium",                 # small, medium or large: which declared faces are used
    "show_pronunciation": True,       # the italic line under each Russian phrase
    "open": {"greetings": True, "transport": True, "dining": True, "shopping": False, "emergencies": True},
    "saved": ["Thank you", "Where is the station?", "The bill, please."],
    "tip": "Shop staff and taxi drivers are happy with a short greeting first. Keep small change for buses and "
           "markets, since many small places do not take cards.",
}

# English -> (page, number on the page, Russian), for the saved list
INDEX = {
    english: (page, number, russian)
    for _, _, _, page, phrases in SECTIONS
    for number, (english, _, russian, _) in enumerate(phrases, 1)
}


class face:         # with face("title"): imgui.text("Heading")
    def __init__(self, name):
        self.font = FONT.get(name)

    def __enter__(self):
        if self.font is not None:
            imgui.push_font(self.font)

    def __exit__(self, *exc):
        if self.font is not None:
            imgui.pop_font()


def sized(role):
    return f"{role}-{STATE['size']}"


def metrics(font):
    with face(font):
        return imgui.get_font_size(), imgui.get_text_line_height()


def text_width(font, text):
    with face(font):
        return imgui.calc_text_size(text).x


def draw_text(font, text, colour=None):
    with face(font):
        if colour:
            imgui.text_colored(text, *colour)
        else:
            imgui.text(text)


def text_tail(font, text, colour=None):
    """A run pinned to the right edge of a line, as (width, size, line height, draw)."""
    size, height = metrics(font)
    return text_width(font, text), size, height, lambda: draw_text(font, text, colour)


def line(runs, tail=None):
    """Text runs on one baseline; each run is (font, text, colour) and the faces may differ."""
    left, top = imgui.get_cursor_pos().x, imgui.get_cursor_pos().y
    room = imgui.get_content_region_available().x
    measured = [metrics(font) for font, _, _ in runs]
    big = max([size for size, _ in measured] + ([tail[1]] if tail else []))
    bottom = top
    for i, ((font, text, colour), (size, height)) in enumerate(zip(runs, measured)):
        if i:
            imgui.same_line(0, RUN_GAP)
        y = top + (big - size) * 0.8     # a smaller face sits on the same baseline
        imgui.set_cursor_pos((imgui.get_cursor_pos().x, y))
        draw_text(font, text, colour)
        bottom = max(bottom, y + height)
    if tail:
        width, size, height, draw = tail
        y = top + (big - size) * 0.8
        imgui.set_cursor_pos((left + room - width, y))
        draw()
        bottom = max(bottom, y + height)
    imgui.set_cursor_pos((left, bottom))


def section_header(key, icon, title, page, count):
    opened = STATE["open"][key]
    top = (imgui.get_cursor_pos().x, imgui.get_cursor_pos().y)
    row = metrics(sized("bold"))[1]
    if imgui.invisible_button(f"section-{key}", imgui.get_content_region_available().x, row):
        STATE["open"][key] = not opened
    after = (imgui.get_cursor_pos().x, imgui.get_cursor_pos().y)
    imgui.set_cursor_pos(top)           # the button took the row; the text is painted over it
    chevron = ICON["chevron_down"] if opened else ICON["chevron_right"]
    line([("icon", chevron, MUTED), ("icon", ICON[icon], ACCENT),
          (sized("bold"), title, None), ("caption", f"{count} phrases", MUTED)],
         tail=text_tail("figure", f"p. {page}", MUTED))
    imgui.set_cursor_pos(after)


def phrase_row(page, number, english, note, russian, pron, show_pron):
    saved = english in STATE["saved"]
    runs = [("icon", ICON["comment"], ACCENT), (sized("bold"), english, None)]
    if note:
        runs.append(("caption", note, MUTED))
    line(runs, tail=text_tail("figure", f"{page}.{number}", MUTED))
    second = [(sized("russian"), russian, RUSSIAN)]
    if show_pron:
        second.append((sized("pron"), pron, MUTED))
    line(second)
    if imgui.small_button(("Saved" if saved else "Save") + f"##{english}"):
        if saved:
            STATE["saved"].remove(english)
        else:
            STATE["saved"].append(english)
    imgui.dummy(0, ROW_GAP)


def section(key, icon, title, page, phrases):
    section_header(key, icon, title, page, len(phrases))
    if STATE["open"][key]:
        imgui.indent(PHRASE_INDENT)
        for number, (english, note, russian, pron) in enumerate(phrases, 1):
            phrase_row(page, number, english, note, russian, pron, STATE["show_pronunciation"])
        imgui.unindent(PHRASE_INDENT)
    imgui.dummy(0, SECTION_GAP)


def header():
    line([("icon-title", ICON["book"], ACCENT), (sized("title"), TITLE, None),
          ("caption", "English to Russian, travel edition", MUTED)])
    for choice in SIZES:
        if imgui.radio_button(choice.title(), STATE["size"] == choice):
            STATE["size"] = choice
        imgui.same_line()
    _, STATE["show_pronunciation"] = imgui.checkbox("Pronunciation", STATE["show_pronunciation"])


def saved_section():
    saved = STATE["saved"]
    line([("icon", ICON["star"], GOLD), (sized("bold"), "Saved phrases", None),
          ("caption", f"{len(saved)} kept", MUTED)])
    if not saved:
        with face(sized("body")):
            imgui.text_wrapped("No saved phrases yet. Press Save under a phrase to keep it here.")
    for english in saved:
        if english in INDEX:
            page, number, russian = INDEX[english]
            line([(sized("bold"), english, None), (sized("russian"), russian, RUSSIAN)],
                 tail=text_tail("figure", f"{page}.{number}", MUTED))
    imgui.dummy(0, ROW_GAP)


def tip_panel():
    text = STATE["tip"]
    if not text:
        return
    width = imgui.get_content_region_available().x
    with face(sized("body")):
        body = imgui.calc_text_size(text, wrap_width=width - 2 * PANEL_PAD).y
    height = 2 * PANEL_PAD + metrics(sized("bold"))[1] + body
    imgui.push_style_color(imgui.COLOR_CHILD_BACKGROUND, *TIP_BG)
    imgui.push_style_color(imgui.COLOR_TEXT, *INK)
    imgui.push_style_var(imgui.STYLE_CHILD_ROUNDING, 6.0)
    with imgui.begin_child("tip", width, height, False):
        line([("icon", ICON["bell"], ACCENT), (sized("bold"), "Tip of the day", None)])
        with face(sized("body")):
            imgui.text_wrapped(text)
    imgui.pop_style_var()
    imgui.pop_style_color(2)
    imgui.dummy(0, ROW_GAP)


def footer():
    imgui.separator()
    line([("caption", "Prices and opening hours change: ask locally.", MUTED)],
         tail=text_tail("figure", f"Page 1 of {TOTAL_PAGES}", MUTED))


def draw():
    header()
    imgui.separator()
    height = max(MIN_LIST_HEIGHT, imgui.get_content_region_available().y - FOOTER_HEIGHT)
    with imgui.begin_child("phrases", 0, height, False):
        tip_panel()
        saved_section()
        for key, icon, title, page, phrases in SECTIONS:
            section(key, icon, title, page, phrases)
    footer()
