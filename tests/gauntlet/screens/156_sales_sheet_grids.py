import meltygui_imgui as imgui

TITLE = "Monthly sales by region"
SIZE = (1000, 640)

FONTS = {"title": ("sans-bold", 18)}
FONT = {}
IMAGES = {}
IMAGE = {}


class face:  # with face("title"): imgui.text("Heading")
    def __init__(self, name):
        self.font = FONT.get(name)

    def __enter__(self):
        if self.font is not None:
            imgui.push_font(self.font)

    def __exit__(self, *exc):
        if self.font is not None:
            imgui.pop_font()


# Sizes and colours: change these to restyle the sheet
FIRST_COL_WIDTH = 150        # the frozen region column
MONTH_COL_WIDTH = 72         # each month column
NOTE_COL_WEIGHT = 1.0        # the notes column stretches by this weight
NOTE_MIN_WIDTH = 300         # the table scrolls sideways past this notes width
REGIONS_PER_LINE = 4         # region checkboxes per line in the Regions section
COMBO_WIDTH = 140
SLIDER_WIDTH = 170
LEGEND_WIDTH = 160
LEGEND_HEIGHT = 10
STATUS_GAP = 8
MIN_SHEET_HEIGHT = 80
HEAT_LOW = (0.93, 0.96, 1.0)     # colour of the lowest value
HEAT_HIGH = (0.12, 0.36, 0.76)   # colour of the highest value
HEAT_LIGHT_TEXT_FROM = 0.55      # cells at or above this fraction get white text, the rest dark text
HEAT_LIGHT_TEXT = (0.08, 0.09, 0.12, 1.0)
LEGEND_STEPS = 40
TOTAL_ROW_BG = (0.86, 0.87, 0.90, 1.0)
TABLE_FLAGS = imgui.TABLE_SCROLL_X | imgui.TABLE_SCROLL_Y | imgui.TABLE_ROW_BACKGROUND | imgui.TABLE_BORDERS

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

# Region, twelve monthly totals in thousands of pounds, note
SALES = [
    ("North", [1240, 1315, 1190, 1408, 1522, 1610, 1475, 1390, 1502, 1688, 1755, 1930],
     "Steady growth. Two new retail accounts opened in March and the winter contracts renewed in full."),
    ("South", [980, 1012, 1105, 1080, 1194, 1230, 1288, 1261, 1210, 1305, 1412, 1540],
     "Slower first quarter while the depot moved. Recovered from May once the new van routes ran."),
    ("East", [2105, 2050, 2190, 2270, 2330, 2288, 2410, 2375, 2290, 2460, 2585, 2710],
     "Largest region by volume. The June trade fair lifted orders, and the November sales event peaked here."),
    ("West", [760, 742, 815, 880, 902, 948, 1010, 985, 1040, 1090, 1120, 1185],
     "Smallest growth, but the most even month to month. The August price change held volume."),
    ("Central", [1620, 1590, 1705, 1760, 1842, 1790, 1880, 1915, 1960, 2010, 2105, 2240],
     "Strong autumn. Key account churn was offset by two distributor deals signed in October."),
    ("Coastal", [540, 512, 610, 655, 720, 890, 1105, 1190, 960, 735, 640, 598],
     "Seasonal peak in July and August for holiday lets. Quiet from October until spring."),
    ("Highlands", [310, 298, 355, 402, 448, 470, 512, 530, 488, 436, 390, 365],
     "Low volume with a sharp summer high. Shipping delays in April cost about six weeks of orders."),
    ("Metro", [3120, 3055, 3290, 3340, 3510, 3475, 3620, 3580, 3490, 3705, 3890, 4215],
     "Our biggest single account group. Subscription renewals drive the December peak."),
]

STATE = {
    "caption": "Sales in thousands of pounds, by region and month, for 2026. Use the controls above to sort, hide regions and change the row height.",
    "regions": [name for name, _, _ in SALES],   # the rows shown, cut or emptied to hide them
    "regions_open": True,
    "sort_col": 0,                                # 0 = Region, 1 to 12 = a month
    "sort_desc": False,
    "second_half": True,                          # shows Jul to Dec as well as Jan to Jun
    "row_height": 26,
}


def visible_rows():
    rows = [row for row in SALES if row[0] in STATE["regions"]]
    col = STATE["sort_col"]
    if col == 0:
        rows.sort(key=lambda row: row[0], reverse=STATE["sort_desc"])
    else:
        rows.sort(key=lambda row: row[1][col - 1], reverse=STATE["sort_desc"])
    return rows


def shown_months():
    return list(range(12)) if STATE["second_half"] else list(range(6))


def header_label(name, col):
    if STATE["sort_col"] != col:
        return name
    return f"{name} {'v' if STATE['sort_desc'] else '^'}"


def heat(value, low, high):
    fraction = 0.0 if high <= low else (value - low) / (high - low)
    rgb = [a + (b - a) * fraction for a, b in zip(HEAT_LOW, HEAT_HIGH)]
    return imgui.get_color_u32_rgba(rgb[0], rgb[1], rgb[2], 1.0), fraction


