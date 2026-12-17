import meltygui_imgui as imgui

TITLE = "Inventory"
SIZE = (980, 700)

FONTS = {"title": ("serif-bold", 24), "body": ("sans", 14), "small": ("sans-condensed", 12)}
FONT = {}
IMAGES = {"cover": (640, 160), "avatar": (96, 96), "sheet": (256, 256)}  # the sheet is 4 x 4 icons
IMAGE = {}

# Layout values, change them here.
LEFT_W = 290            # width of the portrait and loot column
GAP = 12                # gap between columns
ICON_GAP = 6            # gap between bag slots
SHEET_TILES = 4         # icons per row and column in the sheet
DETAIL_ICON = 112       # size of the selected item's picture
FAN_SIZE = 72           # size of one loot card in the fan
BANNER_CAPTION_H = 30   # height of the dark bar painted over the banner's lower edge

WHITE = (1.0, 1.0, 1.0, 1.0)
DIM = (0.45, 0.45, 0.5, 1.0)
GOLD = (0.95, 0.8, 0.3, 1.0)
SLOT_BG = (0.09, 0.1, 0.13, 1.0)
SHADE = (0.0, 0.0, 0.0, 0.55)
RARITY = [(0.72, 0.72, 0.72, 1.0), (0.35, 0.8, 0.35, 1.0), (0.35, 0.55, 1.0, 1.0), (0.75, 0.4, 0.95, 1.0)]
RARITY_NAME = ["Common", "Uncommon", "Rare", "Epic"]

STATS = [("Strength", "14"), ("Agility", "17"), ("Ward", "9"), ("Carry", "42 / 60")]

STATE = {
    "show_banner": True,
    "banner_h": 112,        # px; 0 hides the banner too
    "portrait_size": 96,    # px
    "corner": 16.0,         # rounding of the portrait's corners
    "slot_size": 56,        # px; the bag's column count follows the width
    "bag_height": 230,      # px of the scrolling bag
    "fan_overlap": 34,      # px each loot card is shifted from the one before
    "front": 0,             # which loot card is in front
    "stats_open": True,
    "selected": 0,          # index into items
    "gold": 1240,
    "lore": (
        "Mira Ashgrove came up through the ash roads of the Vault after the eruption. "
        "She carries what the settlement cannot spare and returns with what it needs, "
        "and the quartermasters have stopped asking where the rest of it goes."
    ),
    "items": [
        {"name": "Ember Blade", "tile": (0, 0), "rarity": 2, "count": 1,
         "desc": "A short sword that stays warm in the hand. Its edge holds heat and gives a second burn to anything it cuts."},
        {"name": "Ashen Helm", "tile": (1, 0), "rarity": 1, "count": 1,
         "desc": "Grey iron riveted over a leather liner. It rings when struck and keeps the ash out of the eyes."},
        {"name": "Frost Charm", "tile": (2, 0), "rarity": 2, "count": 1,
         "desc": "A cold blue stone on a cord. It frosts the air around its wearer for a few breaths after a hit."},
        {"name": "Health Draught", "tile": (3, 0), "rarity": 0, "count": 5,
         "desc": "A red tonic in a stoppered flask. Restores a modest amount of health over three seconds."},
        {"name": "Iron Shield", "tile": (0, 1), "rarity": 0, "count": 1,
         "desc": "A round shield with a dented boss. Heavy, reliable, and no one will look twice at it."},
        {"name": "Moon Amulet", "tile": (1, 1), "rarity": 3, "count": 1,
         "desc": "Silver worked in a crescent. Its light grows with the phases of the moon, and it hums when a ward is near."},
        {"name": "Runed Boots", "tile": (2, 1), "rarity": 1, "count": 1,
         "desc": "Soft boots stitched with runes that step lightly over broken stone."},
        {"name": "Lantern", "tile": (3, 1), "rarity": 0, "count": 1,
         "desc": "A brass lantern with a horn shutter. Burns oil for about an hour."},
        {"name": "Storm Bow", "tile": (0, 2), "rarity": 3, "count": 1,
         "desc": "A yew bow strung with lightning-blackened sinew. Each arrow crackles on release."},
        {"name": "Map Fragment", "tile": (1, 2), "rarity": 0, "count": 1,
         "desc": "Half a map of the lower galleries. The other half is said to be held by a merchant in the east."},
        {"name": "Gold Ring", "tile": (2, 2), "rarity": 2, "count": 1,
         "desc": "A plain band with a worn seal. Engraved inside with a name that has been scratched out."},
        {"name": "Dragon Scale", "tile": (3, 2), "rarity": 3, "count": 2,
         "desc": "A scale as wide as a palm, still faintly warm. Smiths pay well for it and ask no questions about its source."},
    ],
}


