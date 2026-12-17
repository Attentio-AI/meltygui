import meltygui_imgui as imgui

TITLE = "Dashboard"
SIZE = (1000, 620)

TITLE_SCALE = 1.5
VALUE_SCALE = 1.6
SELECT_W = 170
TILE_ASPECT = 0.62        # tile height = tile width * this
TILE_PAD = 12
TILE_ROUND = 6
SPARK_MAX = 48            # tallest sparkline or bar chart
BAR_GAP = 3

CARD = (0.15, 0.17, 0.21, 1.0)
CARD_EDGE = (0.24, 0.27, 0.33, 1.0)
TEXT = (0.92, 0.93, 0.95, 1.0)
MUTED = (0.60, 0.64, 0.71, 1.0)
GOOD = (0.40, 0.82, 0.55, 1.0)
BAD = (0.94, 0.45, 0.45, 1.0)
ACCENTS = (
    (0.36, 0.63, 0.96, 1.0),
    (0.55, 0.82, 0.45, 1.0),
    (0.96, 0.72, 0.35, 1.0),
    (0.72, 0.56, 0.95, 1.0),
)

RANGES = ("Last 7 days", "Last 30 days", "Quarter to date")
DATES = ("1 Dec to 7 Dec 2026", "1 Dec to 30 Dec 2026", "1 Oct to 15 Dec 2026")

# One tile per entry. STATE "count" may be larger than this list: entries repeat.
METRICS = [
    ("Active users", "12,480", "+4.2%", [8, 9, 7, 10, 11, 10, 12, 13]),
    ("Revenue", "$38.2k", "+1.8%", [30, 33, 31, 36, 35, 37, 38, 38]),
    ("Conversion", "3.6%", "-0.4%", [4, 4, 3.8, 3.9, 3.7, 3.6, 3.7, 3.6]),
    ("Avg. session", "7m 42s", "+0:18", [6, 7, 6.5, 7, 7.4, 7.2, 7.5, 7.7]),
    ("Support tickets", "214", "-12", [260, 248, 251, 240, 236, 230, 220, 214]),
    ("Churn", "1.9%", "+0.2%", [1.6, 1.7, 1.6, 1.8, 1.7, 1.8, 1.9, 1.9]),
    ("Build time", "4m 10s", "-35s", [5.1, 4.9, 4.8, 4.9, 4.5, 4.4, 4.3, 4.2]),
    ("Error rate", "0.42%", "-0.1%", [0.6, 0.55, 0.5, 0.52, 0.48, 0.47, 0.45, 0.42]),
    ("Uptime", "99.97%", "0.00%", [99.9, 99.98, 99.95, 99.99, 99.97, 99.98, 99.97, 99.97]),
    ("Signups", "1,096", "+9.3%", [120, 131, 118, 142, 150, 139, 160, 175]),
]

NOTE = (
    "Figures are preliminary until the nightly reconciliation finishes. Revenue includes refunds "
    "processed before 06:00 UTC, and conversion counts a visit only once per day. Support tickets "
    "are grouped by the first reply, not by the day they were opened. Build time is the median of "
    "the main pipeline on the shared runners, so a single slow job does not move it much."
)

STATE = {
    "tile": 200,        # tile width in px
    "gap": 12,          # space between tiles
    "count": 8,         # number of tiles
    "width": 900,      # width of the tile region
    "range": 0,         # index into RANGES
    "trend": True,      # sparkline (True) or bars (False)
    "note": NOTE,
}

# Columns change as the tile region gets wider or the tiles get wider.
BREAKS = ("width", "tile")


def fit(text, max_w):
    if imgui.calc_text_size(text).x <= max_w:
        return text
    while text and imgui.calc_text_size(text + "...").x > max_w:
        text = text[:-1]
    return text + "..."


