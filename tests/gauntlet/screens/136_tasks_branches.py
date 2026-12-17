import meltygui_imgui as imgui

TITLE = "Tasks"
SIZE = (760, 620)

INDENT = 26            # where a task's second line starts: checkbox width and its gap
LIMIT_STEP = 5         # rows added by each "Show N more" press
TAG_PAD_X = 5
TAG_GAP = 4
META_GAP = 12
BAR_W, BAR_H = 96, 8
BADGE_PAD = 5

TEXT_DIM = (0.55, 0.58, 0.63, 1.0)
TEXT_DONE = (0.42, 0.44, 0.48, 1.0)
TEXT_OVERDUE = (0.95, 0.45, 0.40, 1.0)
STRIKE = (0.42, 0.44, 0.48, 1.0)
TAG_BG = (0.20, 0.32, 0.46, 1.0)
TAG_TEXT = (0.82, 0.90, 1.0, 1.0)
BADGE_BG = (0.36, 0.60, 0.92, 1.0)
WHITE = (1.0, 1.0, 1.0, 1.0)


def task_row_data(text, due=None, overdue=False, tags=(), assignee=None, note=None, subtasks=None, done=False):
    return {"kind": "task", "text": text, "due": due, "overdue": overdue, "tags": list(tags),
            "assignee": assignee, "note": note, "subtasks": subtasks, "done": done}


def note_row_data(text):
    return {"kind": "note", "text": text}


# Each STATE entry and what it changes:
#   sections   list of groups; an empty list shows the empty state, a group with no rows shows its empty line
#   show_done  False hides done tasks, and a group with nothing left to show says so
#   limit      rows shown per group before "Show N more" (a press adds LIMIT_STEP)
#   meta_split at or above this row width, a task's due and assignee sit right of its title; below, on its second line
#   summary    wrapped under the title, so a longer text takes more lines
STATE = {
    "summary": "Four tasks are open for today and this week. The vendor invoice is overdue and blocks the "
               "budget draft, so it comes first. The release waits on design review, and nothing starts before "
               "that sign-off.",
    "show_done": True,
    "limit": 3,
    "meta_split": 560,
    "sections": [
        {"title": "Today", "open": True, "subtitle": "Due today or overdue", "rows": [
            task_row_data("Reply to the vendor about invoice 4471", due="Yesterday", overdue=True,
                          tags=["finance", "vendors"], assignee="Mira Okafor",
                          note="They will not ship until we send the PO number. Check the shared inbox first."),
            task_row_data("Send the Q3 budget draft to finance", due="Today", tags=["finance"],
                          assignee="Mira Okafor", subtasks=(2, 5),
                          note="Use the revised headcount sheet, not the June one."),
            task_row_data("Book the room for Thursday's review", due="Today", tags=["ops"],
                          assignee="Tom Ellis", done=True),
            note_row_data("Waiting on design review before Friday. Do not start the release until it is signed off."),
        ]},
        {"title": "This week", "open": True, "subtitle": "", "rows": [
            task_row_data("Ship the onboarding checklist v2", due="Thu 18 Dec", tags=["product", "web"],
                          assignee="Jonas Park", subtasks=(3, 7),
                          note="Copy comes from the Figma frame. The old wording is in the appendix."),
            task_row_data("Prepare the sprint retro notes", due="Fri 19 Dec", assignee="Ana Ruiz", subtasks=(0, 2)),
            task_row_data("Update the pricing page screenshots", due="Wed 17 Dec", tags=["web"],
                          assignee="Ana Ruiz", subtasks=(4, 4), done=True),
            note_row_data("Priya is out on the 22nd. Hand off anything that depends on her before then."),
        ]},
        {"title": "Later", "open": False, "subtitle": "Next month and after", "rows": [
            task_row_data("Plan the January offsite", due="Mon 5 Jan", tags=["team"], assignee="Tom Ellis"),
            task_row_data("Renew the domain certificate", tags=["ops"]),
            task_row_data("Archive the 2025 expense folders", done=True),
        ]},
    ],
}

# The STATE numbers along which the layout switches. meta_split is the row width where the due and assignee move.
BREAKS = ("meta_split",)


def due_label(t):
    return "Due " + t["due"]


def meta_width(t):
    w = 0
    if t["due"]:
        w += imgui.calc_text_size(due_label(t)).x + META_GAP
    if t["assignee"]:
        w += imgui.calc_text_size(t["assignee"]).x
    return w


def draw_meta(t):
    if t["due"]:
        imgui.text_colored(due_label(t), *(TEXT_OVERDUE if t["overdue"] else TEXT_DIM))
        if t["assignee"]:
            imgui.same_line(0, META_GAP)
    if t["assignee"]:
        imgui.text_colored(t["assignee"], *TEXT_DIM)


