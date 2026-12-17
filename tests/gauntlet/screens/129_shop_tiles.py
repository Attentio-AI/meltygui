import meltygui_imgui as imgui

TITLE = "Headphones"           # what the screen is
SIZE = (1000, 700)             # the window it is designed for

# Sizes and colours: change these to restyle the whole screen.
FILTER_W = 200                 # sidebar width
TILE_H = 236                   # one product tile: picture, name, price, rating, button
PIC_H = 112                    # picture block height inside a tile
PAD = 8                        # window padding, also the tile inset
SCROLL_W = 14                  # scrollbar width, taken off the grid's usable width
ADD_W = 70                     # width of the Add button
FOOTER_GAP = 16                # space between the last grid row and the footer
TOTAL_PRODUCTS = 48            # the footer's total, not a layout input

MUTED = (0.42, 0.42, 0.47, 1.0)
INK = (0.12, 0.12, 0.15, 1.0)
PRICE_INK = (0.70, 0.18, 0.12, 1.0)
CARD = (1.0, 1.0, 1.0, 1.0)
CARD_EDGE = (0.84, 0.84, 0.88, 1.0)
PICTURE_TINTS = [
    (0.80, 0.86, 0.94, 1.0), (0.94, 0.85, 0.78, 1.0), (0.84, 0.93, 0.85, 1.0),
    (0.90, 0.86, 0.95, 1.0), (0.95, 0.93, 0.80, 1.0), (0.82, 0.91, 0.93, 1.0),
]

BREAKS = ("main_width", "tile_width")

SORTS = ["Popularity", "Price: low to high", "Price: high to low", "Newest", "Top rated"]
RATINGS = ["Any rating", "4 stars and up", "3 stars and up"]

# name, price, rating, reviews. A tile i shows PRODUCTS[i % len(PRODUCTS)].
PRODUCTS = [
    ("Aurora Wireless ANC Headphones", 189.00, 4.6, 412),
    ("Sonic Pro Over-Ear Studio", 249.99, 4.8, 1290),
    ("Pulse Sport Earbuds IPX5", 59.90, 4.2, 88),
    ("Harbor Noise-Cancelling Bluetooth Headset", 139.00, 4.4, 231),
    ("Lumen Open-Ear Clip Headphones", 99.50, 4.1, 57),
    ("Drift Gaming Headset with Mic", 74.99, 4.3, 640),
    ("Atlas Hi-Res Wired Monitor Headphones", 179.00, 4.7, 302),
    ("Nimbus Mini True Wireless Earbuds", 49.95, 4.0, 1024),
    ("Cobalt Studio Reference Cans", 219.00, 4.5, 97),
    ("Echo Kids Safe-Volume Headphones", 34.99, 4.6, 515),
    ("Ember Foldable Travel Over-Ear", 84.00, 4.2, 173),
    ("Quartz Sleep Band Earbuds", 69.90, 3.9, 46),
]

STATE = {
    "description": ("Wireless and wired headphones for commuting, studio work, gaming and sleep. "
                    "Every pair ships with a two year warranty, free returns within 30 days and a "
                    "USB-C charging cable. Filter by brand, price and rating, or sort by popularity. "
                    "All prices include VAT."),
    "brand_open": True,
    "brands": ["Sonic", "Aurora", "Harbor", "Atlas"],
    "brand": "",
    "max_price": 250,
    "min_rating": 0,
    "sort": 0,
    "main_width": 700,         # width of the product region, a child window
    "tile_width": 200,         # tile size
    "gap": 16,                 # gap between tiles, both ways
    "count": 6,                # number of product tiles
}


def fit(text, width):
    # Cut the caption with "..." so it fits one line in the tile.
    if imgui.calc_text_size(text).x <= width:
        return text
    while text and imgui.calc_text_size(text + "...").x > width:
        text = text[:-1]
    return text + "..."


