import meltygui_imgui as imgui

# A stock market board: index tiles, a watchlist with news under each stock,
# collapsible quote lists beside a lead story and the week's earnings.

TITLE = "Markets"
SIZE = (880, 640)

SIZE_KEY = {"Small": "s", "Medium": "m", "Large": "l"}  # STATE["size"] picks the faces ending in its key
SCALED = {                                             # face, then px for small, medium, large
    "name": ("sans-bold", 12, 13, 15),
    "ticker": ("mono", 11, 12, 13),
    "price": ("sans-light", 20, 24, 28),
    "change": ("mono-bold", 11, 12, 13),
    "news": ("sans", 11, 12, 13),
    "heading": ("sans-bold", 13, 14, 16),
}
FONTS = {
    "title": ("serif-bold", 26),
    "caption": ("sans-italic", 12),
    "icon": ("icons", 15),
    **{f"{name}_{key}": (face_name, px) for name, (face_name, *pxs) in SCALED.items() for key, px in zip("sml", pxs)},
}
FONT = {}
IMAGES = {}
IMAGE = {}

STATE = {
    "size": "Medium",
    "active_open": True,
    "gainers_open": False,
    "losers_open": False,
    "watchlist": ["APXS", "HLCB", "NWEN", "VNCH"],
    "lede": (
        "Apex Systems raised its full-year revenue outlook after cloud subscriptions beat forecasts for a third "
        "straight quarter, and said margins should widen in the second half as hiring slows. Three brokers lifted "
        "their price targets within the hour, though two warned that currency headwinds could weigh on the next report."
    ),
}

STOCKS = [
    {"name": "Apex Systems", "ticker": "APXS", "price": 184.25, "change": 2.14, "pct": 1.18,
     "sector": "Software", "volume": "4.2M",
     "news": "Raised full-year guidance after cloud revenue beat; analysts lift targets."},
    {"name": "Northwind Energy", "ticker": "NWEN", "price": 42.80, "change": -0.96, "pct": -2.19,
     "sector": "Energy", "volume": "9.8M",
     "news": "Gas output fell in the quarter as two pipeline maintenance windows ran long."},
    {"name": "Halcyon Bio", "ticker": "HLCB", "price": 17.35, "change": 0.62, "pct": 3.71,
     "sector": "Biotech", "volume": "12.5M",
     "news": "Phase 2 trial met its primary endpoint; a partner review is due next month."},
    {"name": "Meridian Rail", "ticker": "MRRL", "price": 96.40, "change": -0.18, "pct": -0.19,
     "sector": "Transport", "volume": "1.7M",
     "news": "Freight volumes were flat year on year; the dividend was held at last quarter's level."},
    {"name": "Coastal Foods", "ticker": "CSTF", "price": 58.12, "change": 0.07, "pct": 0.12,
     "sector": "Consumer", "volume": "2.3M",
     "news": "Private label grew faster than brands; management kept its margin range."},
    {"name": "Vantage Chips", "ticker": "VNCH", "price": 211.90, "change": -4.85, "pct": -2.24,
     "sector": "Semis", "volume": "6.6M",
     "news": "Wafer orders softened for a second week; the sector sold off at the open."},
]
BY_TICKER = {s["ticker"]: s for s in STOCKS}
INDICES = [("S&P 500", "5,482.10", 46.02, 0.84), ("NASDAQ", "17,904.31", -38.77, -0.22),
           ("DOW", "39,118.86", 212.40, 0.55)]
EARNINGS = [("Tue 18", "Halcyon Bio", "before open"), ("Wed 19", "Meridian Rail", "after close"),
            ("Thu 20", "Vantage Chips", "after close")]

UP = (0.36, 0.80, 0.52, 1.0)
DOWN = (0.93, 0.38, 0.36, 1.0)
INK = (0.93, 0.94, 0.96, 1.0)
MUTED = (0.58, 0.63, 0.70, 1.0)
ACCENT = (0.99, 0.78, 0.30, 1.0)
PANEL = (0.13, 0.15, 0.19, 1.0)
LOGO = (0.22, 0.32, 0.52, 1.0)

PAD = 10              # inner padding of a card
CARD_ROUNDING = 6.0
GAP = 12              # between columns and tiles
RIGHT_W = 300         # the stories column
RADIO_W = 230         # the size picker, right aligned in the header
ICON_BOLT = ""
ICON_UP = ""
ICON_DOWN = ""