class face:  # with face("title"): imgui.text("Heading")
    def __init__(self, name):
        self.font = FONT.get(name)

    def __enter__(self):
        if self.font is not None:
            imgui.push_font(self.font)

    def __exit__(self, *exc):
        if self.font is not None:
            imgui.pop_font()


def texture(name):  # 0 where no pictures were loaded: the picture's box stays, empty
    return IMAGE.get(name, 0)


def col(rgba):
    return imgui.get_color_u32_rgba(*rgba)


def tile_uv(c, r):  # the part of the sheet that holds icon (c, r)
    n = SHEET_TILES
    return ((c / n, r / n), ((c + 1) / n, (r + 1) / n))


def cover_uv(iw, ih, w, h):  # crop a picture to the frame's shape, centred
    s = max(w / iw, h / ih)
    span_u, span_v = (w / s) / iw, (h / s) / ih
    u0, v0 = (1 - span_u) / 2, (1 - span_v) / 2
    return ((u0, v0), (u0 + span_u, v0 + span_v))


def picture(name, x, y, w, h, uv=((0, 0), (1, 1)), rounding=0.0):
    dl = imgui.get_window_draw_list()
    (u0, v0), (u1, v1) = uv
    if rounding > 0:
        dl.add_image_rounded(texture(name), (x, y), (x + w, y + h), (u0, v0), (u1, v1), col(WHITE),
                             rounding, imgui.DRAW_ROUND_CORNERS_ALL)
    else:
        dl.add_image(texture(name), (x, y), (x + w, y + h), (u0, v0), (u1, v1), col(WHITE))


def banner():
    w, h = imgui.get_content_region_available().x, STATE["banner_h"]
    x, y = imgui.get_cursor_screen_pos()
    dl = imgui.get_window_draw_list()
    picture("cover", x, y, w, h, cover_uv(*IMAGES["cover"], w, h))
    dl.add_rect_filled(x, y + h - BANNER_CAPTION_H, x + w, y + h, col(SHADE))
    with face("title"):
        dl.add_text(x + 12, y + h - BANNER_CAPTION_H + 2, col(WHITE), "Ashfall Vault")
    imgui.dummy(w, h)
    imgui.spacing()


def portrait(item_count):
    size = STATE["portrait_size"]
    x, y = imgui.get_cursor_screen_pos()
    picture("avatar", x, y, size, size, rounding=STATE["corner"])
    imgui.get_window_draw_list().add_rect(x, y, x + size, y + size, col(GOLD), STATE["corner"],
                                          imgui.DRAW_ROUND_CORNERS_ALL, 2)
    imgui.dummy(size, size)
    imgui.same_line(0, GAP)
    with imgui.begin_group():
        with face("title"):
            imgui.text("Mira Ashgrove")
        imgui.text_disabled("Ranger, level 14")
        imgui.spacing()
        imgui.progress_bar(0.64, (imgui.get_content_region_available().x, 0), "XP 640 / 1000")
        imgui.text_disabled(f"{item_count} items carried")


def stats():
    imgui.set_next_item_open(STATE["stats_open"])
    STATE["stats_open"], _ = imgui.collapsing_header("Stats", None)
    if not STATE["stats_open"]:
        return
    if imgui.begin_table("stats", 2, 0):
        for label, value in STATS:
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.text(label)
            imgui.table_next_column()
            imgui.text(value)
        imgui.end_table()


