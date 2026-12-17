import meltygui_imgui as imgui

TITLE = "League table"
SIZE = (960, 640)

STATE = {
    "show_open": True,                 # the Show section is expanded
    "rows": 20,                        # clubs shown, from the top of the table
    "region_height": 400,              # height of the table region, px
    "sort": "pts",                     # column key the rows are sorted by
    "descending": True,                # highest first
    "columns": {"played": True, "won": True, "drawn": True, "lost": True,
                "gf": True, "ga": True, "gd": True, "form": True},
    "note": "Top four qualify for the Champions League, fifth and sixth for the "
            "Europa League, and the bottom three are relegated. A win is worth "
            "three points and a draw one; goal difference separates clubs level "
            "on points.",
}

FONTS = {"title": ("sans-bold", 20), "icon": ("icons", 13)}
FONT = {}
IMAGES = {}
IMAGE = {}

# Layout values, px. Change a width or spacing here.
PAD = 8
BADGE_RADIUS = 6
MARK_SIZE = 14
MARK_GAP = 4
CARET_WIDTH = 10
SLIDER_WIDTH = 240
COMBO_WIDTH = 200
REGION_MIN, REGION_MAX = 160, 600
CARET_DOWN, CARET_UP = "", ""  # icons font glyphs

# Colours, RGBA floats. Zones and value tints are translucent over the row stripes.
GREEN = (0.20, 0.60, 0.34, 1.0)
AMBER = (0.93, 0.66, 0.12, 1.0)
RED = (0.80, 0.22, 0.22, 1.0)
BLUE = (0.22, 0.46, 0.85, 1.0)
WHITE = (1.0, 1.0, 1.0, 1.0)
ZONE_CHAMPIONS = (0.20, 0.60, 0.34, 0.35)
ZONE_EUROPA = (0.22, 0.46, 0.85, 0.30)
ZONE_RELEGATION = (0.80, 0.22, 0.22, 0.35)
GOAL_DIFF_UP = (0.20, 0.60, 0.34, 0.22)
GOAL_DIFF_DOWN = (0.80, 0.22, 0.22, 0.22)
SORT_COLUMN = (0.25, 0.45, 0.80, 0.20)
HEADER_ROW = (0.20, 0.22, 0.27, 1.0)
TOTAL_ROW = (0.26, 0.29, 0.36, 1.0)
FORM_COLOUR = {"W": GREEN, "D": AMBER, "L": RED}

FIXED, STRETCH = "fixed", "stretch"
# key, heading, text align, width kind, width px or stretch weight
COLUMNS = [
    ("pos", "Pos", "center", FIXED, 48),
    ("club", "Club", "left", STRETCH, 3),
    ("played", "P", "right", FIXED, 44),
    ("won", "W", "right", FIXED, 40),
    ("drawn", "D", "right", FIXED, 40),
    ("lost", "L", "right", FIXED, 40),
    ("gf", "GF", "right", FIXED, 44),
    ("ga", "GA", "right", FIXED, 44),
    ("gd", "GD", "right", FIXED, 48),
    ("pts", "Pts", "right", FIXED, 52),
    ("form", "Form", "left", STRETCH, 2),
]
NAMES = {"pos": "Position", "club": "Club", "played": "Played", "won": "Won", "drawn": "Drawn",
         "lost": "Lost", "gf": "Goals for", "ga": "Goals against", "gd": "Goal difference",
         "pts": "Points", "form": "Form"}
OPTIONAL = ("played", "won", "drawn", "lost", "gf", "ga", "gd", "form")
SORT_KEYS = [key for key, *_ in COLUMNS if key != "form"]
SUM_KEYS = ("played", "won", "drawn", "lost", "gf", "ga", "gd", "pts")
LEGEND = [(GREEN, "Champions League"), (BLUE, "Europa League"), (RED, "Relegation"),
          (GREEN, "Form: win"), (AMBER, "Form: draw"), (RED, "Form: loss")]

