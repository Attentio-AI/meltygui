import math

import meltygui_imgui as imgui

TITLE = "Weekly fitness"
SIZE = (1000, 780)

FONTS = {"title": ("sans-bold", 22), "heading": ("sans-bold", 14), "body": ("sans", 13),
         "small": ("sans", 11), "figure": ("sans-bold", 18)}
FONT = {}
IMAGES = {}
IMAGE = {}

STATE = {
    "show_heart": True,         # the heart rate panel is shown
    "notes_open": True,         # the coach notes section is expanded
    "chart_height": 130.0,      # plot height of the week's bar chart, in px
    "rings": [                  # outer ring first, at most three are drawn
        {"name": "Move", "value": 512, "goal": 600, "unit": "kcal"},
        {"name": "Exercise", "value": 38, "goal": 30, "unit": "min"},
        {"name": "Stand", "value": 9, "goal": 12, "unit": "h"},
    ],
    "days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    "km": [5.2, 0.0, 7.8, 4.1, 0.0, 12.4, 6.0],
    "goal_km": 6.0,
    "heart": [62, 66, 74, 88, 103, 115, 126, 134, 141, 147, 151, 153, 149, 144, 138,
              136, 141, 146, 150, 152, 147, 139, 128, 118, 109, 101, 95, 90, 84, 78],
    "zone": [120, 150],         # target zone, shaded behind the heart rate line
    "sports": [
        {"name": "Running", "minutes": 118},
        {"name": "Cycling", "minutes": 96},
        {"name": "Strength", "minutes": 52},
        {"name": "Rowing", "minutes": 44},
    ],
    "notes": "Solid week, with running volume up on last week. The Saturday long run held zone 2 for "
             "most of its length, which is what we wanted. Thursday's intervals peaked above 150 bpm and "
             "recovered fast, so the next session can go a little harder. Keep Monday and Friday easy, and "
             "aim for the 6 km goal on the days that count. Sleep has been under seven hours on three "
             "nights, so watch it before the next block.",
}

# Layout: sizes in px, change them here
PAD = 12                    # inner padding of a panel
TITLE_H = 26                # height of a panel's title row
GAP = 8                     # gap between panels in a row
HEADER_H = 56
RING_W = 320                # width of the activity rings panel
RING_MIN_H = 220            # shortest row with the rings and the chart
CHART_EXTRA = 100           # chart panel height beyond its plot: titles, day labels
RING_R = (78, 60, 42)       # centre radius of each ring
RING_T = 14                 # ring stroke width
HEART_H = 184               # heart rate panel height
HEART_LO, HEART_HI = 50, 170
PIE_D = 132                 # pie diameter
KEY_ROW_H = 22              # one sport in the key

# Colours: change them here
PANEL = (0.13, 0.14, 0.17, 1)
TRACK = (0.22, 0.23, 0.27, 1)
GRID = (0.25, 0.26, 0.31, 1)
INK = (0.93, 0.94, 0.96, 1)
MUTED = (0.6, 0.63, 0.69, 1)
RING_COLS = ((1.0, 0.27, 0.4, 1), (0.66, 0.95, 0.2, 1), (0.2, 0.86, 0.96, 1))
BAR_TOP = (0.3, 0.85, 0.98, 1)     # bar gradient, top to bottom
BAR_BOT = (0.2, 0.62, 0.8, 1)
ZONE = (0.2, 0.75, 0.45, 0.22)
ZONE_TEXT = (0.5, 0.95, 0.65, 1)
HEART = (1.0, 0.45, 0.42, 1)
GOAL = (1.0, 0.8, 0.3, 1)
SPORT_COLS = ((1.0, 0.45, 0.42, 1), (0.4, 0.6, 1.0, 1), (0.7, 0.5, 1.0, 1),
              (1.0, 0.8, 0.3, 1), (0.3, 0.9, 0.6, 1), (0.9, 0.6, 0.85, 1))


class face:         # with face("title"): imgui.text("Heading")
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


def c(col):
    return imgui.get_color_u32_rgba(*col)


def text(d, x, y, s, font="body", color=INK, anchor="lt"):
    """Draw s at (x, y). anchor: horizontal l, c or r, then vertical t (top) or m (middle)."""
    with face(font):
        size = imgui.calc_text_size(s)
        left = {"l": x, "c": x - size.x / 2, "r": x - size.x}[anchor[0]]
        top = {"t": y, "m": y - size.y / 2}[anchor[1]]
        d.add_text(left, top, c(color), s)
    return size.x


def panel(d, x, y, w, h, title):
    d.add_rect_filled(x, y, x + w, y + h, c(PANEL), 8)
    text(d, x + PAD, y + PAD, title, "heading")


