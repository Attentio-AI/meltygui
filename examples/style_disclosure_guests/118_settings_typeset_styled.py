import meltygui_imgui as imgui

TITLE = "Settings"
SIZE = (960, 640)

STATE = {
    "section": "General",
    "text_scale": 1.0,        # Display > Text size: every size on the page is a multiple of it
    "main_width": 620,        # Display > Column width: the settings column, stacks rows when narrow
    "note": ("This workstation runs the settings service and the sync agent. Changes made here apply to every "
             "window straight away, and the agent restarts on its own when a value needs it. Some options, such "
             "as the device name, take effect after the next sign-in. Your files stay on this machine until you "
             "turn on sync, and nothing you type here is sent anywhere else."),
    "device_name": "Workstation",
    "sync": True,
    "language": 0,
    "launch_at_login": True,
    "reopen_session": False,
    "theme": 0,
    "compact_rows": False,
    "banners": True,
    "sounds": False,
    "quiet_hours": 1,
    "share_usage": False,
    "advanced_open": False,
    "blocked": ["tracker.example.net", "promo-digest", "unknown sender"],
}

# Where the layout turns: a row stacks its control under its text below main_width of about 500 px,
# and the whole page's rows stack below text_scale of about 1.2.
BREAKS = ("main_width", "text_scale")

SIDEBAR_W = 200
COLUMN_GAP = 16
MIN_MAIN_W = 240
TITLE_SCALE = 1.5          # page title, times the text scale
GROUP_SCALE = 1.15         # group headings
CAPTION_SCALE = 0.92       # the line under each label
CONTROL_W = 180            # a combo, input or slider at scale 1
ROW_GAP = 16               # between a row's text and its control
ROW_TEXT_MIN_W = 290       # a row sits side by side only while its text keeps this much room
ROW_SPACING = 0.35         # gaps in text lines, so they grow with the text size
CARD_PAD = 0.5
CARD_ROUNDING = 6
CARD_EDGE = (1.0, 1.0, 1.0, 0.16)
UNBLOCK_W = 90
SECTION_GAP = 0.7
TEXT_SIZE_RANGE = (0.6, 1.6)
COLUMN_RANGE = (360, 720)

SECTIONS = {
    "General": [
        {"title": "About", "rows": [
            {"kind": "note", "key": "note"},
        ]},
        {"title": "Account", "rows": [
            {"kind": "input", "key": "device_name", "label": "Device name",
             "caption": "Shown to other devices on your network and to people you share folders with."},
            {"kind": "check", "key": "sync", "label": "Sync across devices",
             "caption": "Keep settings, bookmarks and history the same on every signed-in device."},
            {"kind": "combo", "key": "language", "label": "Language",
             "items": ["English", "Deutsch", "Francais", "Espanol", "Nederlands"],
             "caption": "Menus and messages use this language. Open windows change on their next redraw."},
        ]},
        {"title": "Startup", "rows": [
            {"kind": "check", "key": "launch_at_login", "label": "Open at sign-in",
             "caption": "Start the app in the background when you sign in to your computer."},
            {"kind": "check", "key": "reopen_session", "label": "Reopen last session",
             "caption": "Bring back the windows and files that were open when the app last closed."},
        ]},
    ],
    "Display": [
        {"title": "Text and layout", "rows": [
            {"kind": "slider", "key": "text_scale", "label": "Text size", "range": TEXT_SIZE_RANGE,
             "caption": "Scales every heading, label and caption on this page."},
            {"kind": "int_slider", "key": "main_width", "label": "Column width", "range": COLUMN_RANGE,
             "caption": "Width of this column. When it is narrow, each label stacks above its control."},
            {"kind": "combo", "key": "theme", "label": "Theme", "items": ["System", "Light", "Dark"],
             "caption": "Light and dark apply at once. System follows the appearance set on your computer."},
            {"kind": "check", "key": "compact_rows", "label": "Compact rows",
             "caption": "Fit more items on screen by reducing the space between rows."},
        ]},
    ],
    "Notifications": [
        {"title": "Alerts", "rows": [
            {"kind": "check", "key": "banners", "label": "Show banners",
             "caption": "Briefly show a message at the top of the screen when something needs you."},
            {"kind": "check", "key": "sounds", "label": "Play sounds",
             "caption": "Play a short tone with each alert. Sounds follow the volume of your computer."},
            {"kind": "combo", "key": "quiet_hours", "label": "Quiet hours",
             "items": ["Off", "10 pm to 7 am", "Weekends", "Always"],
             "caption": "Hold back banners and sounds during these hours. Urgent alerts still come through."},
        ]},
    ],
    "Privacy": [
        {"title": "Sharing", "rows": [
            {"kind": "check", "key": "share_usage", "label": "Share usage data",
             "caption": "Send anonymous counts of the features you use. Message and file contents are never sent."},
        ]},
        {"title": "Advanced", "open": "advanced_open", "rows": [
            {"kind": "blocked", "key": "blocked"},
        ]},
    ],
}