def draw_number(text):
    # right aligned in the current cell
    x, y = imgui.get_cursor_pos()
    cell_width = imgui.get_content_region_available().x
    imgui.set_cursor_pos((x + max(0.0, cell_width - imgui.calc_text_size(text).x - 6), y))
    imgui.text(text)


def draw_regions():
    imgui.set_next_item_open(STATE["regions_open"])
    STATE["regions_open"], _ = imgui.collapsing_header("Regions", None)
    if not STATE["regions_open"]:
        return
    for i, (name, _, _) in enumerate(SALES):
        if i % REGIONS_PER_LINE:
            imgui.same_line()
        changed, on = imgui.checkbox(name, name in STATE["regions"])
        if changed and on:
            STATE["regions"].append(name)
        elif changed:
            STATE["regions"].remove(name)


def draw_sheet(rows, months, height):
    with imgui.begin_child("sheet", 0, height, True):
        width, avail_h = imgui.get_content_region_available()
        inner_width = FIRST_COL_WIDTH + MONTH_COL_WIDTH * len(months) + NOTE_MIN_WIDTH
        table = imgui.begin_table("sales", 2 + len(months), TABLE_FLAGS, width, avail_h, inner_width)
        if not table:
            return
        imgui.table_setup_scroll_freeze(1, 1)
        imgui.table_setup_column(header_label("Region", 0), imgui.TABLE_COLUMN_WIDTH_FIXED, FIRST_COL_WIDTH)
        for m in months:
            imgui.table_setup_column(header_label(MONTHS[m], m + 1), imgui.TABLE_COLUMN_WIDTH_FIXED, MONTH_COL_WIDTH)
        imgui.table_setup_column("Notes", imgui.TABLE_COLUMN_WIDTH_STRETCH, NOTE_COL_WEIGHT)
        imgui.table_headers_row()

        values = [row[1][m] for row in rows for m in months]
        low, high = (min(values), max(values)) if values else (0, 0)

        totals = [0] * len(months)
        for name, monthly, note in rows:
            imgui.table_next_row(0, STATE["row_height"])
            imgui.table_next_column()
            imgui.text(name)
            for j, m in enumerate(months):
                value = monthly[m]
                totals[j] += value
                imgui.table_next_column()
                colour, fraction = heat(value, low, high)
                imgui.table_set_background_color(imgui.TABLE_BACKGROUND_TARGET_CELL_BG, colour)
                dark_cell = fraction >= HEAT_LIGHT_TEXT_FROM
                imgui.push_style_color(imgui.COLOR_TEXT, *((1.0, 1.0, 1.0, 1.0) if dark_cell else HEAT_LIGHT_TEXT))
                draw_number(f"{value:,}")
                imgui.pop_style_color()
            imgui.table_next_column()
            imgui.text_wrapped(note)

        imgui.table_next_row(0, STATE["row_height"])
        imgui.table_set_background_color(imgui.TABLE_BACKGROUND_TARGET_ROW_BG0, imgui.get_color_u32_rgba(*TOTAL_ROW_BG))
        imgui.table_next_column()
        imgui.text("Total")
        for j, total in enumerate(totals):
            imgui.table_next_column()
            draw_number(f"{total:,}")
        imgui.table_next_column()
        imgui.text_disabled("Sum of the regions shown above")
        imgui.end_table()


def draw_legend():
    imgui.text_disabled("Low")
    imgui.same_line()
    imgui.dummy(LEGEND_WIDTH, LEGEND_HEIGHT)
    x, y = imgui.get_item_rect_min()
    draw_list = imgui.get_window_draw_list()
    step = LEGEND_WIDTH / LEGEND_STEPS
    for i in range(LEGEND_STEPS):
        colour, _ = heat(i, 0, LEGEND_STEPS - 1)
        draw_list.add_rect_filled(x + i * step, y, x + (i + 1) * step + 1, y + LEGEND_HEIGHT, colour)
    imgui.same_line()
    imgui.text_disabled("High")


def draw():
    with face("title"):
        imgui.text(TITLE)
    imgui.text_wrapped(STATE["caption"])
    imgui.spacing()

    imgui.set_next_item_width(COMBO_WIDTH)
    _, STATE["sort_col"] = imgui.combo("Sort by", STATE["sort_col"], ["Region"] + MONTHS)
    imgui.same_line()
    _, STATE["sort_desc"] = imgui.checkbox("Descending", STATE["sort_desc"])
    imgui.same_line()
    _, STATE["second_half"] = imgui.checkbox("Show Jul to Dec", STATE["second_half"])
    imgui.same_line()
    imgui.set_next_item_width(SLIDER_WIDTH)
    _, STATE["row_height"] = imgui.slider_int("Row height", STATE["row_height"], 16, 48)

    draw_regions()
    imgui.spacing()

    rows = visible_rows()
    months = shown_months()
    status_h = imgui.get_text_line_height() + STATUS_GAP
    sheet_h = max(MIN_SHEET_HEIGHT, imgui.get_content_region_available().y - status_h)
    draw_sheet(rows, months, sheet_h)

    imgui.text_disabled(f"{len(rows)} of {len(SALES)} regions, {len(months)} months")
    imgui.same_line()
    draw_legend()