def reserve(w, h):
    x, y = imgui.get_cursor_screen_pos()
    imgui.dummy(w, h)
    return x, y


def header(d, x, y, w):
    label = "Show heart rate"
    box_w = imgui.calc_text_size(label).x + imgui.get_frame_height() + 6
    imgui.set_cursor_screen_pos((x + w - box_w, y + 12))
    _, STATE["show_heart"] = imgui.checkbox(label, STATE["show_heart"])
    imgui.set_cursor_screen_pos((x, y))
    imgui.dummy(w, HEADER_H)
    text(d, x, y + 2, TITLE, "title")
    text(d, x, y + 34, "Week 50, 8 to 14 December 2026", "small", MUTED)


def ring_panel(d, x, y, w, h):
    panel(d, x, y, w, h, "Activity")
    cx, cy = x + PAD + RING_R[0] + 7, y + 19 + h / 2
    rings = STATE["rings"][:len(RING_R)]
    closed = 0
    for i, ring in enumerate(rings):
        r = RING_R[i]
        frac = ring["value"] / ring["goal"] if ring["goal"] else 0.0
        closed += frac >= 1
        frac = min(max(frac, 0.0), 1.0)
        d.add_circle(cx, cy, r, c(TRACK), 64, RING_T)
        if frac > 0:
            d.path_clear()
            d.path_arc_to(cx, cy, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * frac, 64)
            d.path_stroke(c(RING_COLS[i]), 0, RING_T)
        ly = y + 44 + i * 58
        lx = x + 200
        d.add_ngon_filled(lx + 5, ly + 8, 5, c(RING_COLS[i]), 16)
        text(d, lx + 16, ly, ring["name"], "heading")
        text(d, lx + 16, ly + 18, f"{ring['value']:g} of {ring['goal']:g} {ring['unit']}", "small", MUTED)
        pct = round(ring["value"] / ring["goal"] * 100) if ring["goal"] else 0
        text(d, lx + 16, ly + 34, f"{pct}% of goal", "small", MUTED)
    text(d, cx, cy - 9, f"{closed} of {len(rings)}", "figure", INK, "cm")
    text(d, cx, cy + 12, "closed", "small", MUTED, "cm")


def chart_panel(d, x, y, w, h, chart_h):
    panel(d, x, y, w, h, "Distance this week")
    goal = STATE["goal_km"]
    km = STATE["km"]
    text(d, x + PAD, y + 30, f"km, goal {goal:g} km a day", "small", MUTED)
    px0, px1 = x + PAD + 4, x + w - PAD - 4
    top = y + 62
    base = top + chart_h
    vmax = max([1.0, goal, *km])
    slot = (px1 - px0) / max(len(km), 1)
    d.add_line(px0, base, px1, base, c(GRID), 1)
    for i, (v, day) in enumerate(zip(km, STATE["days"])):
        bh = v / vmax * chart_h
        bx = px0 + i * slot + slot * 0.22
        bw = slot * 0.56
        if bh > 0:
            d.add_rect_filled_multicolor(bx, base - bh, bx + bw, base, c(BAR_TOP), c(BAR_TOP),
                                         c(BAR_BOT), c(BAR_BOT))
        text(d, px0 + (i + 0.5) * slot, base + 6, day, "small", MUTED, "ct")
    goal_y = base - goal / vmax * chart_h
    d.add_polyline([(px0, goal_y), (px1, goal_y)], c(GOAL), 0, 1.5)
    for i, v in enumerate(km):
        text(d, px0 + (i + 0.5) * slot, base - v / vmax * chart_h - 16, f"{v:.1f}", "small", INK, "ct")


