import meltygui_imgui as imgui

TITLE = "Inbox"
SIZE = (816, 616)          # STATE width and height plus the window's 8 px padding on each side

PANE_SIDE_MIN_W = 700      # at this width and above the reading pane sits beside the list, below it goes under
SEARCH_MIN_W = 150         # below this room the search box drops to a line of its own
LIST_SIDE_W = 300          # list width when the reading pane sits beside it
LIST_UNDER_SHARE = 0.45    # share of the height the list keeps when the pane goes under it
PANE_GAP = 8               # horizontal gap, the default item spacing
STACK_GAP = 4              # vertical gap, the default item spacing

PAD = 8                    # inside a mail row
LINE = 17                  # one text line
TAG_H = 16                 # a coloured label
TAG_PAD = 6                # inside a label, sideways
TAG_GAP = 5
ROW_H = PAD * 2 + LINE * 3 + 4 + TAG_H

TEXT = (0.90, 0.91, 0.93, 1)
DIM = (0.60, 0.63, 0.68, 1)
RULE = (0.30, 0.32, 0.36, 1)
WHITE = (1, 1, 1, 1)
UNLABELLED = (0.45, 0.48, 0.54, 1)
LABEL_COLORS = {                       # change a label's colour here
    "Work": (0.16, 0.45, 0.85, 1),
    "Family": (0.85, 0.42, 0.18, 1),
    "Finance": (0.20, 0.62, 0.36, 1),
    "Travel": (0.56, 0.36, 0.80, 1),
    "Urgent": (0.80, 0.20, 0.22, 1),
}

STATE = {
    "width": 800,          # the main region: a child window of this size, toolbar and mail inside it
    "height": 600,
    "preview": True,       # reading pane shown (checkbox in the toolbar)
    "query": "",           # search box text, filters the list by sender and subject
    "selected": 0,         # index into items, -1 for none
    "items": [
        {"sender": "Maya Chen", "subject": "Q1 budget review, need your sign-off by Friday",
         "text": "Hi, I have pulled the Q1 numbers together and the spreadsheet is in the team folder. "
                 "Marketing is over by about eight percent, mostly from the spring campaign, and I have "
                 "added a note on each line explaining why. Could you look at sections three and four "
                 "before Thursday so we can send it to finance on Friday morning? Happy to walk through "
                 "it on a call if that is quicker. Thanks, Maya",
         "labels": ["Work", "Urgent"], "date": "09:14", "unread": True},
        {"sender": "Hub Alerts", "subject": "Build 412 failed on main: signing step timed out",
         "text": "The nightly build for main failed at the signing step after 600 seconds. The last "
                 "three successful runs took under 90 seconds each, so the signing server is the likely "
                 "cause. Logs are attached to the run. Retrying once more will be done automatically at "
                 "03:00 unless the pipeline is paused from the project page.",
         "labels": ["Work", "Urgent"], "date": "08:02", "unread": True},
        {"sender": "Northwind Bank", "subject": "Your November statement is ready to view",
         "text": "Your statement for the account ending 4471 is now available in online banking. "
                 "The closing balance and a summary of direct debits are on the first page. Statements "
                 "older than seven years can be requested from the help centre. Please do not reply to "
                 "this message, it is sent from an address we cannot read.",
         "labels": ["Finance"], "date": "Yesterday", "unread": False},
        {"sender": "Family group", "subject": "Sunday lunch at Mum's, bring the good wine",
         "text": "Dad has booked the table for one o'clock, so we will eat at half past twelve at the "
                 "house instead. Sophie is bringing the pudding and Tom says he can do the roast if "
                 "someone sends him the oven timings. Let us know by Saturday night how many of you are "
                 "coming so the numbers are right for the beef.",
         "labels": ["Family", "Travel"], "date": "Tue", "unread": False},
        {"sender": "Priya Raman", "subject": "Design review notes for the onboarding flow",
         "text": "Thanks everyone for the session. The main decision is that we drop the three step "
                 "wizard and go with a single page that asks for the email first. Open questions are the "
                 "password rules and whether we show the team invite before or after the profile. I have "
                 "written both options up in the doc with screenshots from the prototype.",
         "labels": ["Work"], "date": "Mon", "unread": False},
        {"sender": "Trainline", "subject": "Your booking to Leeds is confirmed, seat 14C",
         "text": "Your journey on Friday 19 December is booked. Departure is from London King's Cross "
                 "at 07:30, platform to be confirmed on the day, and the journey takes about two hours "
                 "and ten minutes. Your ticket is in the app, and you can show it from your phone at the "
                 "gate. Changes are free up until the morning of travel.",
         "labels": ["Travel"], "date": "Dec 3", "unread": False},
        {"sender": "Alex Morgan", "subject": "Photos from the weekend up at last",
         "text": "Finally got through the photos from the cabin. The ones of the lake at sunrise came "
                 "out better than I hoped, so I have put the best forty in a shared album. Let me know "
                 "which ones you want printed for the wall, I will order them next week.",
         "labels": ["Family"], "date": "Dec 1", "unread": False},
        {"sender": "Lukas Valine", "subject": "Invoice 2026-118 for the December retainer",
         "text": "Please find the invoice for the December retainer attached. Payment terms are 14 days "
                 "from receipt. If anything on the invoice does not match what we agreed, reply to this "
                 "thread and I will correct it before the due date.",
         "labels": ["Finance", "Work"], "date": "Nov 30", "unread": False},
    ],
}
BREAKS = ("width",)        # the toolbar search and the reading pane both change at a width of this range


def fit_text(text, max_w):
    """The text, cut with '...' at the last character that still fits max_w."""
    if imgui.calc_text_size(text).x <= max_w:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if imgui.calc_text_size(text[:mid] + "...").x <= max_w:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo].rstrip() + "..."


