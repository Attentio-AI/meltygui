import math

import meltygui_imgui as imgui

TITLE = "Weather"          # what the screen is
SIZE = (1000, 680)         # the window it is designed for

FONTS = {"title": ("sans-bold", 22), "panel": ("sans-bold", 14)}
FONT = {}                  # filled by the program: name -> font, missing faces are left out

STATE = {
    "show_rain": True,     # checkbox: shows or hides the rainfall card; the sun card takes its width
    "chart_height": 190,   # slider: height of the temperature and wind row, in px
    "alerts": [            # one row per alert; an empty list shows "No active alerts"
        "Gale warning for the harbour mouth from 18:00",
        "Heavy rain expected before 09:00 tomorrow",
    ],
    "summary": (           # text: wraps onto as many lines as it needs
        "Showers ease by mid-morning, leaving a bright afternoon with light north-westerly winds. "
        "The harbour stays rough at the mouth until the evening, and a gale warning is in force from 18:00. "
        "Temperatures peak near 15 degrees around 13:00 before cooling quickly after sunset. "
        "Rain returns late tonight, with 4 to 8 mm expected along the coast."
    ),
}

# Sizes and spacings, in px
PAD = 12                   # inside each card
GAP = 10                   # between cards
CARD_ROUND = 6
SIDE_W = 280               # the wind card, and the sun card beside the rainfall card
AREA_H = 120               # height of the rainfall and sun pictures
AXIS_W = 30                # room for the temperature labels on the left of the chart
LABEL_H = 18               # room for the hour labels under a chart
CHART_MIN, CHART_MAX = 80, 320

# Colours, as (r, g, b, a)
CARD = (0.13, 0.16, 0.21, 1.0)
CARD_EDGE = (0.22, 0.26, 0.33, 1.0)
MUTED = (0.62, 0.67, 0.75, 1.0)
GRID = (1.0, 1.0, 1.0, 0.09)
TEMP_LINE = (1.0, 0.62, 0.26, 1.0)
TEMP_FILL = (1.0, 0.62, 0.26, 0.16)
RAIN_BAR = (0.33, 0.62, 0.96, 1.0)
SUN = (1.0, 0.83, 0.3, 1.0)
NEEDLE = (0.95, 0.38, 0.34, 1.0)
AMBER = (0.98, 0.72, 0.2, 1.0)
SKY_TOP = (0.12, 0.2, 0.38, 1.0)     # gradient of the sun card, top to horizon
SKY_LOW = (0.42, 0.3, 0.22, 1.0)
SKY_STRIPS = 24

# Data: hourly values for today, from midnight
TEMP = [6.1, 5.8, 5.4, 5.2, 5.0, 5.3, 6.2, 7.8, 9.4, 11.0, 12.6, 13.9,
        14.8, 15.2, 15.0, 14.2, 12.9, 11.4, 10.2, 9.3, 8.6, 7.9, 7.2, 6.6]    # degrees C
RAIN = [0, 0, 0, 0, 0, 0, 0, 0.2, 0.6, 1.4, 2.1, 2.6, 1.8, 0.9, 0.4, 0.2, 0.1,
        0, 0, 0, 0.3, 0.8, 1.2, 1.5]                                              # mm per hour
HOURS = len(TEMP)
TEMP_LO, TEMP_HI = 4, 16
TEMP_GRID = (4, 8, 12, 16)
RAIN_MAX = 3.0
WIND_DEG, WIND_KMH, WIND_GUST = 315, 18, 31
WIND_NAME = "NW"
SUNRISE, SUNSET, NOW = 7 + 12 / 60, 16 + 48 / 60, 13 + 20 / 60   # decimal hours


def packed(rgba):
    return imgui.get_color_u32_rgba(*rgba)


def mix(a, b, t):
    return tuple(p + (q - p) * t for p, q in zip(a, b))


class face:  # with face("title"): imgui.text("Heading")
    def __init__(self, name):
        self.font = FONT.get(name)

    def __enter__(self):
        if self.font is not None:
            imgui.push_font(self.font)

    def __exit__(self, *exc):
        if self.font is not None:
            imgui.pop_font()


def heading(text):
    with face("panel"):
        imgui.text(text)


def wrapped(text, width):
    imgui.push_text_wrap_pos(imgui.get_cursor_pos().x + width)
    imgui.text(text)
    imgui.pop_text_wrap_pos()


def clock(hours):
    return f"{int(hours):02d}:{round(hours % 1 * 60):02d}"


def centred_text(dl, cx, y, text, rgba):
    dl.add_text(cx - imgui.calc_text_size(text).x / 2, y, packed(rgba), text)


