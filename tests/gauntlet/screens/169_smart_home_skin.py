import meltygui_imgui as imgui

TITLE = "Smart home"           # what the screen is
SIZE = (1000, 680)             # the window it is designed for

FONTS = {"title": ("sans-bold", 18), "icon": ("icons", 15)}
FONT = {}
IMAGES = {}
IMAGE = {}

STATE = {
    "density": "regular",      # compact, regular or roomy: padding, spacing, rounding, control size
    "borders": True,           # borders on cards, panels, table rows and fields
    "scene": "Home",
    "devices_open": True,      # the Devices section, owned by ImGui through STATE
    "card_width": 230.0,       # room card's wanted width: sets how many cards fit a row
    "sidebar_width": 340.0,    # the device panel on the right
    "rooms": [
        {"name": "Living room", "icon": "", "on": True, "level": 70, "temp": 21.5},
        {"name": "Kitchen", "icon": "", "on": True, "level": 90, "temp": 22.0},
        {"name": "Bedroom", "icon": "", "on": False, "level": 0, "temp": 19.0},
        {"name": "Hallway", "icon": "", "on": False, "level": 40, "temp": 18.5},
        {"name": "Office", "icon": "", "on": True, "level": 55, "temp": 20.0},
        {"name": "Garage", "icon": "", "on": False, "level": 0, "temp": 12.0},
    ],
    "devices": [
        {"name": "Ceiling light", "room": "Living room", "state": "On"},
        {"name": "Speaker", "room": "Living room", "state": "Off"},
        {"name": "Kitchen spot", "room": "Kitchen", "state": "On"},
        {"name": "Thermostat", "room": "Hallway", "state": "21.5 C"},
        {"name": "Front door", "room": "Hallway", "state": "Unlocked"},
        {"name": "Garage door", "room": "Garage", "state": "Open"},
        {"name": "Motion sensor", "room": "Garage", "state": "Offline"},
        {"name": "Desk lamp", "room": "Office", "state": "On"},
        {"name": "Printer plug", "room": "Office", "state": "Off"},
        {"name": "Bedside lamp", "room": "Bedroom", "state": "Off"},
        {"name": "Blinds", "room": "Bedroom", "state": "Open"},
    ],
    "note": "Front door unlocked since 22:14. Garage door has been open for 40 minutes. "
            "The garage motion sensor has been offline since Tuesday: check its battery next time you are there.",
    "automation": "Sunset routine",
    "delay": 5,
    "trigger": 0,
}

SCENES = ["Home", "Away", "Night", "Movie", "Morning"]
TRIGGERS = ["Sunset", "Motion", "Door opened", "Time of day"]

# Each density scales every padding, spacing, rounding and control size together.
DENSITY = {
    "compact": {"window_pad": (8.0, 6.0), "item_spacing": (6.0, 4.0), "frame_pad": (6.0, 2.0),
                "frame_round": 3.0, "child_round": 4.0, "scroll": 10.0, "card_pad": (8.0, 6.0), "card_h": 112.0},
    "regular": {"window_pad": (12.0, 10.0), "item_spacing": (8.0, 6.0), "frame_pad": (8.0, 4.0),
                "frame_round": 5.0, "child_round": 8.0, "scroll": 12.0, "card_pad": (12.0, 10.0), "card_h": 134.0},
    "roomy": {"window_pad": (16.0, 14.0), "item_spacing": (12.0, 10.0), "frame_pad": (10.0, 7.0),
              "frame_round": 8.0, "child_round": 12.0, "scroll": 14.0, "card_pad": (16.0, 14.0), "card_h": 162.0},
}
DENSE_CELL = (5.0, 2.0)        # the device table stays dense at every density

CLEAR = (0.0, 0.0, 0.0, 0.0)
BG = (0.07, 0.08, 0.10, 1.0)
PANEL = (0.12, 0.13, 0.16, 1.0)
CARD = (0.15, 0.165, 0.195, 1.0)
FIELD = (0.09, 0.10, 0.12, 1.0)
LINE = (0.27, 0.30, 0.35, 1.0)
HOVER = (0.19, 0.21, 0.25, 1.0)
SCENE_ON = (0.17, 0.40, 0.36, 1.0)
NOTE_BG = (0.22, 0.18, 0.09, 1.0)
TEXT = (0.92, 0.94, 0.96, 1.0)
MUTED = (0.56, 0.61, 0.68, 1.0)
ACCENT = (0.30, 0.80, 0.68, 1.0)
WARN = (0.95, 0.72, 0.32, 1.0)
ALERT = (0.92, 0.40, 0.40, 1.0)
STATE_COLOR = {"On": ACCENT, "Locked": ACCENT, "Off": MUTED, "Open": WARN, "Unlocked": WARN,
               "Offline": ALERT}