def draw_tag(text):
    dl = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    tw, _ = imgui.calc_text_size(text)
    h = imgui.get_frame_height() - 4
    w = tw + 2 * TAG_PAD_X
    dl.add_rect_filled(x, y, x + w, y + h, TAG_BG, 3)
    dl.add_text(x + TAG_PAD_X, y + (h - imgui.get_text_line_height()) / 2, TAG_TEXT, text)
    imgui.dummy(w, h)


def draw_progress(done, total):
    imgui.progress_bar(done / total, (BAR_W, BAR_H), "")
    imgui.same_line(0, 6)
    imgui.text_colored(f"{done}/{total} subtasks", *TEXT_DIM)


def task_row(t, wide, avail):
    done = t["done"]
    _, t["done"] = imgui.checkbox("##done", done)
    imgui.same_line(0, 8)
    if done:
        imgui.push_style_color(imgui.COLOR_TEXT, *TEXT_DONE)
    imgui.text(t["text"])
    if done:
        imgui.pop_style_color()
        lo, hi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
        mid = (lo.y + hi.y) / 2
        imgui.get_window_draw_list().add_line(lo.x, mid, hi.x, mid, STRIKE, 1)

    has_meta = bool(t["due"] or t["assignee"])
    if wide and has_meta:
        imgui.same_line(avail - meta_width(t))
        draw_meta(t)

    narrow_meta = has_meta and not wide
    sub = t["subtasks"]
    if narrow_meta or t["tags"] or (sub and sub[1]):
        imgui.indent(INDENT)
        started = narrow_meta
        if narrow_meta:
            draw_meta(t)
        for tag in t["tags"]:
            if started:
                imgui.same_line(0, TAG_GAP)
            draw_tag(tag)
            started = True
        if sub and sub[1]:
            if started:
                imgui.same_line(0, META_GAP)
            draw_progress(*sub)
        imgui.unindent(INDENT)

    if t["note"]:
        imgui.indent(INDENT)
        imgui.push_style_color(imgui.COLOR_TEXT, *TEXT_DIM)
        imgui.text_wrapped(t["note"])
        imgui.pop_style_color()
        imgui.unindent(INDENT)


def note_row(r):
    imgui.push_style_color(imgui.COLOR_TEXT, *TEXT_DIM)
    imgui.text_wrapped(r["text"])
    imgui.pop_style_color()


def open_count(section):
    return sum(1 for r in section["rows"] if r["kind"] == "task" and not r["done"])


def badge(count):
    dl = imgui.get_window_draw_list()
    lo, hi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
    text = str(count)
    tw, th = imgui.calc_text_size(text)
    w = tw + 2 * BADGE_PAD
    x = hi.x - w - 8
    y = (lo.y + hi.y - th - 2) / 2
    dl.add_rect_filled(x, y, x + w, y + th + 2, BADGE_BG, 7)
    dl.add_text(x + BADGE_PAD, y + 1, WHITE, text)


def section(si, s, show_done, shown, wide, avail):
    imgui.push_id(str(si))
    imgui.set_next_item_open(s["open"])
    s["open"], _ = imgui.collapsing_header(s["title"], None)
    count = open_count(s)
    if count:
        badge(count)
    if s["open"]:
        if s["subtitle"]:
            imgui.indent(INDENT)
            imgui.text_colored(s["subtitle"], *TEXT_DIM)
            imgui.unindent(INDENT)
        rows = [r for r in s["rows"] if show_done or r["kind"] != "task" or not r["done"]]
        if not s["rows"]:
            imgui.text_disabled("No tasks in this list yet.")
        elif not rows:
            imgui.text_disabled("All done here. Show completed to see them.")
        for ri, r in enumerate(rows[:shown]):
            imgui.push_id(str(ri))
            if r["kind"] == "task":
                task_row(r, wide, avail)
            else:
                note_row(r)
            imgui.spacing()
            imgui.pop_id()
        hidden = len(rows) - shown
        if hidden > 0 and imgui.button(f"Show {hidden} more"):
            STATE["limit"] += LIMIT_STEP
    imgui.pop_id()


def empty_state():
    imgui.spacing()
    imgui.spacing()
    imgui.text("No tasks yet")
    imgui.text_disabled("Add a task to start this list.")
    imgui.button("New task", 90, 0)


def draw():
    shown = max(0, int(STATE["limit"]))
    imgui.set_window_font_scale(1.4)
    imgui.text(TITLE)
    imgui.set_window_font_scale(1.0)
    imgui.push_style_color(imgui.COLOR_TEXT, *TEXT_DIM)
    imgui.text_wrapped(STATE["summary"])
    imgui.pop_style_color()
    _, STATE["show_done"] = imgui.checkbox("Show completed", STATE["show_done"])
    imgui.same_line()
    imgui.button("New task", 90, 0)
    imgui.separator()
    with imgui.begin_child("tasks", 0, 0, False):
        avail = imgui.get_content_region_available().x
        wide = avail >= STATE["meta_split"]
        if not STATE["sections"]:
            empty_state()
        for si, s in enumerate(STATE["sections"]):
            section(si, s, STATE["show_done"], shown, wide, avail)
            imgui.spacing()