def fit(text, width):
    """Cut a single line to width, ending it in '...'."""
    if imgui.calc_text_size(text).x <= width:
        return text
    while text and imgui.calc_text_size(text + "...").x > width:
        text = text[:-1]
    return text + "..."


def set_scale(s, mult=1.0):
    imgui.set_window_font_scale(s * mult)


def caption(text, s, x0, width):
    set_scale(s, CAPTION_SCALE)
    imgui.push_text_wrap_pos(x0 + width)
    imgui.text_disabled(text)
    imgui.pop_text_wrap_pos()
    set_scale(s)


def control(item, s):
    key, kind = item["key"], item["kind"]
    imgui.set_next_item_width(CONTROL_W * s)
    if kind == "check":
        _, STATE[key] = imgui.checkbox("##" + key, STATE[key])
    elif kind == "combo":
        _, STATE[key] = imgui.combo("##" + key, STATE[key], item["items"])
    elif kind == "slider":
        _, STATE[key] = imgui.slider_float("##" + key, STATE[key], *item["range"])
    elif kind == "int_slider":
        _, STATE[key] = imgui.slider_int("##" + key, STATE[key], *item["range"])
    elif kind == "input":
        _, STATE[key] = imgui.input_text("##" + key, STATE[key], 64)


def blocked_list(s, x0, row_w):
    items = STATE["blocked"]
    if not items:
        caption("No blocked senders. Anything you block shows up here.", s, x0, row_w)
        return
    gone = None
    for i, name in enumerate(items):
        imgui.push_id(str(i))
        imgui.text(fit(name, row_w - UNBLOCK_W * s - ROW_GAP))
        imgui.same_line(x0 + row_w - UNBLOCK_W * s)
        if imgui.button("Unblock", UNBLOCK_W * s, imgui.get_frame_height()):
            gone = i
        imgui.pop_id()
    if gone is not None:
        del items[gone]


def row(item, s, row_w):
    x0 = imgui.get_cursor_pos().x
    if item["kind"] == "note":
        imgui.push_text_wrap_pos(x0 + row_w)
        imgui.text(STATE[item["key"]])
        imgui.pop_text_wrap_pos()
        return
    if item["kind"] == "blocked":
        blocked_list(s, x0, row_w)
        return
    control_w = CONTROL_W * s
    if row_w >= (CONTROL_W + ROW_GAP + ROW_TEXT_MIN_W) * s:
        # Side by side: the text column takes what the control leaves.
        text_w = row_w - control_w - ROW_GAP
        with imgui.begin_group():
            imgui.text(fit(item["label"], text_w))
            caption(item["caption"], s, x0, text_w)
        imgui.same_line(x0 + row_w - control_w)
    else:
        imgui.text(fit(item["label"], row_w))
        caption(item["caption"], s, x0, row_w)
    control(item, s)
    imgui.dummy(0, ROW_SPACING * imgui.get_text_line_height())


def group(g, s, width):
    if "open" in g:
        imgui.set_next_item_open(STATE[g["open"]])
        STATE[g["open"]], _ = imgui.collapsing_header(g["title"], None)
        if not STATE[g["open"]]:
            return
    else:
        set_scale(s, GROUP_SCALE)
        imgui.text(g["title"])
        set_scale(s)
    # The card's edge is drawn once its content is known, so it sits around the rows and never over them.
    line = imgui.get_text_line_height()
    pad = CARD_PAD * line
    draw_list = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    imgui.dummy(0, pad)
    imgui.indent(pad)
    row_w = width - 2 * pad
    for item in g["rows"]:
        row(item, s, row_w)
    imgui.unindent(pad)
    imgui.dummy(0, pad)
    bottom = imgui.get_cursor_screen_pos().y
    draw_list.add_rect(x, y, x + width, bottom, CARD_EDGE, CARD_ROUNDING)
    imgui.dummy(0, SECTION_GAP * line)


def draw():
    s = STATE["text_scale"]
    imgui.set_window_font_scale(s)
    set_scale(s, TITLE_SCALE)
    imgui.text(TITLE)
    set_scale(s)
    imgui.separator()
    body_h = imgui.get_content_region_available().y
    avail_w = imgui.get_content_region_available().x
    with imgui.begin_child("sections", SIDEBAR_W, body_h, False):
        for name in SECTIONS:
            clicked, _ = imgui.selectable(fit(name, SIDEBAR_W - 16), STATE["section"] == name)
            if clicked:
                STATE["section"] = name
    imgui.same_line(0, COLUMN_GAP)
    main_w = max(MIN_MAIN_W, min(STATE["main_width"], avail_w - SIDEBAR_W - COLUMN_GAP))
    with imgui.begin_child("content", main_w, body_h, False):
        width = imgui.get_content_region_available().x
        for g in SECTIONS.get(STATE["section"], SECTIONS["General"]):
            group(g, s, width)
    imgui.set_window_font_scale(1.0)


import glfw as _glfw
while True:
    _glfw.poll_events()
    imgui.new_frame()
    draw()