def card(x, y, w, body):
    """Paint a card at (x, y) that is w wide; body(inner_w) lays out its content. Returns the card's bottom.
    The content draws on channel 1 and the card background on channel 0, drawn behind it."""
    dl = imgui.get_window_draw_list()
    dl.channels_split(2)
    dl.channels_set_current(1)
    imgui.set_cursor_screen_pos((x + PAD, y + PAD))
    with imgui.begin_group():
        body(w - 2 * PAD)
    bottom = imgui.get_item_rect_max().y + PAD
    dl.channels_set_current(0)
    dl.add_rect_filled(x, y, x + w, bottom, packed(CARD), CARD_ROUND)
    dl.add_rect(x, y, x + w, bottom, packed(CARD_EDGE), CARD_ROUND)
    dl.channels_merge()
    return bottom


def temp_y(t, top, bottom):
    return bottom - (t - TEMP_LO) / (TEMP_HI - TEMP_LO) * (bottom - top)


def hour_x(h, left, right):
    return left + (right - left) * h / (HOURS - 1)


def temperature_body(inner_w, chart_h):
    hi, lo = max(TEMP), min(TEMP)
    heading("Temperature, today")
    imgui.text_colored(f"High {hi:.0f}°C at {TEMP.index(hi):02d}:00, low {lo:.0f}°C at {TEMP.index(lo):02d}:00", *MUTED)
    x, y = imgui.get_cursor_screen_pos()
    imgui.dummy(inner_w, chart_h)
    dl = imgui.get_window_draw_list()
    left, right = x + AXIS_W, x + inner_w - 8
    top, bottom = y + 8, y + chart_h - LABEL_H
    for t in TEMP_GRID:
        gy = temp_y(t, top, bottom)
        dl.add_line(left, gy, right, gy, packed(GRID))
        dl.add_text(x, gy - 7, packed(MUTED), f"{t}")
    pts = [(hour_x(i, left, right), temp_y(t, top, bottom)) for i, t in enumerate(TEMP)]
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        dl.add_quad_filled(ax, ay, bx, by, bx, bottom, ax, bottom, packed(TEMP_FILL))
        reach = (bx - ax) / 3
        dl.add_bezier_cubic(ax, ay, ax + reach, ay, bx - reach, by, bx, by, packed(TEMP_LINE), 2.5)
    now_x = hour_x(NOW, left, right)
    dl.add_line(now_x, top, now_x, bottom, packed((1.0, 1.0, 1.0, 0.3)))
    dl.add_text(now_x + 4, top, packed(MUTED), "Now")
    dl.add_circle_filled(*pts[round(NOW)], 4, packed(TEMP_LINE), 16)
    for h in (0, 6, 12, 18):
        centred_text(dl, hour_x(h, left, right), bottom + 4, f"{h:02d}", MUTED)


def rain_body(inner_w):
    heading(f"Rainfall, {sum(RAIN):.1f} mm today")
    x, y = imgui.get_cursor_screen_pos()
    imgui.dummy(inner_w, AREA_H)
    dl = imgui.get_window_draw_list()
    left, right = x + 6, x + inner_w - 6
    top, bottom = y + 6, y + AREA_H - LABEL_H
    slot = (right - left) / HOURS
    for i, mm in enumerate(RAIN):
        bar = mm / RAIN_MAX * (bottom - top)
        bx = left + i * slot
        if bar > 0:
            dl.add_rect_filled(bx + 2, bottom - bar, bx + slot - 2, bottom, packed(RAIN_BAR), 2)
    dl.add_line(left, bottom, right, bottom, packed(GRID))
    for h in (0, 6, 12, 18):
        centred_text(dl, left + (h + 0.5) * slot, bottom + 4, f"{h:02d}", MUTED)


def wind_body(inner_w, chart_h):
    heading(f"Wind, {WIND_KMH} km/h {WIND_NAME}")
    x, y = imgui.get_cursor_screen_pos()
    imgui.dummy(inner_w, chart_h)
    dl = imgui.get_window_draw_list()
    cx, cy = x + inner_w / 2, y + chart_h / 2 - 9
    r = min(inner_w / 2 - 26, chart_h / 2 - 34)
    dl.add_circle(cx, cy, r, packed(CARD_EDGE), 48, 1.5)
    for k in range(8):
        a = k * math.pi / 4
        dl.add_line(cx + (r - 5) * math.sin(a), cy - (r - 5) * math.cos(a),
                    cx + r * math.sin(a), cy - r * math.cos(a), packed(CARD_EDGE), 1.5)
    for name, deg in (("N", 0), ("E", 90), ("S", 180), ("W", 270)):
        a = math.radians(deg)
        centred_text(dl, cx + (r + 12) * math.sin(a), cy - (r + 12) * math.cos(a) - 7, name, MUTED)
    a = math.radians(WIND_DEG)
    tip = (cx + r * 0.8 * math.sin(a), cy - r * 0.8 * math.cos(a))
    side = (6 * math.cos(a), 6 * math.sin(a))
    dl.add_triangle_filled(tip[0], tip[1], cx + side[0], cy + side[1], cx - side[0], cy - side[1], packed(NEEDLE))
    dl.add_circle_filled(cx, cy, 3, packed(NEEDLE), 12)
    centred_text(dl, cx, y + chart_h - 14, f"Gusts {WIND_GUST} km/h", MUTED)