# name, badge colour, won, drawn, lost, goals for, goals against, last five, oldest first
CLUBS = [
    ("Ashford Rovers", (0.80, 0.10, 0.15), 16, 5, 3, 50, 21, "WWDWW"),
    ("Brentmoor City", (0.10, 0.35, 0.75), 15, 4, 5, 46, 24, "WLWWW"),
    ("Callow Town", (0.95, 0.75, 0.10), 14, 5, 5, 43, 25, "DWWLW"),
    ("Dunmere Albion", (0.10, 0.55, 0.30), 13, 6, 5, 41, 27, "WDDWL"),
    ("Eastholm FC", (0.55, 0.10, 0.55), 12, 7, 5, 39, 26, "LWDWD"),
    ("Fenwick Wanderers", (0.20, 0.20, 0.25), 12, 5, 7, 36, 29, "WLWLW"),
    ("Garston Park", (0.90, 0.45, 0.10), 11, 7, 6, 35, 28, "DDWLW"),
    ("Harrowgate", (0.15, 0.60, 0.80), 11, 6, 7, 35, 31, "LWDWL"),
    ("Ilkley Crown", (0.60, 0.20, 0.10), 10, 7, 7, 32, 30, "WDLDW"),
    ("Jarrow Hill", (0.30, 0.30, 0.70), 10, 5, 9, 31, 33, "LLWWD"),
    ("Kettering Vale", (0.10, 0.10, 0.10), 9, 7, 8, 29, 30, "DWLLW"),
    ("Lowmoor Borough", (0.85, 0.85, 0.20), 9, 6, 9, 30, 34, "LDWLL"),
    ("Marlow Green", (0.20, 0.70, 0.45), 8, 7, 9, 28, 31, "WLDLD"),
    ("Northgate United", (0.75, 0.05, 0.35), 8, 6, 10, 26, 35, "LLDWL"),
    ("Oakhurst", (0.40, 0.25, 0.15), 7, 8, 9, 25, 32, "DDLWL"),
    ("Porthaven", (0.05, 0.45, 0.60), 7, 6, 11, 24, 36, "LWLLD"),
    ("Quarry Rangers", (0.50, 0.50, 0.50), 6, 8, 10, 23, 34, "DLDLW"),
    ("Redmere", (0.95, 0.40, 0.45), 6, 5, 13, 22, 41, "LLLWL"),
    ("Stanbury Town", (0.35, 0.65, 0.20), 4, 7, 13, 19, 40, "LDLLL"),
    ("Thornbury", (0.25, 0.25, 0.25), 3, 6, 15, 17, 44, "LLLDL"),
]


class face:         # with face("title"): imgui.text("Heading")
    def __init__(self, name):
        self.font = FONT.get(name)

    def __enter__(self):
        if self.font is not None:
            imgui.push_font(self.font)

    def __exit__(self, *exc):
        if self.font is not None:
            imgui.pop_font()


def build_rows():
    rows = []
    for name, colour, won, drawn, lost, scored, conceded, form in CLUBS:
        rows.append({"club": name, "colour": colour, "played": won + drawn + lost, "won": won,
                     "drawn": drawn, "lost": lost, "gf": scored, "ga": conceded,
                     "gd": scored - conceded, "pts": 3 * won + drawn, "form": form})
    rows.sort(key=lambda r: (r["pts"], r["gd"], r["gf"]), reverse=True)
    for pos, row in enumerate(rows, 1):
        row["pos"] = pos
    return rows


ROWS = build_rows()  # league order; the table shows the top STATE["rows"] of these, then sorts them


def u32(colour):
    return imgui.get_color_u32_rgba(*colour)


def sort_key():
    return STATE["sort"] if STATE["sort"] in SORT_KEYS else "pts"


def visible_rows():
    top = ROWS[:max(0, STATE["rows"])]
    return sorted(top, key=lambda r: r[sort_key()], reverse=STATE["descending"])