class face:
    def __init__(self, name):
        self.font = FONT.get(name)

    def __enter__(self):
        if self.font is not None:
            imgui.push_font(self.font)

    def __exit__(self, *exc):
        if self.font is not None:
            imgui.pop_font()


def texture(name):
    return IMAGE.get(name, 0)


def sized(name):
    """The declared face of this family at the chosen size."""
    return f"{name}_{SIZE_KEY.get(STATE['size'], 'm')}"


def measure(parts):
    """Width, line height and font size of each run, in its own face."""
    out = []
    for key, text, _ in parts:
        with face(key):
            out.append((imgui.calc_text_size(text).x, imgui.get_text_line_height(), imgui.get_font_size()))
    return out


def runs_size(parts):
    """(width, height) of runs that share one baseline."""
    metrics = measure(parts)
    big = max(m[2] for m in metrics)
    width = sum(m[0] for m in metrics)
    height = max(m[1] + (big - m[2]) * 0.8 for m in metrics)
    return width, height


def runs_at(parts, x, y):
    """Paints runs on one baseline, each run moved down by its size gap to the largest run times 0.8."""
    dl = imgui.get_window_draw_list()
    big = max(m[2] for m in measure(parts))
    for key, text, col in parts:
        with face(key):
            dl.add_text(x, y + (big - imgui.get_font_size()) * 0.8, imgui.get_color_u32_rgba(*col), text)
            x += imgui.calc_text_size(text).x


def runs(parts):
    """Paints runs at the cursor and takes their box in the layout."""
    x, y = imgui.get_cursor_screen_pos()
    width, height = runs_size(parts)
    runs_at(parts, x, y)
    imgui.dummy(width, height)


class panel:
    """A background behind its content, sized to fit it: a card or a tile."""

    def __init__(self, fill, width):
        self.fill, self.width = fill, width

    def __enter__(self):
        self.dl = imgui.get_window_draw_list()
        self.x, self.y = imgui.get_cursor_screen_pos()
        self.dl.channels_split(2)
        self.dl.channels_set_current(1)
        imgui.set_cursor_screen_pos((self.x + PAD, self.y + PAD))
        imgui.begin_group()
        cursor_x, _ = imgui.get_cursor_pos()
        imgui.push_text_wrap_pos(cursor_x + self.width - 2 * PAD)
        return self

    def __exit__(self, *exc):
        imgui.pop_text_wrap_pos()
        imgui.dummy(self.width - PAD, PAD)
        imgui.end_group()
        bottom = imgui.get_item_rect_max().y
        self.dl.channels_set_current(0)
        self.dl.add_rect_filled(self.x, self.y, self.x + self.width, bottom,
                                imgui.get_color_u32_rgba(*self.fill), CARD_ROUNDING)
        self.dl.channels_merge()


def header():
    x0, y0 = imgui.get_cursor_screen_pos()
    width = imgui.get_content_region_available().x
    title = [("icon", ICON_BOLT, ACCENT), ("title", "  " + TITLE, INK)]
    title_h = runs_size(title)[1]
    runs_at(title, x0, y0)
    # The size picker sits on the title's line, right aligned.
    imgui.set_cursor_screen_pos((x0 + width - RADIO_W, y0 + (title_h - imgui.get_frame_height()) / 2))
    for i, label in enumerate(SIZE_KEY):
        if i:
            imgui.same_line(0, 8)
        if imgui.radio_button(label, STATE["size"] == label):
            STATE["size"] = label
    imgui.set_cursor_screen_pos((x0, y0))
    imgui.dummy(width, title_h)
    runs([("caption", "Equities, as of 16:24 ET, 15 Dec 2026", MUTED)])
    imgui.spacing()


def index_tiles(width):
    tile_w = (width - 2 * GAP) / 3
    x0, y0 = imgui.get_cursor_screen_pos()
    bottom = y0
    for i, (name, value, change, pct) in enumerate(INDICES):
        imgui.set_cursor_screen_pos((x0 + i * (tile_w + GAP), y0))
        col = UP if change >= 0 else DOWN
        with panel(PANEL, tile_w):
            runs([("caption", name, MUTED)])
            runs([(sized("price"), value, INK)])
            runs([("icon", ICON_UP if change >= 0 else ICON_DOWN, col),
                  (sized("change"), f" {change:+.2f} ({pct:+.2f}%)", col)])
        bottom = max(bottom, imgui.get_item_rect_max().y)
    imgui.set_cursor_screen_pos((x0, bottom))
    imgui.spacing()