def draw_series(draw, x0, x1, y0, y1, values, accent, trend):
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1
    n = len(values)
    heights = [4 + (v - lo) / span * (y1 - y0 - 4) for v in values]
    if trend:
        pts = [(x0 + k * (x1 - x0) / max(n - 1, 1), y1 - h) for k, h in enumerate(heights)]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            draw.add_line(ax, ay, bx, by, accent, 2)
    else:
        bw = (x1 - x0 - BAR_GAP * (n - 1)) / n
        for k, h in enumerate(heights):
            bx = x0 + k * (bw + BAR_GAP)
            draw.add_rect_filled(bx, y1 - h, bx + bw, y1, accent, 2)


def draw_tile(draw, x, y, tile, tile_h, metric, index, trend):
    title, value, change, series = metric
    inner = tile - 2 * TILE_PAD
    draw.add_rect_filled(x, y, x + tile, y + tile_h, CARD, TILE_ROUND)
    draw.add_rect(x, y, x + tile, y + tile_h, CARD_EDGE, TILE_ROUND)
    draw.add_text(x + TILE_PAD, y + TILE_PAD, MUTED, fit(title, inner))

    line = imgui.get_text_line_height()
    value_y = y + TILE_PAD + line + 6
    imgui.set_window_font_scale(VALUE_SCALE)
    value_h = imgui.get_text_line_height()
    draw.add_text(x + TILE_PAD, value_y, TEXT, fit(value, inner))
    imgui.set_window_font_scale(1.0)

    change_y = value_y + value_h + 2
    col = GOOD if change[0] == "+" else BAD if change[0] == "-" else MUTED
    draw.add_text(x + TILE_PAD, change_y, col, fit(change, inner))

    spark_top = change_y + line + 6
    spark_bottom = y + tile_h - TILE_PAD
    spark_h = min(SPARK_MAX, spark_bottom - spark_top)
    if spark_h > 4:
        draw_series(draw, x + TILE_PAD, x + tile - TILE_PAD, spark_bottom - spark_h, spark_bottom,
                    series, ACCENTS[index % len(ACCENTS)], trend)


def draw_grid(width, tile, gap, count, trend):
    columns = max(1, (width + gap) // max(1, tile + gap))
    tile_h = round(tile * TILE_ASPECT)
    draw = imgui.get_window_draw_list()
    origin = imgui.get_cursor_screen_pos()
    ox, oy = origin.x, origin.y
    for i in range(count):
        x = ox + (i % columns) * (tile + gap)
        y = oy + (i // columns) * (tile_h + gap)
        draw_tile(draw, x, y, tile, tile_h, METRICS[i % len(METRICS)], i, trend)

    rows = -(-count // columns)
    grid_w = columns * tile + (columns - 1) * gap
    grid_h = rows * tile_h + max(rows - 1, 0) * gap
    imgui.dummy(grid_w, grid_h)


def draw():
    s = STATE
    s["range"] = min(max(s["range"], 0), len(RANGES) - 1)

    imgui.set_window_font_scale(TITLE_SCALE)
    imgui.text(TITLE)
    imgui.set_window_font_scale(1.0)
    imgui.text_disabled("Figures for the selected range, updated nightly")
    imgui.spacing()

    imgui.set_next_item_width(SELECT_W)
    _, s["range"] = imgui.combo("##range", s["range"], list(RANGES))
    imgui.same_line()
    _, s["trend"] = imgui.checkbox("Trend lines", s["trend"])
    imgui.same_line()
    imgui.text_disabled(DATES[s["range"]])
    imgui.separator()
    imgui.spacing()

    avail = imgui.get_content_region_available()
    region_w = min(s["width"], avail.x)
    region_h = max(1, avail.y)
    with imgui.begin_child("metrics", region_w, region_h, False):
        draw_grid(region_w, s["tile"], s["gap"], max(0, s["count"]), s["trend"])
        imgui.spacing()
        imgui.text_disabled(f"Showing {max(0, s['count'])} metrics")
        imgui.text_wrapped(s["note"])
