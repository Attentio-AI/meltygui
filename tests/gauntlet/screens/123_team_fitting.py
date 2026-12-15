import meltygui_imgui as imgui

TITLE = "Team directory"
SIZE = (940, 600)

# Layout, in pixels. Change these to tune the screen.
GAP = 12                 # between cards, and between the directory and the team list
CARD_MIN_W = 240         # below two of these plus GAP, cards go one per row
CARD_PAD = 10
CARD_ROUND = 6
AVATAR_D = 44
AVATAR_R = AVATAR_D / 2
TEXT_GAP = 10            # avatar to text column
LINE_H = 17              # one line of text with spacing
TAG_H = 19               # one framed control
TAG_GAP = 6              # between tags, and between the text lines and the tag row
TAG_PAD = 7              # inside a tag, each side
TEAM_MIN_W = 160         # the team list never gets narrower than this
HEADING_SCALE = 1.25

TEAMS = ("Design", "Backend", "Mobile", "Operations")

BG_CARD = (0.14, 0.16, 0.20, 1.0)
EDGE_CARD = (0.24, 0.27, 0.33, 1.0)
TEXT = (0.92, 0.93, 0.95, 1.0)
MUTED = (0.62, 0.66, 0.72, 1.0)
TAG_BG = (0.20, 0.29, 0.42, 1.0)
TAG_TEXT = (0.80, 0.88, 1.0, 1.0)
PILL_BG = (0.28, 0.29, 0.33, 1.0)
AVATAR_TEXT = (1.0, 1.0, 1.0, 1.0)
AVATAR_COLOR = {
    "Design": (0.55, 0.36, 0.84, 1.0),
    "Backend": (0.25, 0.52, 0.90, 1.0),
    "Mobile": (0.23, 0.66, 0.50, 1.0),
    "Operations": (0.90, 0.55, 0.22, 1.0),
}

STATE = {
    "heading": "Platform team: people, roles and skills across Berlin, Lisbon and remote work",
    "width": 520,          # the directory region, a child window of this size
    "height": 520,
    "show_roles": True,    # the role line under each name
    "show_skills": True,   # the skill tag row under each card
    "team": "All",         # the team filter picked in the list on the right
    "note": ("Skills are listed as each person wrote them. Tags that do not fit in a card are "
             "counted in a +N more tag. Pick a team to show only its people, and turn roles or "
             "skills off to make the cards shorter. Contact details are in the directory system "
             "and are not shown on this page."),
    "items": [
        {"name": "Amara Okafor", "role": "Senior product designer", "team": "Design",
         "tags": ["Figma", "Design systems", "User research", "Prototyping", "Accessibility"]},
        {"name": "Priya Raman", "role": "Staff engineer, rendering", "team": "Backend",
         "tags": ["Rust", "GPU", "C++", "Profiling"]},
        {"name": "Mei Lin Chen", "role": "iOS lead", "team": "Mobile",
         "tags": ["Swift", "SwiftUI", "Core Data", "XCTest", "App Store releases", "Accessibility"]},
        {"name": "Tomas Herrera", "role": "Backend engineer", "team": "Backend",
         "tags": ["Python", "PostgreSQL", "gRPC"]},
        {"name": "Jonas Brandt", "role": "Android engineer", "team": "Mobile",
         "tags": ["Kotlin", "Jetpack Compose"]},
        {"name": "Sven Lindqvist", "role": "Site reliability engineer", "team": "Operations",
         "tags": ["Kubernetes", "Terraform", "Observability", "On-call", "Incident response",
                  "Capacity planning", "Cost review"]},
        {"name": "Hannah Mureithi", "role": "Design researcher", "team": "Design",
         "tags": ["Interviews", "Surveys"]},
        {"name": "Diego Alvarez", "role": "Engineering manager, platform", "team": "Operations",
         "tags": ["Hiring", "Planning", "Roadmaps"]},
        {"name": "Ines Costa", "role": "Backend engineer", "team": "Backend",
         "tags": ["Go", "Kafka", "Event sourcing", "Payments"]},
        {"name": "Kwame Mensah", "role": "Data engineer", "team": "Backend",
         "tags": ["SQL", "Airflow", "dbt", "Spark"]},
        {"name": "Yuki Tanaka", "role": "Mobile designer", "team": "Design",
         "tags": ["Sketch", "Interaction design", "Icons", "Motion"]},
        {"name": "Olena Shevchenko", "role": "Technical writer", "team": "Operations",
         "tags": ["Docs", "API reference", "Markdown", "Localisation"]},
    ],
}

# The width is the only number whose change makes the layout jump: one card per row
# becomes two, and the skill tags and text columns change with it.
BREAKS = ("width",)


def fit_text(text, width):
    """Cut text with '...' so it fits width, found by measuring."""
    if imgui.calc_text_size(text).x <= width:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if imgui.calc_text_size(text[:mid] + "...").x <= width:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo].rstrip() + "..."


def initials(name):
    parts = name.split()
    return (parts[0][0] + parts[-1][0]).upper() if parts else "?"


def tag_width(label):
    return imgui.calc_text_size(label).x + 2 * TAG_PAD


