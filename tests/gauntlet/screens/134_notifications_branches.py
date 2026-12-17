import meltygui_imgui as imgui

TITLE = "Notifications"     # what the screen is
SIZE = (820, 680)          # the window it is designed for

# Layout
ICON = 24                  # notification icon square
ROW_GAP = 10               # vertical gap between rows
GROUP_INDENT = 16          # rows inside a group sit this far right
QUOTE_INDENT = 12          # quoted text sits this far right of its bar
PILL_PAD = 6               # padding inside the count badge
PROGRESS_H = 14            # height of a build's progress bar
BUTTON_W = 84              # width of the Accept / Decline buttons
MARK_W = 110               # width of "Mark all read"

# Colours (r, g, b, a)
WHITE = (1.0, 1.0, 1.0, 1.0)
TEXT_DIM = (0.62, 0.66, 0.72, 1.0)
ACCENT = (0.36, 0.56, 0.98, 1.0)
UNREAD_TINT = (0.13, 0.19, 0.31, 1.0)   # opaque: painted behind the row
QUOTE_BAR = (0.36, 0.56, 0.98, 1.0)
QUOTE_BG = (0.16, 0.18, 0.23, 1.0)
PILL = (0.90, 0.32, 0.36, 1.0)
KIND_ICON = {              # kind: (icon colour, glyph used when there is no person)
    "mention": ((0.36, 0.56, 0.98, 1.0), "@"),
    "build": ((0.35, 0.80, 0.50, 1.0), "B"),
    "invite": ((0.67, 0.49, 0.95, 1.0), "+"),
    "note": ((0.95, 0.70, 0.30, 1.0), "!"),
    "plain": ((0.45, 0.48, 0.54, 1.0), "i"),
}

STATE = {
    "items": [
        {"kind": "mention", "day": "Today", "unread": True, "time": "09:42",
         "who": "Maya Chen", "title": "Maya Chen mentioned you in Q1 planning",
         "text": "She asked for a review of the budget section before the Friday cut-off. "
                 "The rest of the thread covers hiring and the travel policy, and she wants "
                 "a yes or no from you on the headcount line before the planning call.",
         "quote": "@lukas can you take the budget section before Friday? I will merge "
                  "the rest over the weekend."},
        {"kind": "build", "day": "Today", "unread": True, "time": "09:10",
         "title": "Build #482 is running on main", "badge": 3, "progress": 0.64,
         "subtitle": "3 tests failing so far, 41 of 64 jobs finished"},
        {"kind": "group", "day": "Yesterday", "title": "Comments", "items": [
            {"kind": "plain", "day": "Yesterday", "unread": True, "time": "17:20",
             "title": "Dan Okafor commented on the release checklist"},
            {"kind": "plain", "day": "Yesterday", "time": "14:02",
             "title": "Ana Silva resolved a thread on the onboarding copy"},
            {"kind": "plain", "day": "Yesterday", "time": "13:48",
             "title": "Sam Lee replied to your comment on pricing"},
        ]},
        {"kind": "invite", "day": "Yesterday", "time": "16:05", "who": "Priya Raman",
         "title": "Priya Raman invited you to the Design team",
         "text": "Join to see the shared roadmap and the open design reviews for this quarter."},
        {"kind": "plain", "day": "Yesterday", "time": "11:30",
         "title": "Your export is ready. It expires in 7 days."},
        {"kind": "note", "day": "Earlier this week", "time": "Mon",
         "title": "A sign-in from Berlin was blocked",
         "text": "We stopped a sign-in from a new device in Berlin because the password was "
                 "entered wrong five times. No action is needed if this was you.",
         "attachment": "login-report.pdf (212 KB)"},
        {"kind": "plain", "day": "Earlier this week", "time": "Mon",
         "title": "Weekly digest: 12 updates across 3 projects"},
    ],
    "limit": 6,             # notifications shown before "Show N more"
    "unread_only": False,
    "comments_open": True,
    "body_indent": 36,      # where the text of a row starts, right of its icon
}

BREAKS = ("body_indent", "limit")


def pill(count):
    label = str(count)
    line = imgui.get_text_line_height()
    width = imgui.calc_text_size(label).x + 2 * PILL_PAD
    imgui.same_line()
    x, y = imgui.get_cursor_screen_pos()
    imgui.dummy(width, line)
    dl = imgui.get_window_draw_list()
    dl.add_rect_filled(x, y, x + width, y + line, PILL, line / 2)
    dl.add_text(x + PILL_PAD, y + 2, WHITE, label)


def right_text(text):
    imgui.same_line()
    x = imgui.get_cursor_pos().x + imgui.get_content_region_available().x - imgui.calc_text_size(text).x
    imgui.set_cursor_pos((x, imgui.get_cursor_pos().y))
    imgui.text_disabled(text)


def center_text(text):
    dx = (imgui.get_content_region_available().x - imgui.calc_text_size(text).x) / 2
    imgui.set_cursor_pos((imgui.get_cursor_pos().x + dx, imgui.get_cursor_pos().y))
    imgui.text_disabled(text)


