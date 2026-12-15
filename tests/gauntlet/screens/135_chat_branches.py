import meltygui_imgui as imgui

TITLE = "Chat"                 # what the screen is
SIZE = (820, 780)              # the window it is designed for

HEADER_H = 56                  # avatar and name row
COMPOSER_H = 36                # space kept below the message list for the input row
TYPING_GAP = 6                 # space under the typing line, above the input row
AVATAR_R = 18
BUBBLE_PAD_X = 10
BUBBLE_PAD_Y = 6
BUBBLE_ROUNDING = 12
CHIP_H = 20
CHIP_PAD = 7
CHIP_GAP = 6
CHIP_ROUNDING = 10
GAP_LINE = 10                  # gap between a date divider's text and its rules
UPLOAD_BAR_W = 260
SEND_W = 56
DOT_R = 2.5

MINE_COL = (0.16, 0.42, 0.86, 1.0)
THEIRS_COL = (0.22, 0.23, 0.27, 1.0)
AVATAR_COL = (0.36, 0.55, 0.42, 1.0)
BADGE_COL = (0.86, 0.24, 0.24, 1.0)
CHIP_COL = (0.28, 0.29, 0.34, 1.0)
RULE_COL = (0.40, 0.41, 0.46, 1.0)
DOT_COL = (0.70, 0.72, 0.78, 1.0)
NAME_COL = (0.66, 0.80, 1.0, 1.0)
QUOTE_NAME_COL = (0.80, 0.90, 1.0, 1.0)
QUOTE_TEXT_COL = (0.88, 0.94, 1.0, 1.0)
QUOTE_BAR_COL = (0.60, 0.80, 1.0, 1.0)
ATTACH_COL = (0.85, 0.92, 1.0, 1.0)

STATE = {
    "group_name": "Design sync",
    "subtitle": "5 members, 2 online",   # empty string hides the second header line
    "unread": 3,                         # badge shown only above zero
    "typing": True,                      # typing line at the end of the list
    "limit": 9,                          # newest top-level rows shown, the rest behind 'Show N more'
    "bubble_width": 300,                 # px where message text wraps
    "draft": "",
    "items": [
        {"kind": "date", "label": "Monday 14 December"},
        {"kind": "group", "title": "Earlier on Monday", "open": True, "items": [
            {"kind": "msg", "from": "them", "name": "Sam", "time": "17:40",
             "text": "Pushed the first pass of the empty states. The copy is still placeholder, feel free to rewrite it."},
            {"kind": "msg", "from": "me", "time": "17:52",
             "text": "Thanks, I will look tomorrow morning. Can you also export the icon set at 2x?",
             "file": {"name": "icons-2x.zip", "size": "1.1 MB"}},
            {"kind": "note", "text": "Jon joined the group"},
        ]},
        {"kind": "date", "label": "Tuesday 15 December"},
        {"kind": "msg", "from": "them", "name": "Maya", "time": "09:12",
         "text": "Morning! I pushed the new onboarding flow to the review branch last night. The empty state on the projects screen still needs copy, so tell me if the tone feels right.",
         "reactions": [("+1", 2)]},
        {"kind": "msg", "from": "me", "time": "09:20",
         "text": "Looking now. The headline is good, but 'Nothing here yet' feels cold. How about 'Start your first project in under a minute'?",
         "quote": {"name": "Maya", "text": "The empty state on the projects screen still needs copy, so tell me if the tone feels right."}},
        {"kind": "msg", "from": "them", "name": "Jon", "time": "09:31",
         "text": "Agree on the headline. I would drop the time claim though, the import step can take a long while on big repos."},
        {"kind": "upload", "name": "onboarding-v3.fig", "progress": 0.64},
        {"kind": "msg", "from": "me", "time": "09:44",
         "text": "Uploaded the updated frames. Tap, swipe and the dark theme are all in there now.",
         "file": {"name": "onboarding-dark.pdf", "size": "2.4 MB"}, "reactions": [(":)", 3)]},
        {"kind": "note", "text": "Jon renamed the group to Design sync"},
        {"kind": "msg", "from": "them", "name": "Sam", "time": "10:02",
         "text": "Reviewing now. The reaction chips clash a little with the blue send button, maybe use the neutral grey?",
         "reactions": [("ok", 1)]},
        {"kind": "msg", "from": "me", "time": "10:05",
         "text": "Good catch. I will switch the chips to neutral grey and check the contrast on both themes.",
         "reactions": [("ok", 3), ("eyes", 1)]},
        {"kind": "msg", "from": "them", "name": "Maya", "time": "10:11",
         "text": "Please do. Also the inbox badge still says 9 for something we already read yesterday."},
    ],
}

