import meltygui_imgui as imgui

TITLE = "Order tracking"
SIZE = (860, 480)

# Tune the page here.
STEP_MARKER = 22           # width reserved beside each step title for its circle
STEP_RADIUS = 6
SPLIT_WIDTH = 280          # steps column narrower than this puts the step time under its title
SEVERE_DAYS = 5            # a delay this long adds a line to the notice
CALLOUT_PAD = 8
CALLOUT_ROUND = 4
BADGE_PAD_X = 6
BADGE_PAD_Y = 1
PROGRESS_H = 14
GROUP_INDENT = 12
FOOTER_H = 44
HEADER_SCALE = 1.4

WHITE = (1.0, 1.0, 1.0, 1.0)
DARK_TEXT = (0.12, 0.12, 0.14, 1.0)
DARK_MUTED = (0.36, 0.34, 0.30, 1.0)
GREEN = (0.22, 0.62, 0.38, 1.0)
BLUE = (0.25, 0.52, 0.95, 1.0)
GREY = (0.55, 0.58, 0.63, 1.0)
LINE = (0.42, 0.45, 0.50, 1.0)
AMBER = (0.84, 0.53, 0.10, 1.0)
AMBER_FILL = (1.0, 0.93, 0.74, 1.0)
NOTE_FILL = (0.88, 0.94, 1.0, 1.0)

BREAKS = ("steps_width", "delay_days")

STATE = {
    "late": True,
    "delay_days": 4,
    "delay_note": "The carrier reported a sorting delay at the Madrid hub. The new estimate is Thursday 18 December.",
    "subtitle": "Placed 9 Dec 2026, shipped to Lisbon",
    "steps_width": 300,
    "details_open": True,
    "steps": [
        {"title": "Order placed", "when": "9 Dec, 14:02", "state": "done"},
        {"title": "Payment confirmed", "when": "9 Dec, 14:03", "state": "done"},
        {"title": "Packed in Lisbon", "when": "11 Dec, 09:40", "state": "done"},
        {"title": "Sorting at Madrid hub", "when": "Now", "state": "current",
         "details": "Your parcel is held for a sorting delay. It leaves the hub with the courier within one working day."},
        {"title": "Out for delivery", "when": "Expected 18 Dec", "state": "todo"},
        {"title": "Delivered", "when": "", "state": "todo"},
    ],
    "items": [
        {"kind": "row", "name": "Ceramic pour-over set", "price": "EUR 42.00", "sub": "Qty 1, matte white"},
        {"kind": "row", "name": "Linen tea towels", "price": "EUR 24.00", "sub": "Qty 2, set of 3, natural"},
        {"kind": "progress", "name": "Walnut cutting board", "done": 2, "total": 3},
        {"kind": "note", "text": "Gift wrap requested. Please leave the parcel with reception if I am out.",
         "attachment": "gift-card.png"},
        {"kind": "group", "title": "Returns and exchanges", "open": False, "rows": [
            {"kind": "row", "name": "Return window", "sub": "Open until 14 January 2027"},
            {"kind": "row", "name": "Exchange for another size", "sub": "Free within 30 days"},
        ]},
    ],
    "shown_limit": 3,
}


def badge(label, fill):
    x, y = imgui.get_cursor_screen_pos()
    text_w, text_h = imgui.calc_text_size(label)
    w, h = text_w + 2 * BADGE_PAD_X, text_h + 2 * BADGE_PAD_Y
    draw_list = imgui.get_window_draw_list()
    draw_list.add_rect_filled(x, y, x + w, y + h, fill, h / 2)
    draw_list.add_text(x + BADGE_PAD_X, y + BADGE_PAD_Y, WHITE, label)
    imgui.dummy(w, h)


def section_heading(title, count=0):
    imgui.text(title)
    if count > 0:
        imgui.same_line()
        badge(str(count), GREY)
    imgui.separator()
    imgui.spacing()


def callout(fill, body, data):
    # Paint the box first on channel 0, then the content on channel 1 above it.
    draw_list = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    width = imgui.get_content_region_available().x
    draw_list.channels_split(2)
    draw_list.channels_set_current(1)
    imgui.dummy(0, CALLOUT_PAD)
    imgui.indent(CALLOUT_PAD)
    imgui.push_style_color(imgui.COLOR_TEXT, *DARK_TEXT)
    imgui.push_style_color(imgui.COLOR_TEXT_DISABLED, *DARK_MUTED)
    body(data)
    imgui.pop_style_color()
    imgui.pop_style_color()
    imgui.unindent(CALLOUT_PAD)
    imgui.dummy(0, CALLOUT_PAD)
    bottom = imgui.get_cursor_screen_pos().y
    draw_list.channels_set_current(0)
    draw_list.add_rect_filled(x, y, x + width, bottom, fill, CALLOUT_ROUND)
    draw_list.channels_merge()


