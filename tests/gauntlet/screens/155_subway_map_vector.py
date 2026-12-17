import math

import meltygui_imgui as imgui

TITLE = "Central Metro"
SIZE = (1000, 700)

FONTS = {"title": ("sans-bold", 20), "label": ("sans-condensed", 14)}
FONT = {}
IMAGES = {}
IMAGE = {}

# Layout values, in pixels.
KEY_W = 250                 # width of the key column on the right
KEY_GAP = 8
MAP_MARGIN = 36             # empty border inside the map box
MIN_MAP_H = 320
MIN_MAP_W = 320
STATION_R = 5               # ordinary station circle
INTERCHANGE_R = 9           # a station on two or more shown lines
LINE_THICKNESS = 7
RIVER_MIN, RIVER_MAX = 2, 60
SWATCH_W, SWATCH_H = 24, 6
LABEL_GAP = 11              # gap between a station and its name
COMPASS_R = 16              # north arrow radius, COMPASS_OFFSET from the map's bottom left corner
COMPASS_OFFSET = 34

# Colours as (r, g, b, a) floats: change them here.
PAPER_TOP = (0.98, 0.97, 0.93, 1.0)     # the map fades from top to bottom; kept close, a quad shades along a diagonal
PAPER_BOTTOM = (0.95, 0.94, 0.89, 1.0)
PAPER_EDGE = (0.78, 0.76, 0.70, 1.0)
INK = (0.12, 0.12, 0.14, 1.0)
RIVER_COLOUR = (0.62, 0.82, 0.94, 1.0)
RIVER_LABEL = (0.25, 0.48, 0.66, 1.0)
RIVER_LABEL_AT = 0.08      # where along the river its name sits, 0 to 1 (clear of the stations)
NOTICE_BG = (0.99, 0.93, 0.78, 1.0)

# Stations in unit coordinates of the map box (0 to 1, y going down).
# id: (name, u, v). A station shown on two or more lines is an interchange.
STATIONS = {
    "ash": ("Ashford Park", 0.06, 0.22),
    "mill": ("Millbrook", 0.18, 0.34),
    "north": ("Northgate", 0.42, 0.08),
    "uni": ("University", 0.44, 0.26),
    "cen": ("Central", 0.44, 0.48),
    "exch": ("Exchange Square", 0.62, 0.46),
    "st": ("St Anne's", 0.76, 0.24),
    "field": ("Fieldgate", 0.94, 0.14),
    "westb": ("Westbank", 0.22, 0.66),
    "mkt": ("Market Hall", 0.56, 0.66),
    "docks": ("Docklands", 0.68, 0.84),
    "eastp": ("Eastpoint", 0.88, 0.50),
    "harb": ("Harbour", 0.92, 0.88),
    "hill": ("Hilltop", 0.30, 0.90),
}

# Lines: key of the line in STATE["lines"] -> (name, colour, stops in order).
LINES = {
    "red": ("Red line", (0.86, 0.20, 0.22, 1.0), ["ash", "mill", "cen", "exch", "st", "field"]),
    "blue": ("Blue line", (0.16, 0.42, 0.86, 1.0), ["hill", "westb", "cen", "exch", "docks", "harb"]),
    "green": ("Green line", (0.18, 0.62, 0.32, 1.0), ["north", "uni", "cen", "mkt", "eastp"]),
    "amber": ("Amber line", (0.96, 0.62, 0.10, 1.0), ["uni", "st", "mkt", "docks"]),
}

STATE = {
    "show_key": True,
    "river_width": 26,      # the river's thickness in pixels
    "lines": ["red", "blue", "green", "amber"],
    "notice": (
        "Engineering works at Central from 22:00 to 05:00 on weekends. Blue line trains "
        "run between Hilltop and Exchange Square only, and Green line trains do not stop "
        "at Market Hall. Please allow extra time for your journey, and use the bus "
        "replacement service shown on the platform boards."
    ),
}


def col(rgba):
    return imgui.get_color_u32_rgba(*rgba)


def shown_stations(line_keys):
    """Each station id with the list of shown line keys that stop at it."""
    stops = {}
    for key in line_keys:
        for station in LINES[key][2]:
            stops.setdefault(station, []).append(key)
    return stops


def bezier_point(points, t):
    """A point on a cubic bezier at fraction t, for placing the river label."""
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = points
    s = 1 - t
    a, b, c, d = s * s * s, 3 * s * s * t, 3 * s * t * t, t * t * t
    return a * x0 + b * x1 + c * x2 + d * x3, a * y0 + b * y1 + c * y2 + d * y3