def shown_columns():
    return [c for c in COLUMNS if STATE["columns"].get(c[0], True)]


def zone_colour(pos):
    if pos <= 4:
        return ZONE_CHAMPIONS
    if pos <= 6:
        return ZONE_EUROPA
    if pos > len(ROWS) - 3:
        return ZONE_RELEGATION
    return None


def aligned_text(text, align):
    if align != "left":
        room = imgui.get_content_region_available().x
        offset = room - imgui.calc_text_size(text).x
        offset = max(0.0, offset if align == "right" else offset / 2)
        pos = imgui.get_cursor_pos()
        imgui.set_cursor_pos((pos.x + offset, pos.y))
    imgui.text(text)


def header_cell(key, heading, align):
    """Paints one header; returns True when it is clicked."""
    room = imgui.get_content_region_available()
    clicked = imgui.invisible_button("sort_" + key, room.x, imgui.get_frame_height())
    p0, p1 = imgui.get_item_rect_min(), imgui.get_item_rect_max()
    marked = key == sort_key()
    right = p1.x - (CARET_WIDTH + PAD if marked else 0)
    text_w = imgui.calc_text_size(heading).x
    x = {"left": p0.x, "right": right - text_w, "center": (p0.x + right - text_w) / 2}[align]
    y = p0.y + (imgui.get_frame_height() - imgui.get_text_line_height()) / 2
    draw = imgui.get_window_draw_list()
    draw.add_text(x, y, u32(WHITE), heading)
    if marked:
        if FONT.get("icon") is not None:
            imgui.push_font(FONT["icon"])
            draw.add_text(p1.x - CARET_WIDTH, y, u32(WHITE), CARET_DOWN if STATE["descending"] else CARET_UP)
            imgui.pop_font()
        else:
            draw.add_text(p1.x - CARET_WIDTH, y, u32(WHITE), "v" if STATE["descending"] else "^")
    return clicked


def club_cell(row):
    x, y = imgui.get_cursor_screen_pos()
    line = imgui.get_text_line_height()
    imgui.get_window_draw_list().add_circle_filled(x + BADGE_RADIUS, y + line / 2, BADGE_RADIUS,
                                                   u32(row["colour"] + (1.0,)), 16)
    imgui.dummy(BADGE_RADIUS * 2, line)
    imgui.same_line(0, 6)
    imgui.text_wrapped(row["club"])


def form_cell(form):
    draw = imgui.get_window_draw_list()
    for i, result in enumerate(form):
        if i:
            imgui.same_line(0, MARK_GAP)
        x, y = imgui.get_cursor_screen_pos()
        top = y + (imgui.get_text_line_height() - MARK_SIZE) / 2
        draw.add_rect_filled(x, top, x + MARK_SIZE, top + MARK_SIZE, u32(FORM_COLOUR[result]), 3)
        draw.add_text(x + 3, top, u32(WHITE), result)
        imgui.dummy(MARK_SIZE, imgui.get_text_line_height())


def cell_background(row, key):
    if key == sort_key():
        imgui.table_set_background_color(imgui.TABLE_BACKGROUND_TARGET_CELL_BG, u32(SORT_COLUMN))
    colour = None
    if key == "pos":
        colour = zone_colour(row["pos"])
    elif key == "gd" and row["gd"]:
        colour = GOAL_DIFF_UP if row["gd"] > 0 else GOAL_DIFF_DOWN
    if colour is not None:
        imgui.table_set_background_color(imgui.TABLE_BACKGROUND_TARGET_CELL_BG, u32(colour))


def body_cell(row, key, align):
    if key == "club":
        club_cell(row)
    elif key == "form":
        form_cell(row["form"])
    else:
        aligned_text(str(row[key]), align)