def delay_body(_):
    imgui.text(f"Delayed by {STATE['delay_days']} days")
    imgui.text_wrapped(STATE["delay_note"])
    if STATE["delay_days"] >= SEVERE_DAYS:
        imgui.text_wrapped("Support will call you within 24 hours. You do not need to do anything else.")


def note_body(entry):
    imgui.text_wrapped(entry["text"])
    if entry.get("attachment"):
        imgui.text_disabled("Attached: " + entry["attachment"])


def header():
    imgui.set_window_font_scale(HEADER_SCALE)
    imgui.text("Order #48213")
    imgui.set_window_font_scale(1.0)
    imgui.same_line()
    badge("Delayed" if STATE["late"] else "On the way", AMBER if STATE["late"] else GREEN)
    if STATE["subtitle"]:
        imgui.text_disabled(STATE["subtitle"])
    if STATE["late"]:
        imgui.spacing()
        callout(AMBER_FILL, delay_body, None)
    imgui.spacing()


def draw_marker(draw_list, state, x, y):
    if state == "todo":
        draw_list.add_circle(x, y, STEP_RADIUS, GREY, 16, 2)
    else:
        draw_list.add_circle_filled(x, y, STEP_RADIUS, BLUE if state == "current" else GREEN, 16)


def steps_panel():
    section_heading("Progress")
    draw_list = imgui.get_window_draw_list()
    draw_list.channels_split(2)
    draw_list.channels_set_current(1)
    line_h = imgui.get_text_line_height()
    stacked = STATE["steps_width"] < SPLIT_WIDTH
    centres = []
    for step in STATE["steps"]:
        x, y = imgui.get_cursor_screen_pos()
        centre = (x + STEP_RADIUS, y + line_h / 2)
        centres.append(centre)
        draw_marker(draw_list, step["state"], *centre)
        imgui.indent(STEP_MARKER)
        room_end = imgui.get_cursor_pos().x + imgui.get_content_region_available().x
        if step["state"] == "todo":
            imgui.text_disabled(step["title"])
        else:
            imgui.text(step["title"])
        if step["when"]:
            if not stacked:
                imgui.same_line(room_end - imgui.calc_text_size(step["when"]).x)
            imgui.text_disabled(step["when"])
        if step["state"] == "current":
            if STATE["details_open"] and step.get("details"):
                imgui.text_wrapped(step["details"])
            if imgui.button("Hide details" if STATE["details_open"] else "Show details"):
                STATE["details_open"] = not STATE["details_open"]
        imgui.unindent(STEP_MARKER)
        imgui.spacing()
    draw_list.channels_set_current(0)
    for (x1, y1), (x2, y2) in zip(centres, centres[1:]):
        draw_list.add_line(x1, y1, x2, y2, LINE, 2)
    draw_list.channels_merge()


def row_view(entry):
    room_end = imgui.get_cursor_pos().x + imgui.get_content_region_available().x
    imgui.text(entry["name"])
    if entry.get("price"):
        imgui.same_line(room_end - imgui.calc_text_size(entry["price"]).x)
        imgui.text(entry["price"])
    if entry.get("sub"):
        imgui.text_disabled(entry["sub"])
    if entry.get("attachment"):
        imgui.text_disabled("Attached: " + entry["attachment"])
    imgui.spacing()


def progress_view(entry):
    total = max(1, entry["total"])
    imgui.text(entry["name"])
    width = imgui.get_content_region_available().x
    imgui.progress_bar(entry["done"] / total, (width, PROGRESS_H), f"{entry['done']} of {entry['total']} packed")
    imgui.spacing()


def note_view(entry):
    callout(NOTE_FILL, note_body, entry)
    imgui.spacing()


def group_view(entry):
    imgui.set_next_item_open(entry["open"])
    entry["open"], _ = imgui.collapsing_header(entry["title"], None)
    if entry["open"]:
        imgui.indent(GROUP_INDENT)
        for row in entry["rows"]:
            entry_view(row)
        imgui.unindent(GROUP_INDENT)


ENTRY_VIEWS = {"row": row_view, "progress": progress_view, "note": note_view, "group": group_view}


def entry_view(entry):
    ENTRY_VIEWS[entry["kind"]](entry)


def items_panel():
    items = STATE["items"]
    section_heading("Items", len(items))
    if not items:
        imgui.text_disabled("No items on this order yet.")
        return
    limit = max(0, int(STATE["shown_limit"]))
    for entry in items[:limit]:
        entry_view(entry)
    more = len(items) - limit
    if more > 0 and imgui.button(f"Show {more} more"):
        STATE["shown_limit"] = len(items)


def footer():
    imgui.separator()
    imgui.text_disabled("Need help with this order?")
    imgui.same_line()
    imgui.button("Contact support")
    imgui.same_line()
    imgui.button("Change address")


def draw():
    header()
    with imgui.begin_child("steps", STATE["steps_width"], -FOOTER_H, False):
        steps_panel()
    imgui.same_line()
    with imgui.begin_child("items", 0, -FOOTER_H, False):
        items_panel()
    footer()