def sun_body(inner_w):
    heading(f"Sun, {clock(SUNRISE)} to {clock(SUNSET)}")
    x, y = imgui.get_cursor_screen_pos()
    imgui.dummy(inner_w, AREA_H)
    dl = imgui.get_window_draw_list()
    cx, base = x + inner_w / 2, y + AREA_H - 44
    r = min(inner_w / 2 - 30, AREA_H - 50)
    for k in range(SKY_STRIPS):  # thin bands: a single quad's diagonal would show in a tall gradient
        top, bottom = mix(SKY_TOP, SKY_LOW, k / SKY_STRIPS), mix(SKY_TOP, SKY_LOW, (k + 1) / SKY_STRIPS)
        dl.add_rect_filled_multicolor(x, y + AREA_H * k / SKY_STRIPS, x + inner_w, y + AREA_H * (k + 1) / SKY_STRIPS,
                                      packed(top), packed(top), packed(bottom), packed(bottom))
    dl.path_clear()
    dl.path_arc_to(cx, base, r, math.pi, 2 * math.pi, 48)
    dl.path_stroke(packed(SUN), 0, 2.5)
    dl.add_line(cx - r - 12, base, cx + r + 12, base, packed(GRID))
    frac = min(max((NOW - SUNRISE) / (SUNSET - SUNRISE), 0.0), 1.0)
    a = math.pi + math.pi * frac
    dl.add_circle_filled(cx + r * math.cos(a), base + r * math.sin(a), 6, packed(SUN), 24)
    centred_text(dl, cx - r, base + 6, clock(SUNRISE), MUTED)
    centred_text(dl, cx + r, base + 6, clock(SUNSET), MUTED)
    centred_text(dl, cx, base + 22, f"Daylight {clock(SUNSET - SUNRISE)}", MUTED)


def notes_body(inner_w):
    heading("Forecast notes")
    wrapped(STATE["summary"], inner_w)
    imgui.spacing()
    heading(f"Alerts ({len(STATE['alerts'])})")
    if not STATE["alerts"]:
        imgui.text_colored("No active alerts", *MUTED)
    for text in STATE["alerts"]:
        x, y = imgui.get_cursor_screen_pos()
        imgui.get_window_draw_list().add_rect_filled(x, y + 4, x + 8, y + 12, packed(AMBER), 2)
        imgui.set_cursor_screen_pos((x + 16, y))
        wrapped(text, inner_w - 16)


def header():
    with face("title"):
        imgui.text(TITLE)
    imgui.text_colored("Harbour station, Tuesday 15 December, updated 06:40", *MUTED)
    _, STATE["show_rain"] = imgui.checkbox("Show rainfall", STATE["show_rain"])
    imgui.same_line(0, 24)
    imgui.set_next_item_width(240)
    _, STATE["chart_height"] = imgui.slider_int("Chart height", STATE["chart_height"], CHART_MIN, CHART_MAX)


def draw():
    header()
    imgui.dummy(0, GAP)
    x0, y = imgui.get_cursor_screen_pos()
    width = imgui.get_content_region_available().x
    chart_h = STATE["chart_height"]

    temp_w = width - SIDE_W - GAP
    bottom = card(x0, y, temp_w, lambda w: temperature_body(w, chart_h))
    bottom = max(bottom, card(x0 + temp_w + GAP, y, SIDE_W, lambda w: wind_body(w, chart_h)))
    y = bottom + GAP

    if STATE["show_rain"]:
        rain_w = width - SIDE_W - GAP
        bottom = card(x0, y, rain_w, rain_body)
        bottom = max(bottom, card(x0 + rain_w + GAP, y, SIDE_W, sun_body))
    else:
        bottom = card(x0, y, width, sun_body)
    y = bottom + GAP

    bottom = card(x0, y, width, notes_body)
    imgui.set_cursor_screen_pos((x0, bottom))