def totals_row(rows, shown):
    imgui.table_next_row()
    imgui.table_set_background_color(imgui.TABLE_BACKGROUND_TARGET_ROW_BG0, u32(TOTAL_ROW))
    for key, _heading, align, _kind, _size in shown:
        imgui.table_next_column()
        if key == "club":
            imgui.text("Total, %d clubs" % len(rows))
        elif key in SUM_KEYS:
            aligned_text(str(sum(r[key] for r in rows)), align)


def league_table():
    shown = shown_columns()
    flags = (imgui.TABLE_SCROLL_X | imgui.TABLE_SCROLL_Y | imgui.TABLE_ROW_BACKGROUND
             | imgui.TABLE_BORDERS_INNER_HORIZONTAL)
    height = imgui.get_content_region_available().y
    if not imgui.begin_table("league", len(shown), flags, 0, height):
        return
    imgui.table_setup_scroll_freeze(2, 1)  # Pos and Club stay in view while scrolling sideways
    for _key, heading, _align, kind, size in shown:
        if kind == FIXED:
            imgui.table_setup_column(heading, imgui.TABLE_COLUMN_WIDTH_FIXED, float(size))
        else:
            imgui.table_setup_column(heading, imgui.TABLE_COLUMN_WIDTH_STRETCH, float(size))

    imgui.table_next_row()
    imgui.table_set_background_color(imgui.TABLE_BACKGROUND_TARGET_ROW_BG0, u32(HEADER_ROW))
    for key, heading, align, _kind, _size in shown:
        imgui.table_next_column()
        if header_cell(key, heading, align):
            if STATE["sort"] == key:
                STATE["descending"] = not STATE["descending"]
            else:
                STATE["sort"] = key
                STATE["descending"] = key not in ("pos", "club")

    rows = visible_rows()
    for row in rows:
        imgui.table_next_row()
        for key, _heading, align, _kind, _size in shown:
            imgui.table_next_column()
            cell_background(row, key)
            body_cell(row, key, align)
    totals_row(rows, shown)
    imgui.end_table()


def show_section():
    imgui.set_next_item_open(STATE["show_open"])
    STATE["show_open"], _ = imgui.collapsing_header("Show", None)
    if not STATE["show_open"]:
        return
    imgui.set_next_item_width(SLIDER_WIDTH)
    _, STATE["rows"] = imgui.slider_int("Clubs shown", STATE["rows"], 0, len(ROWS))
    imgui.same_line()
    imgui.set_next_item_width(SLIDER_WIDTH)
    _, STATE["region_height"] = imgui.slider_int("Table height", STATE["region_height"], REGION_MIN, REGION_MAX)
    imgui.set_next_item_width(COMBO_WIDTH)
    _, index = imgui.combo("Sort by", SORT_KEYS.index(sort_key()), [NAMES[k] for k in SORT_KEYS])
    STATE["sort"] = SORT_KEYS[index]
    imgui.same_line()
    _, STATE["descending"] = imgui.checkbox("Highest first", STATE["descending"])
    for key in OPTIONAL:
        _, shown = imgui.checkbox(NAMES[key], STATE["columns"].get(key, True))
        STATE["columns"][key] = shown
        imgui.same_line()


def legend():
    draw = imgui.get_window_draw_list()
    line = imgui.get_text_line_height()
    for i, (colour, label) in enumerate(LEGEND):
        if i:
            imgui.same_line(0, 16)
        x, y = imgui.get_cursor_screen_pos()
        top = y + (line - 10) / 2
        draw.add_rect_filled(x, top, x + 10, top + 10, u32(colour), 2)
        imgui.dummy(10, line)
        imgui.same_line(0, 6)
        imgui.text(label)


def draw():
    with face("title"):
        imgui.text("Premier League, 2026/27")
    imgui.text_disabled("Matchday 24 of 38")
    imgui.spacing()
    show_section()
    imgui.spacing()
    with imgui.begin_child("table_region", 0, STATE["region_height"], True):
        league_table()
    imgui.spacing()
    imgui.text_wrapped(STATE["note"])
    imgui.spacing()
    legend()