def filters():
    imgui.text("Filters")
    imgui.spacing()
    imgui.set_next_item_open(STATE["brand_open"])
    STATE["brand_open"], _ = imgui.collapsing_header("Brand", None)
    if STATE["brand_open"]:
        if imgui.radio_button("All brands", STATE["brand"] == ""):
            STATE["brand"] = ""
        for name in STATE["brands"]:
            if imgui.radio_button(name, STATE["brand"] == name):
                STATE["brand"] = name
    imgui.spacing()
    imgui.text("Price up to")
    imgui.set_next_item_width(FILTER_W - 2 * PAD)
    _, STATE["max_price"] = imgui.slider_int("##price", STATE["max_price"], 20, 400, "$%d")
    imgui.spacing()
    imgui.text("Rating")
    for i, label in enumerate(RATINGS):
        if imgui.radio_button(label, STATE["min_rating"] == i):
            STATE["min_rating"] = i


def product_tile(draw_list, i, x, y, tile_w):
    name, price, rating, reviews = PRODUCTS[i % len(PRODUCTS)]
    draw_list.add_rect_filled(x, y, x + tile_w, y + TILE_H, CARD, 6)
    draw_list.add_rect(x, y, x + tile_w, y + TILE_H, CARD_EDGE, 6)
    picture = (x + PAD, y + PAD, x + tile_w - PAD, y + PAD + PIC_H)
    draw_list.add_rect_filled(*picture, PICTURE_TINTS[i % len(PICTURE_TINTS)], 4)
    cx, cy = (picture[0] + picture[2]) / 2, (picture[1] + picture[3]) / 2
    draw_list.add_circle_filled(cx, cy, 22, (1.0, 1.0, 1.0, 0.85), 24)
    text_y = y + PAD + PIC_H + 8
    draw_list.add_text(x + PAD, text_y, INK, fit(name, tile_w - 2 * PAD))
    draw_list.add_text(x + PAD, text_y + 20, PRICE_INK, f"${price:.2f}")
    draw_list.add_text(x + PAD, text_y + 38, MUTED, f"Rating {rating:.1f} ({reviews})")
    imgui.set_cursor_screen_pos((x, y))
    imgui.invisible_button(f"tile{i}", tile_w, TILE_H)
    imgui.set_cursor_screen_pos((x + tile_w - PAD - ADD_W, y + TILE_H - PAD - 19))
    imgui.button(f"Add##{i}", ADD_W)


def products():
    tile_w, gap, count = max(1, STATE["tile_width"]), STATE["gap"], STATE["count"]
    usable = STATE["main_width"] - 2 * PAD - SCROLL_W
    cols = max(1, (usable + gap) // (tile_w + gap))
    rows = -(-count // cols)
    grid_h = max(0, rows * (TILE_H + gap) - gap)
    origin = imgui.get_cursor_screen_pos()
    draw_list = imgui.get_window_draw_list()
    for i in range(count):
        col, row = i % cols, i // cols
        product_tile(draw_list, i, origin.x + col * (tile_w + gap), origin.y + row * (TILE_H + gap), tile_w)

    # The footer follows the grid's row count.
    imgui.set_cursor_screen_pos((origin.x, origin.y + grid_h + FOOTER_GAP))
    if count:
        imgui.text_disabled(f"Showing {count} of {TOTAL_PRODUCTS} products")
    else:
        imgui.text_disabled("No products match these filters.")
    imgui.spacing()
    imgui.button("< Previous", 90)
    imgui.same_line()
    imgui.button("Next >", 90)


def draw():
    imgui.set_window_font_scale(1.4)
    imgui.text("Headphones")
    imgui.set_window_font_scale(1.0)
    imgui.text_colored("Home / Audio / Headphones", *MUTED)
    imgui.text_wrapped(STATE["description"])
    imgui.spacing()
    imgui.set_next_item_width(200)
    _, STATE["sort"] = imgui.combo("Sort by", STATE["sort"], SORTS)
    imgui.separator()

    height = max(40, imgui.get_content_region_available().y)
    with imgui.begin_child("filters", FILTER_W, height):
        filters()
    imgui.same_line()
    with imgui.begin_child("products", STATE["main_width"], height):
        products()
