import meltygui_imgui as imgui

TITLE = "Travel journal"
SIZE = (960, 720)

FONTS = {"title": ("serif-bold", 28), "heading": ("sans-bold", 17), "body": ("sans", 15),
         "caption": ("serif-italic", 16), "icon": ("icons", 15)}
FONT = {}
IMAGES = {"banner": (1200, 300), "photos": (1200, 400), "portraits": (384, 96), "map": (330, 220)}
IMAGE = {}

STATE = {
    "show_map": True,                                   # the route map section is open
    "tile": 110,                                        # size of one map tile, px
    "card_width": 150,                                  # width of one polaroid, px
    "corner": 6.0,                                      # rounding of the polaroid pictures, px
    "photos": ["Alfama at dawn", "Belem tower", "Sintra fog"],   # one polaroid each
    "entry": ("Woke before the trams to walk up through Alfama while the streets were still wet from the night. "
              "We found a bakery that sold custard tarts in paper bags, ate two each on a wall above the Tagus, "
              "and watched the ferries cross to Cacilhas. Ines wanted to photograph every blue tile, Tomas wanted "
              "the fastest route to the castle, and Ada simply wanted coffee. By noon we had covered three "
              "neighbourhoods and lost the map twice. The afternoon went to Belem, where the tower stood in the "
              "glare and the queue for pastries was longer than the one for the tower. Tomorrow we take the early "
              "train to Sintra, if Kofi can find the car keys."),
    "companions": [["Ines", "navigator"], ["Tomas", "photographer"], ["Ada", "cook"], ["Kofi", "driver"]],
    "front": 0,                                         # companion whose portrait sits on top of the stack
    "overlap": 24,                                      # how far the portraits overlap, px
}

BANNER_H = 150
BANNER_ROUND = 10.0
BANNER_SHADE = 70                                       # dark band at the bottom of the banner, px
LEFT_SHARE = 0.58                                       # the journal column's share of the page width
PAGE_PAD = 16
GAP = 12                                                # between polaroids
FRAME = 10                                              # white border of an instant photo, px
CAPTION_H = 40                                          # room for the handwritten caption, px
PAPER_PAD = 12
PAPER_ROUND = 4.0
AVATAR = 64
ITEM_GAP = 4                                            # the ImGui item spacing, px
TILE_COLS, TILE_ROWS = 3, 2
PHOTO_COUNT, PORTRAIT_COUNT = 3, 4

WHITE = (1, 1, 1, 1)
INK = (0.2, 0.18, 0.16, 1)
CARD = (0.98, 0.97, 0.94, 1)
SHADOW = (0, 0, 0, 0.18)
PAPER = (0.96, 0.93, 0.86, 1)
ROUTE = (0.85, 0.3, 0.3, 0.9)
RING = (0.98, 0.97, 0.94, 1)
SHADE = (0, 0, 0, 0.6)
CLEAR = (0, 0, 0, 0)
PIN_ICON = ""


class face:         # with face("title"): imgui.text("Heading")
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


def ink(col):
    return imgui.get_color_u32_rgba(*col)


def slice_uv(index, count):
    """The horizontal part of a sheet of `count` equal pictures, as (u0, u1)."""
    return index / count, (index + 1) / count


def banner(width):
    dl = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    img_w, img_h = IMAGES["banner"]
    visible = (img_w / img_h) / (width / BANNER_H)      # the part of the picture height the frame shows
    v0 = (1 - visible) / 2
    dl.add_image_rounded(texture("banner"), (x, y), (x + width, y + BANNER_H), (0, v0), (1, 1 - v0),
                         ink(WHITE), BANNER_ROUND, imgui.DRAW_ROUND_CORNERS_ALL)
    bottom = y + BANNER_H
    dl.add_rect_filled_multicolor(x, bottom - BANNER_SHADE, x + width, bottom,
                                  ink(CLEAR), ink(CLEAR), ink(SHADE), ink(SHADE))
    with face("title"):
        dl.add_text(x + 20, bottom - 52, ink(WHITE), "Lisbon and back")
    with face("body"):
        dl.add_text(x + 22, bottom - 22, ink(WHITE), "Travel journal, spring")


def polaroid(dl, x, y, card, side, corner, index, name):
    card_h = side + FRAME + CAPTION_H
    dl.add_rect_filled(x + 2, y + 3, x + card + 2, y + card_h + 3, ink(SHADOW), 2)
    dl.add_rect_filled(x, y, x + card, y + card_h, ink(CARD), 2)
    u0, u1 = slice_uv(index % PHOTO_COUNT, PHOTO_COUNT)
    dl.add_image_rounded(texture("photos"), (x + FRAME, y + FRAME), (x + FRAME + side, y + FRAME + side),
                         (u0, 0), (u1, 1), ink(WHITE), corner, imgui.DRAW_ROUND_CORNERS_ALL)
    with face("caption"):
        text_w = imgui.calc_text_size(name).x
        text_h = imgui.get_text_line_height()
        dl.push_clip_rect(x, y, x + card, y + card_h, True)
        dl.add_text(x + (card - text_w) / 2, y + FRAME + side + (CAPTION_H - text_h) / 2, ink(INK), name)
        dl.pop_clip_rect()