def stock_row(s, news):
    """Logo, name and sector on the left, price and move on the right, the news line under."""
    x0, y0 = imgui.get_cursor_screen_pos()
    width = imgui.get_content_region_available().x
    name = [(sized("name"), s["name"], INK), (sized("ticker"), "  " + s["ticker"], MUTED)]
    detail = [("caption", f"{s['sector']}, vol {s['volume']}", MUTED)]
    price = [(sized("price"), f"{s['price']:.2f}", INK)]
    col = UP if s["change"] >= 0 else DOWN
    move = [("icon", ICON_UP if s["change"] >= 0 else ICON_DOWN, col),
            (sized("change"), f" {s['change']:+.2f} ({s['pct']:+.2f}%)", col)]
    name_w, name_h = runs_size(name)
    detail_w, detail_h = runs_size(detail)
    price_w, price_h = runs_size(price)
    move_w, move_h = runs_size(move)
    height = max(name_h + detail_h, price_h + move_h)

    dl = imgui.get_window_draw_list()
    dl.add_rect_filled(x0, y0, x0 + height, y0 + height, imgui.get_color_u32_rgba(*LOGO), 4.0)
    with face(sized("heading")):
        letter = s["ticker"][0]
        letter_w = imgui.calc_text_size(letter).x
        dl.add_text(x0 + (height - letter_w) / 2, y0 + (height - imgui.get_text_line_height()) / 2,
                    imgui.get_color_u32_rgba(*INK), letter)
    text_x = x0 + height + GAP
    runs_at(name, text_x, y0)
    runs_at(detail, text_x, y0 + name_h)
    runs_at(price, x0 + width - price_w, y0)
    runs_at(move, x0 + width - move_w, y0 + price_h)
    imgui.dummy(width, height)

    if news:
        imgui.indent(height + GAP)
        with face(sized("news")):
            imgui.text_wrapped(s["news"])
        imgui.unindent(height + GAP)
    imgui.spacing()
    imgui.separator()


def section(label, key):
    imgui.set_next_item_open(STATE[key])
    with face(sized("heading")):
        STATE[key], _ = imgui.collapsing_header(label, None)
    return STATE[key]


def watchlist_section():
    if not section("Watchlist", "active_open"):
        return
    stocks = [BY_TICKER[t] for t in STATE["watchlist"] if t in BY_TICKER]
    if not stocks:
        with face("caption"):
            imgui.text_wrapped("No stocks on the watchlist yet.")
    for s in stocks:
        stock_row(s, news=True)


def movers_section(key, label, stocks):
    if not section(label, key):
        return
    for s in stocks:
        stock_row(s, news=False)


def stories(width):
    with panel(PANEL, width):
        with face("caption"):
            imgui.text("LEAD STORY")
        with face(sized("heading")):
            imgui.text("Apex Systems lifts outlook")
        with face(sized("news")):
            imgui.text_wrapped(STATE["lede"] or "No lead story today.")
        with face("caption"):
            imgui.text("Reuters, 16:02 ET")
    imgui.spacing()
    with panel(PANEL, width):
        with face(sized("heading")):
            imgui.text("Earnings this week")
        for day, company, when in EARNINGS:
            runs([(sized("ticker"), day + "  ", MUTED), (sized("name"), company, INK)])
            with face("caption"):
                imgui.text_wrapped(when)


def draw():
    header()
    avail = imgui.get_content_region_available()
    index_tiles(avail.x)

    avail = imgui.get_content_region_available()
    left_w = avail.x - RIGHT_W - GAP
    with imgui.begin_child("quotes", left_w, avail.y, False):
        watchlist_section()
        movers_section("gainers_open", "Top gainers", sorted(STOCKS, key=lambda s: -s["pct"])[:3])
        movers_section("losers_open", "Top losers", sorted(STOCKS, key=lambda s: s["pct"])[:3])
    imgui.same_line(0, GAP)
    with imgui.begin_child("stories", RIGHT_W, avail.y, False):
        stories(imgui.get_content_region_available().x)