class face:         # with face("title"): imgui.text("Heading")
    def __init__(self, name):
        self.font = FONT.get(name)

    def __enter__(self):
        if self.font is not None:
            imgui.push_font(self.font)

    def __exit__(self, *exc):
        if self.font is not None:
            imgui.pop_font()


class look:         # pushes style vars and colours for a block, pops them on exit
    def __init__(self, vars=(), colors=()):
        self.vars, self.colors = vars, colors

    def __enter__(self):
        for name, value in self.vars:
            imgui.push_style_var(name, value)
        for name, col in self.colors:
            imgui.push_style_color(name, *col)

    def __exit__(self, *exc):
        for _ in self.colors:
            imgui.pop_style_color()
        for _ in self.vars:
            imgui.pop_style_var()


def page_look(d):
    border = 1.0 if STATE["borders"] else 0.0
    return dict(
        vars=[(imgui.STYLE_WINDOW_PADDING, d["window_pad"]), (imgui.STYLE_ITEM_SPACING, d["item_spacing"]),
              (imgui.STYLE_FRAME_PADDING, d["frame_pad"]), (imgui.STYLE_FRAME_ROUNDING, d["frame_round"]),
              (imgui.STYLE_FRAME_BORDERSIZE, border), (imgui.STYLE_CHILD_ROUNDING, d["child_round"]),
              (imgui.STYLE_CHILD_BORDERSIZE, border), (imgui.STYLE_SCROLLBAR_SIZE, d["scroll"])],
        colors=[(imgui.COLOR_CHILD_BACKGROUND, BG), (imgui.COLOR_TEXT, TEXT), (imgui.COLOR_BORDER, LINE),
                (imgui.COLOR_FRAME_BACKGROUND, FIELD), (imgui.COLOR_FRAME_BACKGROUND_HOVERED, HOVER),
                (imgui.COLOR_SLIDER_GRAB, ACCENT), (imgui.COLOR_SLIDER_GRAB_ACTIVE, ACCENT),
                (imgui.COLOR_CHECK_MARK, ACCENT), (imgui.COLOR_HEADER, HOVER), (imgui.COLOR_HEADER_HOVERED, LINE)])


def align_right(width):   # moves the cursor so the next item ends at the right edge of the line
    imgui.same_line(imgui.get_cursor_pos_x() + imgui.get_content_region_available().x - width)


def header(d):
    on = sum(dev["state"] in ("On", "Locked") for dev in STATE["devices"])
    with face("title"):
        imgui.text(TITLE)
    imgui.same_line(0, 12)
    imgui.text_colored(f"{on} devices on, {len(STATE['rooms'])} rooms, scene {STATE['scene']}", *MUTED)
    settings = "Settings"
    width = imgui.calc_text_size(settings).x + 2 * d["frame_pad"][0]
    align_right(width)
    with look(vars=[(imgui.STYLE_FRAME_BORDERSIZE, 0.0)], colors=[(imgui.COLOR_BUTTON, CLEAR)]):
        imgui.button(settings)


def toolbar(d):
    with look(vars=[(imgui.STYLE_FRAME_BORDERSIZE, 0.0), (imgui.STYLE_BUTTON_TEXT_ALIGN, (0.5, 0.5))],
              colors=[(imgui.COLOR_BUTTON_HOVERED, HOVER), (imgui.COLOR_BUTTON_ACTIVE, HOVER)]):
        for name in SCENES:
            selected = STATE["scene"] == name
            with look(colors=[(imgui.COLOR_BUTTON, SCENE_ON if selected else CLEAR)]):
                if imgui.button(name):
                    STATE["scene"] = name
            imgui.same_line()
        imgui.new_line()


def room_card(d, i, room, width):
    on = room["on"]
    with look(vars=[(imgui.STYLE_WINDOW_PADDING, d["card_pad"])],
              colors=[(imgui.COLOR_CHILD_BACKGROUND, CARD), (imgui.COLOR_BORDER, ACCENT if on else LINE)]):
        with imgui.begin_child(f"room{i}", width, d["card_h"], STATE["borders"], imgui.WINDOW_NO_SCROLLBAR):
            with face("icon"):
                imgui.text(room["icon"])
            imgui.same_line()
            imgui.text(room["name"])
            status = f"{room['temp']:.1f} C, {room['level']}%" if on else f"{room['temp']:.1f} C, off"
            imgui.text_colored(status, *(TEXT if on else MUTED))
            _, room["on"] = imgui.checkbox("Power", on)
            imgui.set_next_item_width(max(40.0, width - 2 * d["card_pad"][0]))
            _, room["level"] = imgui.slider_int("##level", room["level"], 0, 100, "%d%%")


