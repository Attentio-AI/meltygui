import math

import meltygui_imgui as imgui

TITLE = "Customer reviews"
SIZE = (700, 800)

# Layout values
SORTS = ("Most helpful", "Most recent", "Highest rated", "Lowest rated")
SORT_KEYS = (
    lambda r: -r["helpful"],
    lambda r: r["age_days"],
    lambda r: -r["stars"],
    lambda r: r["stars"],
)
REGION_MIN, REGION_MAX = 320, 900   # range of the review column slider
CARD_BG = (0.98, 0.98, 0.99, 1.0)
CARD_EDGE = (0.84, 0.85, 0.88, 1.0)
CARD_ROUNDING = 6
CARD_PAD = 10                       # space above and below a card's content
CARD_INDENT = 14                    # space left of a card's content
CARD_GAP = 10                       # space between two review cards
AVATAR_R = 12
AVATAR_COLOURS = ((0.36, 0.52, 0.80, 1.0), (0.80, 0.42, 0.36, 1.0), (0.40, 0.66, 0.46, 1.0))
STAR_R = 6.5
STAR_STEP = 15                      # distance between two stars
GOLD = (0.96, 0.67, 0.12, 1.0)
STAR_EMPTY = (0.80, 0.81, 0.84, 1.0)
INK = (0.12, 0.13, 0.16, 1.0)
SUMMARY_LEFT_W = 150                # width of the big average beside the bars
BAR_H = 16
CONTROL_W = 130                     # sort combo width
SLIDER_W = 120

# Everything that changes at run time. BREAKS: the numbers along which the layout wraps.
STATE = {
    "show_summary": True,
    "region_width": 668,
    "sort": 0,
    "reviews": [
        {"name": "Marta Kowalski", "verified": True, "stars": 5, "title": "Better than I expected",
         "age_days": 3, "helpful": 41,
         "body": "I bought this for the kitchen after two weeks of comparing models. The build feels solid, "
                 "the lid seals properly and the timer is loud enough to hear from the other room. Cleaning "
                 "takes about a minute with the removable tray. I would buy it again."},
        {"name": "Tom Abara", "verified": True, "stars": 3, "title": "Good, but the cord is short",
         "age_days": 12, "helpful": 17,
         "body": "Works as described and heats evenly. The cord is short enough that I had to move the power "
                 "strip closer to the counter, which is not ideal. The manual also skips the cleaning section "
                 "completely, so I had to look up the steps online. For the price it is fine, though I "
                 "expected a little more."},
        {"name": "Priya Nair", "verified": False, "stars": 4, "title": "Solid for daily use",
         "age_days": 25, "helpful": 9,
         "body": "We have used it every morning for four months now and it has not missed a beat. The first "
                 "week took some getting used to because the default setting runs hotter than I like, but the "
                 "menu lets you change that in two taps and the setting is remembered after a power cut. Noise "
                 "is low enough that it does not wake the baby in the next room, which is the main reason I "
                 "wanted one. Two things would make it perfect: a larger water window and a clearer light for "
                 "when the tank is empty. Neither is a dealbreaker, and the support team answered my warranty "
                 "question within a day."},
        {"name": "Jonas Berg", "verified": True, "stars": 1, "title": "Stopped working after a month",
         "age_days": 40, "helpful": 58,
         "body": "It stopped heating on day 31. Support asked me to descale it, which I did, and that did not help."},
        {"name": "Aiko Sato", "verified": True, "stars": 4, "title": "Quiet and compact",
         "age_days": 61, "helpful": 6,
         "body": "Fits under the cabinet and is quiet."},
    ],
}
BREAKS = ("region_width",)

STAR_OUTER = [-math.pi / 2 + k * 2 * math.pi / 5 for k in range(5)]
STAR_INNER = [a + math.pi / 5 for a in STAR_OUTER]
STAR_INNER_R = 0.42                 # inner radius as a fraction of the outer


def star(draw, cx, cy, col):
    # A star is a filled pentagon in the middle plus five triangles for the points.
    outer = [(cx + STAR_R * math.cos(a), cy + STAR_R * math.sin(a)) for a in STAR_OUTER]
    inner = [(cx + STAR_R * STAR_INNER_R * math.cos(a), cy + STAR_R * STAR_INNER_R * math.sin(a))
             for a in STAR_INNER]
    draw.path_clear()
    for x, y in inner:
        draw.path_line_to(x, y)
    draw.path_fill_convex(col)
    for k in range(5):
        draw.add_triangle_filled(*outer[k], *inner[k - 1], *inner[k], col)


def stars_row(value):
    draw = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    for k in range(5):
        star(draw, x + STAR_R + 1 + k * STAR_STEP, y + STAR_R + 1, GOLD if k < value else STAR_EMPTY)
    imgui.dummy(5 * STAR_STEP, 2 * STAR_R + 2)