# Numbers where the layout jumps (a wrap, or the 'Show N more' button going away), not just grows.
BREAKS = ("limit", "bubble_width")


def colored(text, col):
    imgui.text_colored(text, *col)


def centered(text, col=None):
    avail = imgui.get_content_region_available().x
    tw = imgui.calc_text_size(text).x
    imgui.indent((avail - tw) / 2)
    if col:
        colored(text, col)
    else:
        imgui.text_disabled(text)
    imgui.unindent((avail - tw) / 2)


def date_divider(label):
    x0, _ = imgui.get_cursor_screen_pos()
    avail = imgui.get_content_region_available().x
    centered(label)
    lo, hi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
    mid = (lo.y + hi.y) / 2
    draw = imgui.get_window_draw_list()
    draw.add_line(x0 + GAP_LINE, mid, lo.x - GAP_LINE, mid, RULE_COL)
    draw.add_line(hi.x + GAP_LINE, mid, x0 + avail - GAP_LINE, mid, RULE_COL)


def header():
    w = imgui.get_content_region_available().x
    x0, y0 = imgui.get_cursor_screen_pos()
    line_h = imgui.get_text_line_height()
    block_h = line_h * (2 if STATE["subtitle"] else 1)
    top = y0 + (HEADER_H - block_h) / 2
    draw = imgui.get_window_draw_list()
    cx, cy = x0 + AVATAR_R, y0 + HEADER_H / 2
    draw.add_circle_filled(cx, cy, AVATAR_R, AVATAR_COL, 32)
    initials = "".join(part[0] for part in STATE["group_name"].split()[:2]).upper()
    tw = imgui.calc_text_size(initials).x
    draw.add_text(cx - tw / 2, cy - line_h / 2, (1, 1, 1, 1), initials)
    imgui.set_cursor_screen_pos((x0 + 2 * AVATAR_R + 12, top))
    with imgui.begin_group():
        imgui.text(STATE["group_name"])
        if STATE["subtitle"]:
            imgui.text_disabled(STATE["subtitle"])
    if STATE["unread"] > 0:
        label = str(STATE["unread"])
        pill_w = imgui.calc_text_size(label).x + 12
        px1 = x0 + w
        py = y0 + (HEADER_H - line_h - 4) / 2
        draw.add_rect_filled(px1 - pill_w, py, px1, py + line_h + 4, BADGE_COL, 9)
        draw.add_text(px1 - pill_w + 6, py + 2, (1, 1, 1, 1), label)
    imgui.set_cursor_screen_pos((x0, y0))
    imgui.dummy(w, HEADER_H)
    imgui.separator()


def sender_line(m):
    colored(m["name"], NAME_COL)
    imgui.same_line()
    imgui.text_disabled(m["time"])


def file_line(f):
    return f"{f['name']}   {f['size']}"


def bubble(m):
    mine = m["from"] == "me"
    wrap_w = STATE["bubble_width"]
    quote, file = m.get("quote"), m.get("file")
    inner = imgui.calc_text_size(m["text"], wrap_width=wrap_w).x
    if quote:
        inner = max(inner, imgui.calc_text_size(quote["text"], wrap_width=wrap_w).x)
    if file:
        inner = max(inner, imgui.calc_text_size(file_line(file)).x)
    inner = min(inner, wrap_w)
    box = inner + 2 * BUBBLE_PAD_X
    avail = imgui.get_content_region_available().x
    shift = max(0.0, avail - box) if mine else 0.0
    draw = imgui.get_window_draw_list()
    imgui.indent(shift)
    draw.channels_split(2)
    draw.channels_set_current(1)
    with imgui.begin_group():
        imgui.dummy(0, BUBBLE_PAD_Y)
        imgui.indent(BUBBLE_PAD_X)
        imgui.push_text_wrap_pos(imgui.get_cursor_pos().x + inner)
        if quote:
            with imgui.begin_group():
                colored(quote["name"], QUOTE_NAME_COL)
                colored(quote["text"], QUOTE_TEXT_COL)
            qlo, qhi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
            draw.add_rect_filled(qlo.x - 6, qlo.y, qlo.x - 3, qhi.y, QUOTE_BAR_COL)
            imgui.dummy(0, 4)
        imgui.text_wrapped(m["text"])
        if file:
            colored(file_line(file), ATTACH_COL)
        imgui.pop_text_wrap_pos()
        imgui.unindent(BUBBLE_PAD_X)
        imgui.dummy(0, BUBBLE_PAD_Y)
    lo, hi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
    draw.channels_set_current(0)
    draw.add_rect_filled(lo.x, lo.y, hi.x + BUBBLE_PAD_X, hi.y, MINE_COL if mine else THEIRS_COL, BUBBLE_ROUNDING)
    draw.channels_merge()
    imgui.unindent(shift)