def icon(e, x, y):
    color, glyph = KIND_ICON[e["kind"]]
    glyph = e["who"][0] if "who" in e else glyph
    dl = imgui.get_window_draw_list()
    dl.add_rect_filled(x, y, x + ICON, y + ICON, color, ICON / 2)
    dl.add_text(x + (ICON - imgui.calc_text_size(glyph).x) / 2, y + 5, WHITE, glyph)


def head(e):
    imgui.text(e["title"])
    if e.get("badge"):
        pill(e["badge"])
    if e.get("time"):
        right_text(e["time"])


def quote(text):
    dl = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    width = imgui.get_content_region_available().x
    height = imgui.calc_text_size(text, wrap_width=width - QUOTE_INDENT).y
    dl.add_rect_filled(x, y, x + width, y + height, QUOTE_BG, 4)
    dl.add_rect_filled(x, y, x + 3, y + height, QUOTE_BAR)
    imgui.indent(QUOTE_INDENT)
    imgui.push_style_color(imgui.COLOR_TEXT, *TEXT_DIM)
    imgui.text_wrapped(text)
    imgui.pop_style_color()
    imgui.unindent(QUOTE_INDENT)


def build_progress(e):
    width = imgui.get_content_region_available().x
    imgui.progress_bar(e["progress"], (width, PROGRESS_H), f"{round(e['progress'] * 100)}%")
    if e.get("subtitle"):
        imgui.text_colored(e["subtitle"], *TEXT_DIM)


def invite_actions(e):
    if e.get("answer"):
        imgui.text_colored(e["answer"], *TEXT_DIM)
        return
    if imgui.button("Accept", BUTTON_W, 0):
        e["answer"] = "You accepted the invitation"
    imgui.same_line()
    if imgui.button("Decline", BUTTON_W, 0):
        e["answer"] = "You declined the invitation"


def body(e):
    head(e)
    if "text" in e:
        imgui.text_wrapped(e["text"])
    if "quote" in e:
        quote(e["quote"])
    if e["kind"] == "build":
        build_progress(e)
    if e["kind"] == "invite":
        invite_actions(e)
    if e["kind"] == "mention":
        imgui.button("Reply", 72, 0)
    if e.get("attachment"):
        imgui.text_colored("Attachment: " + e["attachment"], *ACCENT)


def notification(e):
    dl = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    width = imgui.get_content_region_available().x
    dl.channels_split(2)
    dl.channels_set_current(1)
    with imgui.begin_group():
        icon(e, x, y)
        imgui.indent(STATE["body_indent"])
        body(e)
        imgui.unindent(STATE["body_indent"])
    height = imgui.get_item_rect_size().y
    dl.channels_set_current(0)
    if e.get("unread"):
        dl.add_rect_filled(x - 6, y - 4, x + width, y + max(height, ICON) + 4, UNREAD_TINT, 6)
    dl.channels_merge()
    if height < ICON:
        imgui.dummy(0, ICON - height)   # a short row still holds its icon


def group(e):
    imgui.set_next_item_open(STATE["comments_open"])
    STATE["comments_open"], _ = imgui.collapsing_header(f"{e['title']} ({len(e['items'])})###group")
    if STATE["comments_open"]:
        imgui.indent(GROUP_INDENT)
        for child in e["items"]:
            notification(child)
        imgui.unindent(GROUP_INDENT)


def day_heading(day):
    imgui.spacing()
    imgui.text_colored(day, *ACCENT)
    imgui.separator()


def header():
    imgui.set_window_font_scale(1.3)
    imgui.text(TITLE)
    imgui.set_window_font_scale(1.0)
    unread = sum(1 for e in STATE["items"] if e.get("unread"))
    if unread:
        pill(unread)
    imgui.same_line()
    x, y = imgui.get_cursor_pos().x + imgui.get_content_region_available().x - MARK_W, imgui.get_cursor_pos().y
    imgui.set_cursor_pos((x, y))
    if imgui.button("Mark all read", MARK_W, 0):
        for e in STATE["items"]:
            e["unread"] = False


def draw():
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, ROW_GAP))
    header()
    visible = [e for e in STATE["items"] if e.get("unread") or not STATE["unread_only"]]
    shown = visible[:max(STATE["limit"], 0)]
    _, STATE["unread_only"] = imgui.checkbox("Unread only", STATE["unread_only"])
    imgui.same_line()
    imgui.text_disabled(f"{len(shown)} of {len(STATE['items'])} shown")
    imgui.separator()

    with imgui.begin_child("feed", 0, imgui.get_content_region_available().y, False):
        if not visible:
            imgui.dummy(0, 40)
            center_text("You're all caught up")
            center_text("New notifications appear here.")
        last_day = None
        for e in shown:
            if e["day"] != last_day:
                day_heading(e["day"])
                last_day = e["day"]
            if e["kind"] == "group":
                group(e)
            else:
                notification(e)
        more = len(visible) - len(shown)
        if more > 0 and imgui.button(f"Show {more} more"):
            STATE["limit"] = len(visible)
    imgui.pop_style_var()
