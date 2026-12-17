import meltygui_imgui as imgui

TITLE = "Launcher"
SIZE = (960, 720)

MARGIN = 16            # window edge to the launcher column
ROUNDING = 14          # icon corner radius
CAPTION_GAP = 6        # icon bottom to its name
PAGE_ROWS = 3          # rows of tiles on one page
FAV_SIZE = 48          # favourite icon, a square
FAV_GAP = 12           # between favourite icons
SECTION_GAP = 14       # between grid, favourites, hint and page dots
DOT_STEP = 16          # page dot pitch
DOT_RADIUS = 4
DOT_HEIGHT = 12
TEXT = (0.92, 0.92, 0.94, 1.0)
DIM = (0.45, 0.46, 0.5, 1.0)
GLYPH = (1.0, 1.0, 1.0, 1.0)

APPS = [
    "Mail", "Calendar", "Notes", "Photos", "Music", "Maps", "Weather", "Clock",
    "Files", "Camera", "Messages", "Settings", "Browser", "Podcasts", "Books",
    "Calculator", "Reminders", "Contacts", "Terminal", "Videos", "Games",
    "Health", "Wallet", "Translate",
]
PALETTE = [
    (0.36, 0.55, 0.95, 1.0), (0.95, 0.55, 0.30, 1.0), (0.93, 0.80, 0.30, 1.0),
    (0.40, 0.75, 0.50, 1.0), (0.85, 0.40, 0.60, 1.0), (0.55, 0.45, 0.90, 1.0),
    (0.30, 0.70, 0.80, 1.0), (0.60, 0.60, 0.65, 1.0),
]

# Every STATE number is a layout lever: tile and gap set the grid, main_width
# sets the column (columns follow from it), items is how many apps exist.
STATE = {
    "tile": 104,
    "gap": 16,
    "items": 23,
    "main_width": 640,
    "query": "",
    "page": 0,
    "show_favourites": True,
    "favourites": ["Mail", "Maps", "Camera", "Music"],
    "hint": "Drag an app onto Favourites to pin it. Hold an icon and drop it on a page dot to move it to another page. Swipe left or right to change page, or type in the search field to find an app by its name.",
}

BREAKS = ("main_width", "tile")


def fit(text, width):
    # Cut the name with "..." so it fits the tile width.
    if imgui.calc_text_size(text).x <= width:
        return text
    while text and imgui.calc_text_size(text + "...").x > width:
        text = text[:-1]
    return text + "..."


def icon(draw_list, x, y, size, name, colour_index):
    # A coloured block with its initial, and its name under it.
    draw_list.add_rect_filled(x, y, x + size, y + size, PALETTE[colour_index % len(PALETTE)], ROUNDING)
    glyph = name[:1].upper()
    glyph_size = imgui.calc_text_size(glyph)
    draw_list.add_text(x + (size - glyph_size.x) / 2, y + (size - glyph_size.y) / 2, GLYPH, glyph)
    caption = fit(name, size)
    caption_w = imgui.calc_text_size(caption).x
    draw_list.add_text(x + (size - caption_w) / 2, y + size + CAPTION_GAP, TEXT, caption)


def launcher():
    tile, gap = STATE["tile"], STATE["gap"]
    usable = imgui.get_content_region_available().x
    line = imgui.get_text_line_height()
    draw_list = imgui.get_window_draw_list()

    imgui.set_next_item_width(usable)
    _, STATE["query"] = imgui.input_text_with_hint("##search", "Search apps", STATE["query"], 64)

    query = STATE["query"].lower()
    shown = [i for i in range(STATE["items"]) if query in APPS[i % len(APPS)].lower()]
    columns = max(1, int((usable + gap) // (tile + gap)))
    per_page = columns * PAGE_ROWS
    pages = max(1, -(-len(shown) // per_page))
    page = min(STATE["page"], pages - 1)
    on_page = shown[page * per_page:(page + 1) * per_page]
    imgui.text_disabled(f"{len(shown)} apps, page {page + 1} of {pages}")

    x, y = imgui.get_cursor_screen_pos()
    row_h = tile + CAPTION_GAP + line + gap
    if on_page:
        for j, i in enumerate(on_page):
            cx = x + (j % columns) * (tile + gap)
            cy = y + (j // columns) * row_h
            imgui.set_cursor_screen_pos((cx, cy))
            imgui.invisible_button(f"app{i}", tile, tile + CAPTION_GAP + line)
            icon(draw_list, cx, cy, tile, APPS[i % len(APPS)], i)
        rows = -(-len(on_page) // columns)
        bottom = y + rows * row_h - gap
    else:
        imgui.set_cursor_screen_pos((x, y))
        imgui.text_disabled("No apps to show")
        bottom = y + line
    cur_y = bottom + SECTION_GAP

    if STATE["show_favourites"]:
        imgui.set_cursor_screen_pos((x, cur_y))
        imgui.text_disabled("Favourites")
        fy = imgui.get_cursor_screen_pos().y
        favs = STATE["favourites"][:max(1, int((usable + FAV_GAP) // (FAV_SIZE + FAV_GAP)))]
        if favs:
            for k, name in enumerate(favs):
                icon(draw_list, x + k * (FAV_SIZE + FAV_GAP), fy, FAV_SIZE, name, k)
            cur_y = fy + FAV_SIZE + CAPTION_GAP + line + SECTION_GAP
        else:
            imgui.set_cursor_screen_pos((x, fy))
            imgui.text_disabled("Drag an app here to pin it")
            cur_y = imgui.get_item_rect_max().y + SECTION_GAP

    imgui.set_cursor_screen_pos((x, cur_y))
    imgui.text_wrapped(STATE["hint"])
    cur_y = imgui.get_item_rect_max().y + SECTION_GAP

    dots_left = x + (usable - pages * DOT_STEP) / 2
    for k in range(pages):
        cx = dots_left + k * DOT_STEP + DOT_STEP / 2
        imgui.set_cursor_screen_pos((cx - DOT_STEP / 2, cur_y))
        if imgui.invisible_button(f"dot{k}", DOT_STEP, DOT_HEIGHT):
            STATE["page"] = k
        draw_list.add_circle_filled(cx, cur_y + DOT_HEIGHT / 2, DOT_RADIUS, TEXT if k == page else DIM, 12)


def draw():
    imgui.set_cursor_pos(((SIZE[0] - STATE["main_width"]) / 2, MARGIN))
    with imgui.begin_child("launcher", STATE["main_width"], SIZE[1] - 2 * MARGIN, False):
        launcher()
