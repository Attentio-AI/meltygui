import meltygui_imgui as imgui

TITLE = "Calendar"
SIZE = (900, 640)

# Sizes: change them here
HEADER_H = 20            # weekday names row, shown only when the grid has 7 columns
FOOTER_GAP = 12          # space between the last row and the footer line
SIDE_GAP = 8             # space between the month region and the agenda
AGENDA_MIN = 200         # the agenda is hidden when narrower than this
AGENDA_INDENT = 12       # space before an event title in the agenda
CHIP_TOP = 22            # first event chip, below the day number
CHIP_H = 16
CHIP_PITCH = 18          # chip height plus its gap
CHIP_MAX = 3             # event chips per day, then "+N"
TILE_ROUND = 4
TODAY = 15               # December day that is marked as today

# Cell i is December day i for 1 to 31; cell 0 is Monday 30 November, so cell 0 is a Monday
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")

COL_CELL = (0.17, 0.18, 0.22, 1.0)
COL_CELL_OUT = (0.13, 0.14, 0.17, 1.0)
COL_SELECT = (0.36, 0.62, 1.0, 1.0)
COL_DAY = (0.85, 0.87, 0.90, 1.0)
COL_DAY_OUT = (0.45, 0.47, 0.52, 1.0)
COL_TODAY = (1.0, 0.72, 0.30, 1.0)
COL_MORE = (0.70, 0.73, 0.78, 1.0)
COL_CHIP_TEXT = (1.0, 1.0, 1.0, 1.0)
CHIP_COLOURS = ((0.22, 0.45, 0.85, 1.0), (0.25, 0.62, 0.45, 1.0), (0.80, 0.48, 0.20, 1.0))

# Events by cell index. Edit a day's list to change its chips.
EVENTS = {
    0: ("Rent review",),
    2: ("Q4 planning", "Gym 07:00"),
    3: ("Vendor call 11:00", "Lunch with Ana", "Invoice due", "Ops review"),
    7: ("Sprint demo",),
    9: ("Doctor 14:20", "Budget draft"),
    10: ("Offsite prep",),
    14: ("Sam's birthday", "Council tax"),
    15: ("Team sync 10:30", "Print invoices", "Call the bank", "Dinner 19:00"),
    16: ("Client demo",),
    18: ("Book flights",),
    21: ("Winter market", "Choir"),
    22: ("Gift shopping",),
    24: ("Office closes 17:00",),
    25: ("Christmas",),
    28: ("Year-end review", "Expenses"),
    31: ("New Year party", "Fireworks plan"),
    32: ("New Year's Day",),
    34: ("Back to school",),
}

# Live state. Every entry here is read and written by the widgets below.
STATE = {
    "tile_w": 84,         # width of one day cell
    "tile_h": 92,         # height of one day cell
    "gap": 4,             # space between cells
    "items": 35,          # number of day cells, five weeks from 30 November
    "main_width": 620,    # width of the month region
    "agenda_open": True,  # the agenda beside the month is shown
    "selected": TODAY,    # cell index of the selected day
    "note": "Bring the Q4 numbers to the 10:30 sync and send the revised offsite agenda before lunch. "
            "Print the invoices for the accountant, then call the bank about the card limit. "
            "Dinner is at 19:00, booked for four.",
}

# Where the layout jumps: the number of columns changes, the weekday row and the agenda come and go
BREAKS = ("main_width", "tile_w")


def day_of(i):
    """Day number shown in cell i, and whether it belongs to December."""
    if i <= 0:
        return 30 + i, False
    if i <= 31:
        return i, True
    return i - 31, False


def fit(text, width):
    """Cut text to width with '...' at the end."""
    if imgui.calc_text_size(text).x <= width:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if imgui.calc_text_size(text[:mid] + "...").x <= width:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo] + "..."