def fit_tags(tags, width):
    """The tags that fit in width as (labels, count of the rest for '+N more')."""
    labels = [fit_text(tag, width - 2 * TAG_PAD) for tag in tags]
    if sum(tag_width(t) for t in labels) + TAG_GAP * max(0, len(labels) - 1) <= width:
        return labels, 0
    used, shown = 0.0, 0
    for i, label in enumerate(labels):
        end = used + (TAG_GAP if i else 0) + tag_width(label)
        rest = len(labels) - i - 1
        if end + TAG_GAP + tag_width(f"+{rest} more") > width:
            break
        used, shown = end, i + 1
    return labels[:shown], len(labels) - shown


def draw_tag(dl, x, y, label, bg, fg):
    w = tag_width(label)
    dl.add_rect_filled(x, y, x + w, y + TAG_H, bg, 4)
    dl.add_text(x + TAG_PAD, y + (TAG_H - imgui.calc_text_size(label).y) / 2, fg, label)
    return w


def draw_card(dl, x, y, w, h, text_h, member, show_roles, show_skills):
    dl.add_rect_filled(x, y, x + w, y + h, BG_CARD, CARD_ROUND)
    dl.add_rect(x, y, x + w, y + h, EDGE_CARD, CARD_ROUND)

    cx, cy = x + CARD_PAD + AVATAR_R, y + h / 2
    dl.add_circle_filled(cx, cy, AVATAR_R, AVATAR_COLOR.get(member["team"], MUTED), 32)
    ini = initials(member["name"])
    ini_size = imgui.calc_text_size(ini)
    dl.add_text(cx - ini_size.x / 2, cy - ini_size.y / 2, AVATAR_TEXT, ini)

    tx = x + CARD_PAD + AVATAR_D + TEXT_GAP
    tw = x + w - CARD_PAD - tx
    ty = y + (h - text_h) / 2
    dl.add_text(tx, ty, TEXT, fit_text(member["name"], tw))
    line = LINE_H
    if show_roles:
        dl.add_text(tx, ty + line, MUTED, fit_text(member["role"], tw))
        line += LINE_H
    if show_skills:
        row_y = ty + line + TAG_GAP
        if not member["tags"]:
            dl.add_text(tx, row_y + (TAG_H - LINE_H) / 2 + 1, MUTED, "No skills listed")
            return
        labels, more = fit_tags(member["tags"], tw)
        x_tag = tx
        for label in labels:
            x_tag += draw_tag(dl, x_tag, row_y, label, TAG_BG, TAG_TEXT) + TAG_GAP
        if more:
            draw_tag(dl, x_tag, row_y, f"+{more} more", PILL_BG, MUTED)


def draw_directory(members, width, height, show_roles, show_skills):
    dl = imgui.get_window_draw_list()
    x0, y0 = imgui.get_cursor_screen_pos()
    cols = 2 if width >= 2 * CARD_MIN_W + GAP else 1
    card_w = (width - GAP * (cols - 1)) / cols
    text_h = LINE_H * (1 + show_roles) + ((TAG_GAP + TAG_H) if show_skills else 0)
    card_h = 2 * CARD_PAD + max(AVATAR_D, text_h)
    slot = card_h + GAP

    rows = -(-len(members) // cols)
    if rows * slot - GAP <= height:
        shown = len(members)
    else:
        shown = min(len(members), ((height - LINE_H) // slot) * cols)

    for k, member in enumerate(members[:shown]):
        r, c = divmod(k, cols)
        draw_card(dl, x0 + c * (card_w + GAP), y0 + r * slot, card_w, card_h, text_h,
                  member, show_roles, show_skills)

    if not members:
        dl.add_text(x0, y0, MUTED, "No one in this team yet.")
    elif shown < len(members):
        dl.add_text(x0, y0 + (shown // cols) * slot, MUTED, f"+{len(members) - shown} more people")
    imgui.dummy(width, height)


def visible_members():
    team = STATE["team"]
    return [m for m in STATE["items"] if team == "All" or m["team"] == team]


def draw_team_list():
    imgui.text("Teams")
    imgui.separator()
    for team in ("All",) + TEAMS:
        count = len(STATE["items"]) if team == "All" else sum(m["team"] == team for m in STATE["items"])
        clicked, _ = imgui.selectable(f"{team} ({count})", STATE["team"] == team)
        if clicked:
            STATE["team"] = team
    imgui.spacing()
    imgui.separator()
    imgui.text_wrapped(STATE["note"])


def draw():
    avail = imgui.get_content_region_available().x

    imgui.set_window_font_scale(HEADING_SCALE)
    imgui.text(fit_text(STATE["heading"], avail))
    imgui.set_window_font_scale(1.0)

    _, STATE["show_roles"] = imgui.checkbox("Show roles", STATE["show_roles"])
    imgui.same_line()
    _, STATE["show_skills"] = imgui.checkbox("Show skills", STATE["show_skills"])
    members = visible_members()
    imgui.same_line()
    imgui.text_disabled(f"{len(members)} people")
    imgui.separator()

    child_w = max(0, min(STATE["width"], avail - GAP - TEAM_MIN_W))
    child_h = min(STATE["height"], imgui.get_content_region_available().y)
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    with imgui.begin_child("directory", child_w, child_h, False):
        draw_directory(members, child_w, child_h, STATE["show_roles"], STATE["show_skills"])
    imgui.pop_style_var()

    imgui.same_line(0, GAP)
    with imgui.begin_child("teams", avail - child_w - GAP, child_h, False):
        draw_team_list()