def paint_map(draw_list, x, y, w, h, line_keys, river_width):
    """Paint the map box whose top left corner is (x, y)."""
    draw_list.add_rect_filled_multicolor(x, y, x + w, y + h, col(PAPER_TOP), col(PAPER_TOP),
                                         col(PAPER_BOTTOM), col(PAPER_BOTTOM))
    draw_list.add_rect(x, y, x + w, y + h, col(PAPER_EDGE), 0, 0, 1)
    draw_list.push_clip_rect(x, y, x + w, y + h, True)

    def place(u, v):
        return (x + MAP_MARGIN + u * (w - 2 * MAP_MARGIN),
                y + MAP_MARGIN + v * (h - 2 * MAP_MARGIN))

    # The river: a wide curve, thickness from STATE.
    river = [place(-0.05, 0.36), place(0.30, 0.08), place(0.70, 0.98), place(1.05, 0.62)]
    draw_list.add_bezier_cubic(*river[0], *river[1], *river[2], *river[3],
                               col(RIVER_COLOUR), river_width)
    rx, ry = bezier_point(river, RIVER_LABEL_AT)
    with face("label"):
        label = "River Lune"
        text_w, text_h = imgui.calc_text_size(label)
        draw_list.add_text(rx - text_w / 2, ry + river_width / 2 + 3, col(RIVER_LABEL), label)

    # North arrow in the bottom left corner: a ring and a pie slice pointing up.
    cx, cy = x + COMPASS_OFFSET, y + h - COMPASS_OFFSET
    draw_list.path_arc_to(cx, cy, COMPASS_R, 0, 2 * math.pi, 32)
    draw_list.path_stroke(col(INK), 0, 1.5)
    draw_list.path_clear()
    draw_list.path_line_to(cx, cy)
    draw_list.path_arc_to(cx, cy, COMPASS_R - 3, -math.pi / 2 - 0.5, -math.pi / 2 + 0.5, 8)
    draw_list.path_fill_convex(col(INK))
    draw_list.path_clear()

    if not line_keys:
        with face("label"):
            text = "No lines shown"
            text_w, _ = imgui.calc_text_size(text)
            draw_list.add_text(x + (w - text_w) / 2, y + h / 2, col(INK), text)
        draw_list.pop_clip_rect()
        return

    # Lines first, so stations sit on top of them.
    for key in line_keys:
        _, colour, stops = LINES[key]
        points = [place(STATIONS[s][1], STATIONS[s][2]) for s in stops]
        draw_list.add_polyline(points, col(colour), 0, LINE_THICKNESS)

    stops = shown_stations(line_keys)
    with face("label"):
        for station, on_lines in stops.items():
            name, u, v = STATIONS[station]
            px, py = place(u, v)
            interchange = len(on_lines) > 1
            radius = INTERCHANGE_R if interchange else STATION_R
            draw_list.add_circle_filled(px, py, radius, col((1, 1, 1, 1)), 24)
            draw_list.add_circle(px, py, radius, col(INK), 24, 2 if interchange else 1.5)
            text_w, text_h = imgui.calc_text_size(name)
            # Names go left of a station near the right edge, right of it otherwise.
            if u > 0.7:
                tx = px - radius - LABEL_GAP - text_w
            else:
                tx = px + radius + LABEL_GAP
            draw_list.add_text(tx, py - text_h / 2, col(INK), name)

    draw_list.pop_clip_rect()


def key_panel(line_keys, notice):
    draw_list = imgui.get_window_draw_list()
    imgui.text("Lines")
    imgui.same_line()
    imgui.text_disabled(str(len(line_keys)))
    imgui.spacing()
    if not line_keys:
        imgui.text_disabled("No lines selected")
    for key in line_keys:
        name, colour, stops = LINES[key]
        x, y = imgui.get_cursor_screen_pos()
        imgui.dummy(SWATCH_W, imgui.get_text_line_height())
        imgui.same_line()
        draw_list.add_rect_filled(x, y + imgui.get_text_line_height() / 2 - SWATCH_H / 2,
                                  x + SWATCH_W, y + imgui.get_text_line_height() / 2 + SWATCH_H / 2,
                                  col(colour), 2)
        imgui.text(f"{name}, {len(stops)} stations")
    imgui.spacing()
    imgui.separator()
    imgui.spacing()
    imgui.text_disabled("Large dot: interchange")
    imgui.spacing()
    imgui.separator()
    imgui.spacing()
    imgui.text("Service notice")
    if notice:
        wrap = imgui.get_content_region_available().x
        height = imgui.calc_text_size(notice, wrap_width=wrap).y
        x, y = imgui.get_cursor_screen_pos()
        draw_list.add_rect_filled(x - 6, y - 6, x + wrap + 6, y + height + 6, col(NOTICE_BG), 4)
        imgui.push_style_color(imgui.COLOR_TEXT, *INK)
        imgui.text_wrapped(notice)
        imgui.pop_style_color()


def draw():
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, 6))
    with face("title"):
        imgui.text(TITLE)
    imgui.same_line()
    imgui.text_disabled("Zones 1 to 3")

    _, STATE["show_key"] = imgui.checkbox("Show key", STATE["show_key"])
    imgui.same_line(0, 24)
    imgui.set_next_item_width(200)
    _, STATE["river_width"] = imgui.slider_int("River width", STATE["river_width"],
                                               RIVER_MIN, RIVER_MAX)
    imgui.separator()

    avail = imgui.get_content_region_available()
    map_h = max(MIN_MAP_H, avail.y)
    map_w = avail.x
    if STATE["show_key"]:
        map_w = max(MIN_MAP_W, avail.x - KEY_W - KEY_GAP)

    line_keys = [key for key in STATE["lines"] if key in LINES]
    imgui.invisible_button("map", map_w, map_h)
    x, y = imgui.get_item_rect_min()
    paint_map(imgui.get_window_draw_list(), x, y, map_w, map_h, line_keys, STATE["river_width"])

    if STATE["show_key"]:
        imgui.same_line(0, KEY_GAP)
        with imgui.begin_child("key", KEY_W, map_h, True):
            key_panel(line_keys, STATE["notice"])
    imgui.pop_style_var()


class face:
    def __init__(self, name):
        self.font = FONT.get(name)

    def __enter__(self):
        if self.font is not None:
            imgui.push_font(self.font)

    def __exit__(self, *exc):
        if self.font is not None:
            imgui.pop_font()