def reactions(chips, mine):
    if not chips:
        return
    avail = imgui.get_content_region_available().x
    draw = imgui.get_window_draw_list()
    widths = [imgui.calc_text_size(f"{e} {n}").x + 2 * CHIP_PAD for e, n in chips]
    total = sum(widths) + CHIP_GAP * (len(chips) - 1)
    x, y = imgui.get_cursor_screen_pos()
    x += avail - total if mine else 0
    line_h = imgui.get_text_line_height()
    for (e, n), w in zip(chips, widths):
        draw.add_rect_filled(x, y, x + w, y + CHIP_H, CHIP_COL, CHIP_ROUNDING)
        draw.add_text(x + CHIP_PAD, y + (CHIP_H - line_h) / 2, (1, 1, 1, 1), f"{e} {n}")
        x += w + CHIP_GAP
    imgui.dummy(avail, CHIP_H)


def message(m):
    mine = m["from"] == "me"
    if not mine:
        sender_line(m)
    bubble(m)
    reactions(m.get("reactions", []), mine)
    if mine:
        avail = imgui.get_content_region_available().x
        tw = imgui.calc_text_size(m["time"]).x
        imgui.indent(avail - tw)
        imgui.text_disabled(m["time"])
        imgui.unindent(avail - tw)


def upload(u):
    imgui.text_disabled(f"Uploading {u['name']}")
    width = min(UPLOAD_BAR_W, imgui.get_content_region_available().x)
    imgui.progress_bar(u["progress"], (width, 14), f"{round(u['progress'] * 100)}%")


def group(g):
    count = len(g["items"])
    label = f"{g['title']}  {count}" if count else g["title"]
    imgui.set_next_item_open(g["open"])
    g["open"], _ = imgui.collapsing_header(label, None)
    if g["open"]:
        for item in g["items"]:
            row(item)


def row(it):
    kind = it["kind"]
    if kind == "date":
        date_divider(it["label"])
    elif kind == "note":
        centered(it["text"])
    elif kind == "upload":
        upload(it)
    elif kind == "msg":
        message(it)
    elif kind == "group":
        group(it)


def empty_state():
    centered("No messages yet")
    centered("Say hello below to start the conversation.")


def typing_line():
    imgui.text_disabled("Maya is typing")
    imgui.same_line()
    x, y = imgui.get_cursor_screen_pos()
    line_h = imgui.get_text_line_height()
    draw = imgui.get_window_draw_list()
    for i in range(3):
        draw.add_circle_filled(x + 6 + i * 6, y + line_h / 2, DOT_R, DOT_COL, 8)
    imgui.dummy(24, line_h)


def composer():
    w = imgui.get_content_region_available().x
    imgui.push_item_width(w - SEND_W - 8)
    _, STATE["draft"] = imgui.input_text("##draft", STATE["draft"], 300)
    imgui.pop_item_width()
    imgui.same_line()
    imgui.button("Send", SEND_W)


def draw():
    header()
    typing_h = imgui.get_text_line_height() + TYPING_GAP if STATE["typing"] else 0
    with imgui.begin_child("messages", 0, imgui.get_content_region_available().y - COMPOSER_H - typing_h, False):
        items = STATE["items"]
        if not items:
            empty_state()
        else:
            hidden = max(0, len(items) - STATE["limit"])
            if hidden and imgui.button(f"Show {hidden} more"):
                STATE["limit"] += 10
            for item in items[hidden:]:
                row(item)
    if STATE["typing"]:
        typing_line()
    composer()