def chip_slots(tile_h):
    """How many event chips fit under the day number of a cell this tall."""
    return min(CHIP_MAX, max(0, (tile_h - CHIP_TOP) // CHIP_PITCH))


def draw_tile(draw_list, i, x, y, tw, th, columns):
    day, in_month = day_of(i)
    selected = i == STATE["selected"]
    draw_list.add_rect_filled(x, y, x + tw, y + th, COL_CELL if in_month else COL_CELL_OUT, TILE_ROUND)

    label = str(day) if columns == 7 else f"{WEEKDAYS[i % 7]} {day}"
    day_col = COL_TODAY if in_month and day == TODAY else (COL_DAY if in_month else COL_DAY_OUT)
    draw_list.add_text(x + 6, y + 4, day_col, fit(label, tw - 12))

    events = EVENTS.get(i, ())
    slots = chip_slots(th)
    count = len(events)
    shown = count if count <= slots else max(slots - 1, 0)
    for k in range(shown):
        cy = y + CHIP_TOP + k * CHIP_PITCH
        draw_list.add_rect_filled(x + 4, cy, x + tw - 4, cy + CHIP_H, CHIP_COLOURS[(i + k) % len(CHIP_COLOURS)], 3)
        draw_list.add_text(x + 8, cy + 1, COL_CHIP_TEXT, fit(events[k], tw - 16))
    if count > shown:
        more = f"+{count - shown}"
        if slots:
            draw_list.add_text(x + 8, y + CHIP_TOP + shown * CHIP_PITCH, COL_MORE, more)
        else:
            draw_list.add_text(x + tw - imgui.calc_text_size(more).x - 6, y + 4, COL_MORE, more)

    if selected:
        draw_list.add_rect(x, y, x + tw, y + th, COL_SELECT, TILE_ROUND, 0, 2)


def draw_month(columns, grid_top, rows, tw, th, gap):
    if columns == 7:
        for col, name in enumerate(WEEKDAYS):
            imgui.set_cursor_pos((col * (tw + gap), 0))
            imgui.text_disabled(name)

    draw_list = imgui.get_window_draw_list()
    for i in range(STATE["items"]):
        col, row = i % columns, i // columns
        imgui.set_cursor_pos((col * (tw + gap), grid_top + row * (th + gap)))
        pos = imgui.get_cursor_screen_pos()
        if imgui.invisible_button(f"day{i}", tw, th):
            STATE["selected"] = i
        draw_tile(draw_list, i, pos.x, pos.y, tw, th, columns)

    grid_bottom = grid_top + rows * th + (rows - 1) * gap if rows else grid_top
    events = sum(len(EVENTS.get(i, ())) for i in range(STATE["items"]))
    imgui.set_cursor_pos((0, grid_bottom + FOOTER_GAP))
    imgui.text_disabled(f"{STATE['items']} days, {events} events")


def draw_agenda():
    sel = STATE["selected"]
    day, in_month = day_of(sel)
    month = "December" if in_month else ("November" if sel <= 0 else "January")
    imgui.text(f"{WEEKDAYS[sel % 7]} {day} {month}")
    imgui.separator()

    events = EVENTS.get(sel, ())
    if not events:
        imgui.text_disabled("Nothing planned")
    draw_list = imgui.get_window_draw_list()
    for k, title in enumerate(events):
        pos = imgui.get_cursor_screen_pos()
        draw_list.add_rect_filled(pos.x, pos.y + 2, pos.x + 4, pos.y + 14, CHIP_COLOURS[(sel + k) % len(CHIP_COLOURS)])
        imgui.indent(AGENDA_INDENT)
        imgui.text(title)
        imgui.unindent(AGENDA_INDENT)

    imgui.spacing()
    imgui.text("Notes")
    imgui.text_wrapped(STATE["note"])


def draw():
    tw, th, gap = STATE["tile_w"], STATE["tile_h"], STATE["gap"]
    main_w = STATE["main_width"]
    columns = max(1, (main_w + gap) // (tw + gap))
    rows = (STATE["items"] + columns - 1) // columns if STATE["items"] > 0 else 0
    grid_top = HEADER_H if columns == 7 else 0

    imgui.text("December 2026")
    imgui.same_line()
    if imgui.button("Today"):
        STATE["selected"] = TODAY
    imgui.same_line()
    _, STATE["agenda_open"] = imgui.checkbox("Agenda", STATE["agenda_open"])
    imgui.separator()

    avail = imgui.get_content_region_available()
    side_w = avail.x - main_w - SIDE_GAP
    with imgui.begin_child("month", main_w, avail.y, False):
        draw_month(columns, grid_top, rows, tw, th, gap)
    if STATE["agenda_open"] and side_w >= AGENDA_MIN:
        imgui.same_line()
        with imgui.begin_child("agenda", side_w, avail.y, False):
            draw_agenda()