def automation_form(d):
    imgui.spacing()
    imgui.text("Automation")
    with look(vars=[(imgui.STYLE_FRAME_BORDERSIZE, 1.0)], colors=[(imgui.COLOR_BORDER, LINE)]):
        imgui.push_item_width(imgui.get_content_region_available().x * 0.6)
        _, STATE["automation"] = imgui.input_text("Name", STATE["automation"], 48)
        _, STATE["delay"] = imgui.input_int("Delay (min)", STATE["delay"])
        _, STATE["trigger"] = imgui.combo("Trigger", STATE["trigger"], TRIGGERS)
        imgui.pop_item_width()


def room_cards(d):
    avail = imgui.get_content_region_available().x
    gap = d["item_spacing"][0]
    cols = max(1, int((avail + gap) // (STATE["card_width"] + gap)))
    width = max(40.0, (avail - gap * (cols - 1)) / cols)
    if not STATE["rooms"]:
        imgui.text_colored("No rooms yet. Add one from Settings.", *MUTED)
    for i, room in enumerate(STATE["rooms"]):
        if i % cols:
            imgui.same_line()
        room_card(d, i, room, width)
    automation_form(d)


def device_table(d, height):
    flags = imgui.TABLE_ROW_BACKGROUND | imgui.TABLE_SCROLL_Y
    if STATE["borders"]:
        flags |= imgui.TABLE_BORDERS_HORIZONTAL
    with look(vars=[(imgui.STYLE_CELL_PADDING, DENSE_CELL)],
              colors=[(imgui.COLOR_TABLE_HEADER_BACKGROUND, HOVER), (imgui.COLOR_TABLE_ROW_BACKGROUND, PANEL),
                      (imgui.COLOR_TABLE_ROW_BACKGROUND_ALT, CARD), (imgui.COLOR_TABLE_BORDER_LIGHT, LINE)]):
        if imgui.begin_table("devices", 3, flags, 0.0, height):
            imgui.table_setup_scroll_freeze(0, 1)
            imgui.table_setup_column("Device", imgui.TABLE_COLUMN_WIDTH_STRETCH, 2.0)
            imgui.table_setup_column("Room", imgui.TABLE_COLUMN_WIDTH_STRETCH, 1.5)
            imgui.table_setup_column("State", imgui.TABLE_COLUMN_WIDTH_FIXED, 72.0)
            imgui.table_headers_row()
            for dev in STATE["devices"]:
                imgui.table_next_row()
                imgui.table_next_column()
                imgui.text(dev["name"])
                imgui.table_next_column()
                imgui.text(dev["room"])
                imgui.table_next_column()
                imgui.text_colored(dev["state"], *STATE_COLOR.get(dev["state"], MUTED))
            imgui.end_table()


def note_height(d, width):   # the height the note takes at this width: the table above gives up the rest
    pad_x, pad_y = d["card_pad"]
    return imgui.calc_text_size(STATE["note"], wrap_width=width - 2 * pad_x).y + 2 * pad_y


def note_block(d, width):
    height = note_height(d, width)
    with look(vars=[(imgui.STYLE_WINDOW_PADDING, d["card_pad"])],
              colors=[(imgui.COLOR_CHILD_BACKGROUND, NOTE_BG), (imgui.COLOR_BORDER, WARN)]):
        with imgui.begin_child("note", width, height, STATE["borders"], imgui.WINDOW_NO_SCROLLBAR):
            imgui.text_wrapped(STATE["note"])


def device_panel(d, width, height):
    with look(vars=[(imgui.STYLE_WINDOW_PADDING, d["card_pad"])], colors=[(imgui.COLOR_CHILD_BACKGROUND, PANEL)]):
        with imgui.begin_child("panel", width, height, STATE["borders"]):
            imgui.set_next_item_open(STATE["devices_open"])
            STATE["devices_open"], _ = imgui.collapsing_header(f"Devices ({len(STATE['devices'])})", None)
            if STATE["devices_open"] and not STATE["devices"]:
                imgui.text_colored("No devices paired yet.", *MUTED)
            content_w = imgui.get_content_region_available().x
            note_h = note_height(d, content_w) if STATE["note"] else 0.0
            if STATE["devices_open"] and STATE["devices"]:
                table_h = max(60.0, imgui.get_content_region_available().y - note_h - d["item_spacing"][1])
                device_table(d, table_h)
            if STATE["note"]:
                note_block(d, content_w)


def draw():
    d = DENSITY.get(STATE["density"], DENSITY["regular"])
    with look(**page_look(d)):
        with imgui.begin_child("page", 0.0, 0.0, False):
            header(d)
            toolbar(d)
            imgui.separator()
            avail = imgui.get_content_region_available()
            gap = d["item_spacing"][0]
            side = STATE["sidebar_width"]
            main = max(160.0, avail.x - side - gap)
            with imgui.begin_child("rooms", main, avail.y, STATE["borders"]):
                room_cards(d)
            imgui.same_line()
            device_panel(d, side, avail.y)