def more_text(count):
    return f"+{count} more"


def tags_that_fit(labels, room):
    """How many labels fit in room, leaving space for the '+N more' that follows them."""
    fit, x = 0, 0.0
    for i, label in enumerate(labels):
        end = x + imgui.calc_text_size(label).x + 2 * TAG_PAD
        left = len(labels) - i - 1
        tail = imgui.calc_text_size(more_text(left)).x + TAG_GAP if left else 0
        if end + tail > room:
            break
        x, fit = end + TAG_GAP, i + 1
    return fit


def draw_tags(dl, x, y, labels, room):
    shown = tags_that_fit(labels, room)
    for label in labels[:shown]:
        w = imgui.calc_text_size(label).x + 2 * TAG_PAD
        dl.add_rect_filled(x, y, x + w, y + TAG_H, LABEL_COLORS.get(label, UNLABELLED), 3)
        dl.add_text(x + TAG_PAD, y + 1, WHITE, label)
        x += w + TAG_GAP
    if shown < len(labels):
        dl.add_text(x, y + 1, DIM, more_text(len(labels) - shown))


def remove_selected():
    sel = STATE["selected"]
    if 0 <= sel < len(STATE["items"]):
        del STATE["items"][sel]
        STATE["selected"] = min(sel, len(STATE["items"]) - 1)


def toolbar():
    imgui.button("Compose", 90, 0)
    imgui.same_line()
    imgui.button("Reply", 70, 0)
    imgui.same_line()
    if imgui.button("Archive", 80, 0):
        remove_selected()
    imgui.same_line()
    if imgui.button("Delete", 70, 0):
        remove_selected()
    imgui.same_line()
    _, STATE["preview"] = imgui.checkbox("Reading pane", STATE["preview"])
    room = imgui.get_content_region_available().x
    beside = room >= SEARCH_MIN_W
    if beside:
        imgui.same_line()
    imgui.set_next_item_width(room - PANE_GAP if beside else room)
    _, STATE["query"] = imgui.input_text("##search", STATE["query"], 128)


def mail_row(i, mail, selected):
    width = imgui.get_content_region_available().x
    x, y = imgui.get_cursor_screen_pos()
    clicked, _ = imgui.selectable(f"##mail{i}", selected, 0, width, ROW_H)
    if clicked:
        STATE["selected"] = i
    dl = imgui.get_window_draw_list()
    tone = TEXT if mail["unread"] else DIM
    date_w = imgui.calc_text_size(mail["date"]).x
    dl.add_text(x + width - PAD - date_w, y + PAD, DIM, mail["date"])
    dl.add_text(x + PAD, y + PAD, tone, fit_text(mail["sender"], width - 3 * PAD - date_w))
    dl.add_text(x + PAD, y + PAD + LINE, tone, fit_text(mail["subject"], width - 2 * PAD))
    dl.add_text(x + PAD, y + PAD + 2 * LINE, DIM, fit_text(mail["text"], width - 2 * PAD))
    draw_tags(dl, x + PAD, y + PAD + 3 * LINE + 4, mail["labels"], width - 2 * PAD)
    dl.add_line(x, y + ROW_H - 1, x + width, y + ROW_H - 1, RULE)


def mail_list(width, height, shown, sel):
    with imgui.begin_child("mails", width, height, True):
        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, 0))
        if not shown:
            imgui.text_disabled("No mail" if not STATE["items"] else "No match")
        avail = imgui.get_content_region_available().y
        fit = max(0, int(avail // ROW_H))
        if len(shown) > fit:
            fit = max(0, int((avail - LINE) // ROW_H))
        for i in shown[:fit]:
            mail_row(i, STATE["items"][i], i == sel)
        if len(shown) > fit:
            imgui.text_disabled(f"{len(shown) - fit} more mails")
        imgui.pop_style_var()


def reading_pane(width, height, mail):
    with imgui.begin_child("pane", width, height, True):
        if mail is None:
            imgui.text_disabled("Select a mail to read it.")
            return
        text_w = imgui.get_content_region_available().x
        imgui.text(fit_text(mail["subject"], text_w))
        imgui.text_disabled(fit_text(f"{mail['sender']}   {mail['date']}", text_w))
        x, y = imgui.get_cursor_screen_pos()
        draw_tags(imgui.get_window_draw_list(), x, y, mail["labels"], text_w)
        imgui.dummy(text_w, TAG_H)
        imgui.separator()
        imgui.text_wrapped(mail["text"])


def draw():
    items = STATE["items"]
    with imgui.begin_child("inbox", STATE["width"], STATE["height"], False):
        toolbar()
        imgui.separator()
        avail = imgui.get_content_region_available()
        body_w, body_h = avail.x, max(LINE, avail.y)

        query = STATE["query"].lower()
        shown = [i for i, m in enumerate(items) if query in (m["sender"] + " " + m["subject"]).lower()]
        sel = STATE["selected"] if 0 <= STATE["selected"] < len(items) else -1
        mail = items[sel] if sel >= 0 else None

        if not STATE["preview"]:
            mail_list(body_w, body_h, shown, sel)
        elif body_w >= PANE_SIDE_MIN_W:
            mail_list(LIST_SIDE_W, body_h, shown, sel)
            imgui.same_line()
            reading_pane(body_w - LIST_SIDE_W - PANE_GAP, body_h, mail)
        else:
            list_h = max(LINE, int(body_h * LIST_UNDER_SHARE))
            mail_list(LIST_SIDE_W, list_h, shown, sel)
            reading_pane(body_w, max(LINE, body_h - list_h - STACK_GAP), mail)
