import math

import meltygui_imgui as imgui

TITLE = "Album wall"
SIZE = (900, 640)

WALL_PAD = 16          # inset of the covers inside their panel
PANEL_ROUND = 10       # rounding of the wall panel
SHADOW = 4             # drop shadow offset under each cover
COVER_RATIO = 0.625    # cover height / width (the pictures are 320 x 200)
CAPTION_MIN = 24       # caption bar height floor
CAPTION_SHARE = 0.3    # caption bar height as a share of the cover height
CAPTION_PAD = 12       # caption text inset from the cover's left edge
SLIDER_W = 160         # width of the control sliders and the front picker
PORTRAIT = 72          # artist portrait diameter
CELL_W = 120           # artist grid cell width
CELL_H = 100           # artist grid row height

FONTS = {"title": ("serif-bold", 26), "body": ("sans", 15), "bold": ("sans-bold", 15)}
FONT = {}
IMAGES = {
    "cover_0": (320, 200), "cover_1": (320, 200), "cover_2": (320, 200),
    "cover_3": (320, 200), "cover_4": (320, 200),
    "avatar_0": (96, 96), "avatar_1": (96, 96), "avatar_2": (96, 96),
    "avatar_3": (96, 96), "avatar_4": (96, 96),
}
IMAGE = {}