def fan(items):
    if not items:
        return
    n, ov = len(items), STATE["fan_overlap"]
    front = min(STATE["front"], n - 1)
    ox, oy = imgui.get_cursor_screen_pos()
    dl = imgui.get_window_draw_list()
    order = [i for i in range(n) if i != front] + [front]  # the front card is drawn and hit last
    for i in order:
        x = ox + i * ov
        imgui.set_cursor_screen_pos((x, oy))
        if imgui.invisible_button(f"loot{i}", FAN_SIZE, FAN_SIZE):
            STATE["front"] = i
        picture("sheet", x, oy, FAN_SIZE, FAN_SIZE, tile_uv(*items[i]["tile"]), 6)
        dl.add_rect(x, oy, x + FAN_SIZE, oy + FAN_SIZE, col(GOLD if i == front else DIM), 6, 0, 2)
    imgui.set_cursor_screen_pos((ox, oy))
    imgui.dummy(FAN_SIZE + ov * (n - 1), FAN_SIZE)


def bag(items, selected):
    size, step = STATE["slot_size"], STATE["slot_size"] + ICON_GAP
    avail = imgui.get_content_region_available().x
    cols = max(1, int((avail + ICON_GAP) // step))
    ox, oy = imgui.get_cursor_screen_pos()
    dl = imgui.get_window_draw_list()
    for i, item in enumerate(items):
        x, y = ox + (i % cols) * step, oy + (i // cols) * step
        imgui.set_cursor_screen_pos((x, y))
        if imgui.invisible_button(f"slot{i}", size, size):
            STATE["selected"] = i
        dl.add_rect_filled(x, y, x + size, y + size, col(SLOT_BG), 6)
        picture("sheet", x + 4, y + 4, size - 8, size - 8, tile_uv(*item["tile"]), 4)
        dl.add_rect(x, y, x + size, y + size, col(GOLD if i == selected else RARITY[item["rarity"]]), 6, 0,
                    2 if i == selected else 1)
        if item["count"] > 1:
            with face("small"):
                dl.add_text(x + size - 18, y + size - 16, col(WHITE), str(item["count"]))
    rows = -(-len(items) // cols)
    imgui.set_cursor_screen_pos((ox, oy))
    imgui.dummy(avail, rows * step - ICON_GAP)


def detail(item):
    x, y = imgui.get_cursor_screen_pos()
    picture("sheet", x, y, DETAIL_ICON, DETAIL_ICON, tile_uv(*item["tile"]), 8)
    imgui.get_window_draw_list().add_rect(x, y, x + DETAIL_ICON, y + DETAIL_ICON, col(RARITY[item["rarity"]]), 8, 0, 2)
    imgui.dummy(DETAIL_ICON, DETAIL_ICON)
    imgui.same_line(0, GAP)
    with imgui.begin_group():
        with face("title"):
            imgui.text_colored(item["name"], *RARITY[item["rarity"]])
        imgui.text_disabled(f"{RARITY_NAME[item['rarity']]}, carried x{item['count']}")
        imgui.spacing()
        imgui.text_wrapped(item["desc"])


def draw():
    if STATE["show_banner"] and STATE["banner_h"] > 0:
        banner()

    items = STATE["items"]
    STATE["selected"] = min(max(0, STATE["selected"]), max(0, len(items) - 1))

    with imgui.begin_child("side", LEFT_W, 0, False):
        portrait(len(items))
        imgui.spacing()
        stats()
        imgui.spacing()
        imgui.text_wrapped(STATE["lore"])
        imgui.spacing()
        imgui.text_disabled("Recent loot")
        fan(items[:3])

    imgui.same_line(0, GAP)

    with imgui.begin_child("bag_column", 0, 0, False):
        with face("title"):
            imgui.text("Bag")
        imgui.same_line()
        imgui.text_colored(f"{STATE['gold']} gold", *GOLD)
        imgui.same_line()
        imgui.text_disabled(f"{len(items)} kinds")
        with imgui.begin_child("bag", 0, STATE["bag_height"], True):
            if items:
                bag(items, STATE["selected"])
            else:
                imgui.text_disabled("The bag is empty.")
        imgui.spacing()
        imgui.separator()
        imgui.spacing()
        if items:
            detail(items[STATE["selected"]])