def panel(width, body):
    # Paints a rounded card behind what body draws: body goes on channel 1, the card on channel 0.
    draw = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    draw.channels_split(2)
    draw.channels_set_current(1)
    imgui.push_style_color(imgui.COLOR_TEXT, *INK)
    imgui.push_text_wrap_pos(imgui.get_cursor_pos_x() + width - CARD_INDENT)
    with imgui.begin_group():
        imgui.dummy(0, CARD_PAD)
        imgui.indent(CARD_INDENT)
        body()
        imgui.unindent(CARD_INDENT)
        imgui.dummy(0, CARD_PAD)
    imgui.pop_text_wrap_pos()
    imgui.pop_style_color()
    bottom = imgui.get_item_rect_max().y
    draw.channels_set_current(0)
    draw.add_rect_filled(x, y, x + width, bottom, CARD_BG, CARD_ROUNDING)
    draw.add_rect(x, y, x + width, bottom, CARD_EDGE, CARD_ROUNDING)
    draw.channels_merge()


def summary_body(reviews):
    count = len(reviews)
    average = sum(r["stars"] for r in reviews) / count if count else 0.0
    with imgui.begin_group():
        imgui.set_window_font_scale(2.0)
        imgui.text(f"{average:.1f}")
        imgui.set_window_font_scale(1.0)
        stars_row(round(average))
        imgui.text_disabled(f"{count} reviews" if count else "No ratings yet")
    left_w = imgui.get_item_rect_size().x
    imgui.same_line(0, max(16, SUMMARY_LEFT_W - left_w))
    with imgui.begin_group():
        for s in (5, 4, 3, 2, 1):
            n = sum(1 for r in reviews if r["stars"] == s)
            fraction = n / count if count else 0.0
            bar_w = imgui.get_content_region_available().x - CARD_INDENT
            imgui.progress_bar(fraction, (bar_w, BAR_H), f"{s} stars  {n}")


def name_row(r, i):
    draw = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    row_y = imgui.get_cursor_pos_y()
    draw.add_circle_filled(x + AVATAR_R, y + AVATAR_R, AVATAR_R, AVATAR_COLOURS[i % len(AVATAR_COLOURS)], 24)
    imgui.dummy(2 * AVATAR_R, 2 * AVATAR_R)
    imgui.same_line(0, 8)
    imgui.set_cursor_pos_y(row_y + (2 * AVATAR_R - imgui.get_text_line_height()) / 2)
    imgui.text(r["name"])
    if r["verified"]:
        imgui.same_line()
        imgui.text_disabled("Verified purchase")


def review_body(i, r):
    name_row(r, i)
    stars_row(r["stars"])
    imgui.same_line()
    imgui.text_disabled(f"{r['stars']} out of 5")
    imgui.text_colored(r["title"], *INK)
    imgui.text_wrapped(r["body"])
    imgui.spacing()
    imgui.text_disabled("Helpful?")
    imgui.same_line()
    imgui.push_id(str(i))
    if imgui.button(f"Yes ({r['helpful']})"):
        r["helpful"] += 1
    imgui.same_line()
    imgui.button("No")
    imgui.same_line()
    imgui.text_disabled("Report")
    imgui.pop_id()


def draw():
    reviews = STATE["reviews"]

    imgui.set_window_font_scale(1.5)
    imgui.text(TITLE)
    imgui.set_window_font_scale(1.0)
    imgui.spacing()

    _, STATE["show_summary"] = imgui.checkbox("Show summary", STATE["show_summary"])
    imgui.same_line()
    imgui.set_next_item_width(CONTROL_W)
    _, STATE["sort"] = imgui.combo("Sort by", STATE["sort"], list(SORTS))
    imgui.same_line()
    imgui.set_next_item_width(SLIDER_W)
    _, STATE["region_width"] = imgui.slider_int("Width", STATE["region_width"], REGION_MIN, REGION_MAX)
    imgui.same_line()
    imgui.button("Write a review")
    imgui.spacing()

    if STATE["show_summary"]:
        panel(imgui.get_content_region_available().x, lambda: summary_body(reviews))
        imgui.spacing()

    child_h = max(1, imgui.get_content_region_available().y)
    key = SORT_KEYS[STATE["sort"]]
    with imgui.begin_child("reviews", STATE["region_width"], child_h):
        if not reviews:
            imgui.text_disabled("No reviews yet. Be the first to review this product.")
        for i in sorted(range(len(reviews)), key=lambda i: key(reviews[i])):
            panel(imgui.get_content_region_available().x, lambda i=i: review_body(i, reviews[i]))
            imgui.dummy(0, CARD_GAP)