def polaroids(width):
    photos = STATE["photos"]
    if not photos:
        imgui.text_disabled("No photos yet")
        return
    dl = imgui.get_window_draw_list()
    card = min(STATE["card_width"], width)
    per_row = max(1, int((width + GAP) // (card + GAP)))
    side = card - 2 * FRAME
    corner = min(STATE["corner"], side / 2)
    for i, name in enumerate(photos):
        if i % per_row:
            imgui.same_line(0, GAP)
        x, y = imgui.get_cursor_screen_pos()
        imgui.dummy(card, side + FRAME + CAPTION_H)
        polaroid(dl, x, y, card, side, corner, i, name)


def paper(width, body):
    """Paints a paper panel behind body(); the panel grows with what body draws."""
    dl = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    dl.channels_split(2)
    dl.channels_set_current(1)
    imgui.set_cursor_screen_pos((x + PAPER_PAD, y + PAPER_PAD))
    with imgui.begin_group():
        imgui.push_text_wrap_pos(imgui.get_cursor_pos().x + width - 2 * PAPER_PAD)
        body()
        imgui.pop_text_wrap_pos()
    bottom = imgui.get_item_rect_max().y + PAPER_PAD
    dl.channels_set_current(0)
    dl.add_rect_filled(x, y, x + width, bottom, ink(PAPER), PAPER_ROUND)
    dl.channels_merge()
    imgui.set_cursor_screen_pos((x, bottom))
    imgui.dummy(width, 0)


def journal_column(width):
    with face("heading"):
        imgui.text("Polaroids")
    polaroids(width)
    imgui.spacing()
    with face("heading"):
        imgui.text("Journal")

    def entry():
        imgui.push_style_color(imgui.COLOR_TEXT, *INK)
        with face("body"):
            imgui.text(STATE["entry"])
        imgui.pop_style_color()

    paper(width, entry)


def map_section(width):
    imgui.set_next_item_open(STATE["show_map"])
    STATE["show_map"], _ = imgui.collapsing_header("Route map", None)
    if not STATE["show_map"]:
        return
    dl = imgui.get_window_draw_list()
    tile = min(STATE["tile"], width / TILE_COLS)
    x, y = imgui.get_cursor_screen_pos()
    imgui.dummy(tile * TILE_COLS, tile * TILE_ROWS)
    u0 = v0 = 0.0
    for row in range(TILE_ROWS):
        for col in range(TILE_COLS):
            u0, u1 = slice_uv(col, TILE_COLS)
            v0, v1 = slice_uv(row, TILE_ROWS)
            x0, y0 = x + col * tile, y + row * tile
            dl.add_image(texture("map"), (x0, y0), (x0 + tile, y0 + tile), (u0, v0), (u1, v1), ink(WHITE))
            dl.add_rect(x0, y0, x0 + tile, y0 + tile, ink(PAPER), 0, 0, 2)   # the seams between tiles
    start = (x + tile / 2, y + tile / 2)
    end = (x + 2.5 * tile, y + 1.5 * tile)
    dl.add_bezier_quadratic(start[0], start[1], x + 1.5 * tile, y + 0.2 * tile, end[0], end[1], ink(ROUTE), 2)
    with face("icon"):
        text_w = imgui.calc_text_size(PIN_ICON).x
        dl.add_text(x + 1.5 * tile - text_w / 2, y + 0.5 * tile - 8, ink(ROUTE), PIN_ICON)


def crew_section(width):
    with face("heading"):
        imgui.text("Crew")
    imgui.set_next_item_width(160)
    _, STATE["overlap"] = imgui.slider_int("Overlap", STATE["overlap"], 0, AVATAR)
    companions = STATE["companions"]
    if not companions:
        imgui.text_disabled("No companions yet")
        return
    dl = imgui.get_window_draw_list()
    step = max(1, AVATAR - STATE["overlap"])
    front = min(STATE["front"], len(companions) - 1)
    x, y = imgui.get_cursor_screen_pos()
    imgui.dummy(AVATAR + (len(companions) - 1) * step, AVATAR)
    for i in range(len(companions)):
        imgui.set_cursor_screen_pos((x + i * step, y))
        if imgui.invisible_button(f"portrait{i}", AVATAR, AVATAR):
            STATE["front"] = i
    imgui.set_cursor_screen_pos((x, y + AVATAR + ITEM_GAP))
    order = [i for i in range(len(companions)) if i != front] + [front]
    for i in order:   # the front portrait is painted last, on top
        ax = x + i * step
        u0, u1 = slice_uv(i % PORTRAIT_COUNT, PORTRAIT_COUNT)
        dl.add_image_rounded(texture("portraits"), (ax, y), (ax + AVATAR, y + AVATAR), (u0, 0), (u1, 1),
                             ink(WHITE), AVATAR / 2, imgui.DRAW_ROUND_CORNERS_ALL)
        dl.add_circle(ax + AVATAR / 2, y + AVATAR / 2, AVATAR / 2, ink(RING), 48, 2)
    for name, role in companions:
        imgui.bullet_text(f"{name}, {role}")


def draw():
    width = imgui.get_content_region_available().x
    banner(width)
    imgui.dummy(width, BANNER_H)

    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (PAGE_PAD, PAGE_PAD))
    with imgui.begin_child("page", 0, 0, False):
        page_width = imgui.get_content_region_available().x
        imgui.columns(2, "journal_columns", False)
        imgui.set_column_width(0, page_width * LEFT_SHARE)
        journal_column(imgui.get_column_width(0))
        imgui.next_column()
        side_width = imgui.get_column_width(1)
        map_section(side_width)
        imgui.spacing()
        crew_section(side_width)
        imgui.columns(1)
    imgui.pop_style_var()