def heart_panel(d, x, y, w):
    panel(d, x, y, w, HEART_H, "Heart rate, Thursday run")
    hr = STATE["heart"]
    px0, px1 = x + 48, x + w - 16
    py0, py1 = y + 44, y + HEART_H - 26

    def ypos(v):
        return py1 - (v - HEART_LO) / (HEART_HI - HEART_LO) * (py1 - py0)

    zone = STATE["zone"]
    if len(zone) == 2:
        zlo, zhi = zone
        d.add_quad_filled(px0, ypos(zhi), px1, ypos(zhi), px1, ypos(zlo), px0, ypos(zlo), c(ZONE))
        d.add_polyline([(px0, ypos(zhi)), (px1, ypos(zhi))], c(ZONE_TEXT), 0, 1)
        d.add_polyline([(px0, ypos(zlo)), (px1, ypos(zlo))], c(ZONE_TEXT), 0, 1)
        text(d, px1 - 6, ypos(zhi) - 15, f"Zone {zlo} to {zhi} bpm", "small", ZONE_TEXT, "rt")
    for v in (60, 100, 140):
        d.add_line(px0, ypos(v), px1, ypos(v), c(GRID), 1)
        text(d, px0 - 8, ypos(v), str(v), "small", MUTED, "rm")
    if not hr:
        text(d, (px0 + px1) / 2, (py0 + py1) / 2, "No samples", "body", MUTED, "cm")
        return
    avg, peak = round(sum(hr) / len(hr)), max(hr)
    text(d, x + w - PAD, y + PAD + 1, f"Average {avg} bpm, peak {peak} bpm", "small", MUTED, "rt")
    n = len(hr)
    pts = [(px0 + i * (px1 - px0) / max(n - 1, 1), ypos(v)) for i, v in enumerate(hr)]
    for i in range(n - 1):
        (x0, y0), (x1, y1) = pts[i], pts[i + 1]
        ax, ay = pts[max(i - 1, 0)]
        bx, by = pts[min(i + 2, n - 1)]
        d.add_bezier_cubic(x0, y0, x0 + (x1 - ax) / 6, y0 + (y1 - ay) / 6,
                           x1 - (bx - x0) / 6, y1 - (by - y0) / 6, x1, y1, c(HEART), 2)
    px, py = pts[max(range(n), key=lambda i: hr[i])]
    d.add_triangle_filled(px - 4, py - 12, px + 4, py - 12, px, py - 5, c(HEART))
    d.add_ngon_filled(pts[-1][0], pts[-1][1], 3, c(HEART), 12)
    text(d, px0, py1 + 6, "0 min", "small", MUTED)
    text(d, px1, py1 + 6, f"{2 * (n - 1)} min", "small", MUTED, "rt")


def wedge(d, cx, cy, r, a0, a1, col):
    d.path_clear()
    d.path_line_to(cx, cy)
    d.path_arc_to(cx, cy, r, a0, a1, 48)
    d.path_fill_convex(c(col))


def sport_panel(d, x, y, w, h):
    panel(d, x, y, w, h, "Time by sport")
    sports = STATE["sports"]
    total = sum(s["minutes"] for s in sports)
    cx = x + PAD + PIE_D / 2
    cy = y + PAD + TITLE_H + (h - 2 * PAD - TITLE_H) / 2
    r = PIE_D / 2
    if total > 0:
        a = -math.pi / 2
        for i, s in enumerate(sports):
            if s["minutes"] <= 0:
                continue
            a1 = a + 2 * math.pi * s["minutes"] / total
            wedge(d, cx, cy, r, a, a1, SPORT_COLS[i % len(SPORT_COLS)])
            a = a1
    else:
        d.add_circle_filled(cx, cy, r, c(TRACK), 48)
    d.add_circle_filled(cx, cy, r * 0.56, c(PANEL), 48)
    hours, mins = divmod(int(total), 60)
    text(d, cx, cy, f"{hours}h {mins:02d}m", "figure", INK, "cm")

    kx = x + PAD + PIE_D + 40
    ky = y + PAD + TITLE_H
    if not sports:
        text(d, kx, ky, "No sessions this week", "body", MUTED)
    for i, s in enumerate(sports):
        ry = ky + i * KEY_ROW_H
        d.add_quad_filled(kx, ry + 5, kx + 10, ry + 5, kx + 10, ry + 15, kx, ry + 15, c(SPORT_COLS[i % len(SPORT_COLS)]))
        text(d, kx + 18, ry + KEY_ROW_H / 2, s["name"], "body", INK, "lm")
        share = s["minutes"] / total * 100 if total else 0
        m = int(s["minutes"])
        text(d, x + w - PAD, ry + KEY_ROW_H / 2, f"{m // 60}h {m % 60:02d}m   {share:.0f}%",
             "body", INK, "rm")


def draw():
    with imgui.begin_child("page", 0, 0, False):
        d = imgui.get_window_draw_list()
        x, y = imgui.get_cursor_screen_pos()
        w = imgui.get_content_region_available().x
        header(d, x, y, w)

        chart_h = STATE["chart_height"]
        row_h = max(RING_MIN_H, chart_h + CHART_EXTRA)
        x, y = reserve(w, row_h)
        ring_panel(d, x, y, RING_W, row_h)
        chart_panel(d, x + RING_W + GAP, y, w - RING_W - GAP, row_h, chart_h)

        if STATE["show_heart"]:
            x, y = reserve(w, HEART_H)
            heart_panel(d, x, y, w)

        pie_h = 2 * PAD + TITLE_H + max(PIE_D, len(STATE["sports"]) * KEY_ROW_H)
        x, y = reserve(w, pie_h)
        sport_panel(d, x, y, w, pie_h)

        imgui.set_next_item_open(STATE["notes_open"])
        STATE["notes_open"], _ = imgui.collapsing_header("Coach notes", None)
        if STATE["notes_open"]:
            imgui.text_wrapped(STATE["notes"])