STATE = {
    "show_artists": True,      # the artists section below the wall
    "artists_open": True,      # its collapsing header
    "cover_width": 260,        # width of one cover; height follows COVER_RATIO
    "overlap": 90,             # how far neighbouring covers overlap, in px
    "corner": 12,              # corner rounding of the covers
    "front": 2,                # index of the album drawn in front
    "albums": [                # empty, one or many: the wall stacks them
        {"title": "Night Drive", "artist": "Mira Solen", "year": 2024, "cover": "cover_0"},
        {"title": "Harbour Lights", "artist": "The Pale Kites", "year": 2022, "cover": "cover_1"},
        {"title": "Paper Orchards", "artist": "Iris Vance", "year": 2023, "cover": "cover_2"},
        {"title": "Low Tide Choir", "artist": "Osei Brandt", "year": 2019, "cover": "cover_3"},
        {"title": "Glass Summer", "artist": "Lena Okafor", "year": 2025, "cover": "cover_4"},
    ],
    "artists": [               # empty or many: one round portrait each
        {"name": "Mira Solen", "avatar": "avatar_0"},
        {"name": "The Pale Kites", "avatar": "avatar_1"},
        {"name": "Iris Vance", "avatar": "avatar_2"},
        {"name": "Osei Brandt", "avatar": "avatar_3"},
        {"name": "Lena Okafor", "avatar": "avatar_4"},
    ],
    "notes": ("Recorded over one winter in a flooded studio outside Bergen, with the piano left out in the rain "
              "for the title track. The sleeve art is by the band's regular designer, and the last two tracks "
              "were written after the tour ended. The album in front is the one that plays first, and its liner "
              "notes stay here under the wall. Drag the overlap down to see every sleeve, or raise the corner "
              "rounding for a softer wall."),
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


def texture(name):  # 0 where no pictures were loaded
    return IMAGE.get(name, 0)


def col(r, g, b, a=1.0):
    return imgui.get_color_u32_rgba(r, g, b, a)


def paint_picture(dl, name, x0, y0, x1, y1, rounding, flags):
    tex = texture(name)
    if tex:
        dl.add_image_rounded(tex, (x0, y0), (x1, y1), (0, 0), (1, 1), col(1, 1, 1), rounding, flags)
    else:
        dl.add_rect_filled(x0, y0, x1, y1, col(0.3, 0.34, 0.42), rounding, flags)


def front_index():
    return min(max(STATE["front"], 0), len(STATE["albums"]) - 1)


def controls():
    s = STATE
    _, s["show_artists"] = imgui.checkbox("Show artists", s["show_artists"])
    imgui.same_line(0, 24)
    imgui.set_next_item_width(SLIDER_W)
    _, s["cover_width"] = imgui.slider_int("Cover width", s["cover_width"], 120, 320)
    imgui.same_line(0, 24)
    imgui.set_next_item_width(SLIDER_W)
    _, s["overlap"] = imgui.slider_int("Overlap", s["overlap"], 0, 160)
    imgui.set_next_item_width(SLIDER_W)
    _, s["corner"] = imgui.slider_int("Corner", s["corner"], 0, 40)
    imgui.same_line(0, 24)
    if s["albums"]:
        imgui.set_next_item_width(SLIDER_W)
        _, s["front"] = imgui.combo("Front", front_index(), [a["title"] for a in s["albums"]])
    else:
        imgui.text_disabled("No albums to put in front")


def wall(avail):
    albums = STATE["albums"]
    n = len(albums)
    dl = imgui.get_window_draw_list()
    x0, y0 = imgui.get_cursor_screen_pos()
    inner = avail - 2 * WALL_PAD
    cover_w = float(max(40, min(STATE["cover_width"], inner)))
    cover_h = cover_w * COVER_RATIO
    rounding = min(float(STATE["corner"]), cover_h / 2)
    panel_h = cover_h + 2 * WALL_PAD if n else imgui.get_text_line_height() + 2 * WALL_PAD
    dl.add_rect_filled(x0, y0, x0 + avail, y0 + panel_h, col(0.11, 0.12, 0.15), PANEL_ROUND)
    if not n:
        with face("body"):
            dl.add_text(x0 + WALL_PAD, y0 + WALL_PAD, col(0.7, 0.72, 0.78), "No albums on the wall yet")
        imgui.dummy(avail, panel_h)
        return

    # Step between covers: the overlap, tightened when the stack would not fit the panel.
    step = cover_w - STATE["overlap"]
    if n > 1:
        step = min(step, (inner - cover_w) / (n - 1))
    stack_w = cover_w + (n - 1) * step
    xs = x0 + WALL_PAD + max(0.0, (inner - stack_w) / 2)
    y = y0 + WALL_PAD
    cap_h = max(CAPTION_MIN, cover_h * CAPTION_SHARE)
    front = front_index()
    for i in [i for i in range(n) if i != front] + [front]:  # the front cover is painted last
        a = albums[i]
        x = xs + i * step
        dl.add_rect_filled(x + SHADOW, y + SHADOW, x + cover_w + SHADOW, y + cover_h + SHADOW,
                           col(0, 0, 0, 0.35), rounding)
        paint_picture(dl, a["cover"], x, y, x + cover_w, y + cover_h, rounding, imgui.DRAW_ROUND_CORNERS_ALL)
        if i == front:
            bar_top = y + cover_h - cap_h
            dl.add_rect_filled(x, bar_top, x + cover_w, y + cover_h, col(0, 0, 0, 0.62), rounding,
                               imgui.DRAW_ROUND_CORNERS_BOTTOM)
            with face("bold"):
                dl.push_clip_rect(x, bar_top, x + cover_w, y + cover_h, True)
                line = imgui.get_text_line_height()
                dl.add_text(x + CAPTION_PAD, bar_top + (cap_h - line) / 2, col(1, 1, 1),
                            f"{a['title']}  by {a['artist']}")
                dl.pop_clip_rect()
    imgui.dummy(avail, panel_h)


def now_playing():
    albums = STATE["albums"]
    if albums:
        a = albums[front_index()]
        with face("title"):
            imgui.text(a["title"])
        imgui.text_disabled(f"{a['artist']}, {a['year']}")
    imgui.spacing()
    imgui.text_wrapped(STATE["notes"])


def artists(avail):
    s = STATE
    imgui.set_next_item_open(s["artists_open"])
    s["artists_open"], _ = imgui.collapsing_header("Artists", None)
    if not s["artists_open"]:
        return
    people = s["artists"]
    if not people:
        imgui.text_disabled("No artists yet")
        return
    cols = max(1, int(avail // CELL_W))
    rows = math.ceil(len(people) / cols)
    dl = imgui.get_window_draw_list()
    ox, oy = imgui.get_cursor_screen_pos()
    r = PORTRAIT / 2
    with face("body"):
        for i, p in enumerate(people):
            cx = ox + (i % cols + 0.5) * CELL_W
            top = oy + (i // cols) * CELL_H + 4
            paint_picture(dl, p["avatar"], cx - r, top, cx + r, top + PORTRAIT, r, imgui.DRAW_ROUND_CORNERS_ALL)
            dl.add_circle(cx, top + r, r + 1, col(1, 1, 1, 0.25), 48, 2)
            name_w = imgui.calc_text_size(p["name"]).x
            dl.add_text(cx - name_w / 2, top + PORTRAIT + 6, col(0.9, 0.9, 0.92), p["name"])
    imgui.dummy(avail, rows * CELL_H)


def draw():
    avail = imgui.get_content_region_available().x
    with face("title"):
        imgui.text(TITLE)
    imgui.text_disabled(f"{len(STATE['albums'])} albums, {len(STATE['artists'])} artists")
    imgui.separator()
    controls()
    imgui.spacing()
    wall(avail)
    imgui.spacing()
    now_playing()
    if STATE["show_artists"]:
        imgui.spacing()
        artists(avail)
