import meltygui_imgui as imgui

TITLE = "Photos"
SIZE = (960, 640)

STATE = {
    "tile": 120,           # thumbnail width in px, toolbar slider
    "gap": 12,             # space between thumbnails
    "photos": 16,          # photos in the library
    "region_width": 600,   # width of the photo region, the side panel takes the rest
    "captions": True,      # caption under each photo
    "selected": 0,         # photo clicked last
    "details_open": True,  # side panel Details header
}
# The grid adds or drops a column at these widths, so the layout jumps there.
BREAKS = ("tile", "region_width")

PAD = 8              # child window padding on each side
SCROLL_ROOM = 14     # kept free for the grid's scrollbar
PHOTO_ASPECT = 0.75  # photo height / width
CAPTION_GAP = 3
CAPTION_H = 17       # one line of text
SIDE_GAP = 8
SIDE_MIN = 150       # below this width the side panel is hidden
SIDE_SLIDER_W = 160

# Each day holds that many photos; size 0 takes the rest of the library.
DAY_GROUPS = (
    ("Saturday, 12 December 2026", 7),
    ("Friday, 11 December 2026", 6),
    ("Thursday, 10 December 2026", 5),
    ("Earlier in December", 0),
)
CAPTIONS = (
    "Harbour at dawn", "Market stalls", "Grandma's kitchen", "Snow on the ridge",
    "Bike ride to the lake", "Cat on the radiator", "Birthday cake", "Night train",
    "Fog over the river", "Old bookshop", "Sunflowers", "Empty tram", "Lighthouse",
    "Rain on the window", "Picnic in the park", "City lights",
)
COLOURS = (
    (0.36, 0.55, 0.72, 1.0), (0.85, 0.62, 0.30, 1.0), (0.42, 0.62, 0.40, 1.0),
    (0.70, 0.45, 0.60, 1.0), (0.55, 0.50, 0.38, 1.0), (0.30, 0.45, 0.55, 1.0),
    (0.80, 0.40, 0.35, 1.0),
)
HEADING = (0.70, 0.80, 1.0, 1.0)
CAPTION = (0.90, 0.90, 0.90, 1.0)
SELECTED = (1.0, 1.0, 1.0, 1.0)
DESCRIPTION = (
    "Photos are grouped by the day they were taken. Use the thumbnail slider in the toolbar "
    "to make the tiles bigger or smaller: the number of columns follows the width of the photo "
    "region, so a column appears or disappears at set widths. Click a photo to select it and "
    "read its details here. The library keeps the original files and builds previews once, "
    "the first time a day is opened."
)


def photo_groups(count):
    """(heading, first photo index, photo count) for each day that has photos."""
    out, start = [], 0
    for title, size in DAY_GROUPS:
        left = max(0, count - start)
        n = left if size == 0 else min(size, left)
        if n:
            out.append((title, start, n))
        start += n
    return out


def fit(text, width):
    """Cut text with '...' so it fits in width."""
    if imgui.calc_text_size(text).x <= width:
        return text
    while text and imgui.calc_text_size(text + "...").x > width:
        text = text[:-1]
    return text + "..."


def draw_grid(start, count, tile, gap, columns, captions):
    draw_list = imgui.get_window_draw_list()
    origin_x, origin_y = imgui.get_cursor_screen_pos()
    photo_h = round(tile * PHOTO_ASPECT)
    cap_h = CAPTION_GAP + CAPTION_H if captions else 0
    row_h = photo_h + cap_h + gap
    rows = -(-count // columns)

    for j in range(count):
        i = start + j
        x = origin_x + (j % columns) * (tile + gap)
        y = origin_y + (j // columns) * row_h
        draw_list.add_rect_filled(x, y, x + tile, y + photo_h, COLOURS[i % len(COLOURS)], 4)
        if i == STATE["selected"]:
            draw_list.add_rect(x, y, x + tile, y + photo_h, SELECTED, 4, 0, 2)
        if captions:
            text = fit(CAPTIONS[i % len(CAPTIONS)], tile)
            draw_list.add_text(x, y + photo_h + CAPTION_GAP, CAPTION, text)
        imgui.set_cursor_screen_pos((x, y))
        if imgui.invisible_button(f"photo{i}", tile, photo_h + cap_h):
            STATE["selected"] = i

    # Reserve the grid's full height, so what follows starts below its last row.
    imgui.set_cursor_screen_pos((origin_x, origin_y))
    imgui.dummy(0, rows * row_h)


def draw_side(photos):
    imgui.text("Library")
    imgui.set_next_item_width(SIDE_SLIDER_W)
    _, STATE["photos"] = imgui.slider_int("Photos", STATE["photos"], 0, 40)
    imgui.set_next_item_width(SIDE_SLIDER_W)
    _, STATE["region_width"] = imgui.slider_int("Region width", STATE["region_width"], 240, 1000)
    imgui.set_next_item_width(SIDE_SLIDER_W)
    _, STATE["gap"] = imgui.slider_int("Gap", STATE["gap"], 4, 24)
    imgui.spacing()

    imgui.set_next_item_open(STATE["details_open"])
    STATE["details_open"], _ = imgui.collapsing_header("Details", None)
    if STATE["details_open"]:
        if photos:
            sel = min(STATE["selected"], photos - 1)
            imgui.text(CAPTIONS[sel % len(CAPTIONS)])
            imgui.text_disabled(f"Photo {sel + 1} of {photos}")
            imgui.spacing()
        imgui.text_wrapped(DESCRIPTION)


def draw():
    tile, gap, photos = STATE["tile"], STATE["gap"], STATE["photos"]
    region_w = STATE["region_width"]

    imgui.set_window_font_scale(1.3)
    imgui.text(TITLE)
    imgui.set_window_font_scale(1.0)
    imgui.same_line(0, 24)
    imgui.set_next_item_width(200)
    _, STATE["tile"] = imgui.slider_int("Thumbnail size", tile, 60, 200)
    imgui.same_line()
    _, STATE["captions"] = imgui.checkbox("Captions", STATE["captions"])
    imgui.separator()

    side_w = imgui.get_content_region_available().x - region_w - SIDE_GAP
    columns = max(1, (region_w - 2 * PAD - SCROLL_ROOM + gap) // (tile + gap))

    with imgui.begin_child("grid", region_w, 0, False):
        if photos == 0:
            imgui.text_disabled("No photos in this library yet.")
        for title, start, count in photo_groups(photos):
            imgui.text_colored(title, *HEADING)
            draw_grid(start, count, tile, gap, columns, STATE["captions"])
            imgui.spacing()
        imgui.text_disabled(f"{photos} photos")

    if side_w >= SIDE_MIN:
        imgui.same_line(0, SIDE_GAP)
        with imgui.begin_child("side", side_w, 0, False):
            draw_side(photos)
