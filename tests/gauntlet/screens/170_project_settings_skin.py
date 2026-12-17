import meltygui_imgui as imgui

TITLE = "Project settings"
SIZE = (960, 640)

FONTS = {"title": ("sans-bold", 18), "small": ("sans", 12)}
FONT = {}           # filled by the program: name -> font
IMAGES = {}
IMAGE = {}


class face:         # with face("title"): imgui.text("Heading")
    def __init__(self, name):
        self.font = FONT.get(name)

    def __enter__(self):
        if self.font is not None:
            imgui.push_font(self.font)

    def __exit__(self, *exc):
        if self.font is not None:
            imgui.pop_font()


# Every padding, spacing, rounding and control size of the page, per density.
DENSITY = (
    {"name": "Compact", "frame": (6, 2), "item": (6, 3), "cell": (6, 2), "window": (8, 6),
     "card": 6, "rounding": 3, "scroll": 10, "grab": 10},
    {"name": "Regular", "frame": (8, 4), "item": (8, 5), "cell": (8, 4), "window": (12, 10),
     "card": 10, "rounding": 5, "scroll": 14, "grab": 12},
    {"name": "Roomy", "frame": (12, 7), "item": (12, 10), "cell": (12, 9), "window": (18, 16),
     "card": 16, "rounding": 8, "scroll": 16, "grab": 14},
)
DENSITY_NAMES = [d["name"] for d in DENSITY]

# Colours (r, g, b, a)
CLEAR = (0.0, 0.0, 0.0, 0.0)
CARD = (0.15, 0.16, 0.19, 1.0)
PANEL = (0.13, 0.14, 0.17, 1.0)
FIELD = (0.09, 0.10, 0.12, 1.0)
EDGE = (0.28, 0.30, 0.35, 1.0)
HOVER = (0.21, 0.23, 0.27, 1.0)
ACCENT = (0.24, 0.50, 0.95, 1.0)
ACCENT_SOFT = (0.24, 0.50, 0.95, 0.30)
DANGER = (0.86, 0.32, 0.32, 1.0)
DANGER_HOVER = (0.95, 0.42, 0.42, 1.0)
MUTED = (0.62, 0.65, 0.70, 1.0)

SIDEBAR_MIN, SIDEBAR_MAX = 130.0, 320.0
SECTIONS = ("General", "Members", "Notifications")
DANGER_SECTION = "Danger zone"
BRANCHES = ["main", "develop", "release/2.4"]
ROLES = ["Owner", "Admin", "Maintainer", "Viewer"]
FREQUENCIES = ["Daily", "Weekly", "Monthly"]

STATE = {
    "section": "General",
    "density": 1,                # index into DENSITY: 0 compact, 1 regular, 2 roomy
    "borders": True,             # frames, cards and table lines drawn with a border
    "sidebar_width": 190.0,      # sidebar width in pixels
    "show_danger": True,         # shows the Danger zone entry under the sections
    "name": "Meltyworks",
    "slug": "meltyworks-app",
    "description": (
        "Meltyworks builds the desktop app and its plugin API. Every push to main runs the "
        "test suite on Linux, macOS and Windows, and a release candidate is cut from the "
        "release branch on Mondays. Reviewers are assigned from the Maintainer role."
    ),
    "public": False,
    "branch": 0,
    "invite": "",
    "members": [
        {"name": "Ada Lovelace", "email": "ada@example.com", "role": 0, "seen": "now"},
        {"name": "Grace Hopper", "email": "grace@example.com", "role": 1, "seen": "2 h ago"},
        {"name": "Linus Ortiz", "email": "linus@example.com", "role": 2, "seen": "yesterday"},
        {"name": "Mira Chen", "email": "mira@example.com", "role": 3, "seen": "3 days ago"},
    ],
    "digest_open": True,         # owned by the collapsing header
    "digest": True,
    "digest_freq": 1,
    "notify_mentions": True,
    "notify_builds": False,
}


def density_index():
    return min(max(int(STATE["density"]), 0), len(DENSITY) - 1)


def push_look(d):
    border = 1.0 if STATE["borders"] else 0.0
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, d["window"])
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, d["frame"])
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, d["item"])
    imgui.push_style_var(imgui.STYLE_CELL_PADDING, d["cell"])
    imgui.push_style_var(imgui.STYLE_FRAME_ROUNDING, d["rounding"])
    imgui.push_style_var(imgui.STYLE_CHILD_ROUNDING, d["rounding"] + 2)
    imgui.push_style_var(imgui.STYLE_GRAB_ROUNDING, d["rounding"])
    imgui.push_style_var(imgui.STYLE_FRAME_BORDERSIZE, border)
    imgui.push_style_var(imgui.STYLE_CHILD_BORDERSIZE, border)
    imgui.push_style_var(imgui.STYLE_SCROLLBAR_SIZE, d["scroll"])
    imgui.push_style_var(imgui.STYLE_GRAB_MIN_SIZE, d["grab"])
    imgui.push_style_var(imgui.STYLE_SELECTABLE_TEXT_ALIGN, (0.0, 0.5))
    imgui.push_style_color(imgui.COLOR_CHILD_BACKGROUND, *PANEL)
    imgui.push_style_color(imgui.COLOR_FRAME_BACKGROUND, *FIELD)
    imgui.push_style_color(imgui.COLOR_BORDER, *EDGE)
    imgui.push_style_color(imgui.COLOR_HEADER, *ACCENT_SOFT)
    imgui.push_style_color(imgui.COLOR_HEADER_HOVERED, *HOVER)


def pop_look():
    imgui.pop_style_color(5)
    imgui.pop_style_var(12)


def flat_buttons_begin():
    imgui.push_style_var(imgui.STYLE_FRAME_BORDERSIZE, 0.0)
    imgui.push_style_color(imgui.COLOR_BUTTON, *CLEAR)
    imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, *HOVER)
    imgui.push_style_color(imgui.COLOR_BUTTON_ACTIVE, *EDGE)


def flat_buttons_end():
    imgui.pop_style_color(3)
    imgui.pop_style_var(1)


class card:         # with card("name", width, height, d): ... a bordered child padded by the density
    def __init__(self, label, width, height, d):
        self.args = (label, width, height, True)
        self.padding = (d["card"], d["card"])

    def __enter__(self):
        imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, self.padding)
        imgui.begin_child(*self.args)

    def __exit__(self, *exc):
        imgui.end_child()
        imgui.pop_style_var(1)


def heading(text):
    with face("title"):
        imgui.text(text)
        return imgui.get_text_line_height()


def stacked_height(d, heights):
    """Height of a card holding items one under another, with the item spacing between them."""
    return sum(heights) + d["item"][1] * (len(heights) - 1) + 2 * d["card"] + 2


def toolbar(d):
    flat_buttons_begin()
    imgui.button("Save", 0, 0)
    imgui.same_line()
    imgui.button("Discard", 0, 0)
    flat_buttons_end()
    imgui.same_line(0, 24)
    imgui.set_next_item_width(130)
    _, STATE["density"] = imgui.combo("Density", density_index(), DENSITY_NAMES)
    imgui.same_line()
    _, STATE["borders"] = imgui.checkbox("Borders", STATE["borders"])


def sidebar(section, d):
    with face("small"):
        imgui.text_colored("PROJECT", *MUTED)
    with face("title"):
        imgui.text(STATE["name"])
    imgui.spacing()
    for name in SECTIONS:
        clicked, _ = imgui.selectable(name, section == name)
        if clicked:
            STATE["section"] = name
    if STATE["show_danger"]:
        imgui.separator()
        imgui.push_style_color(imgui.COLOR_TEXT, *DANGER)
        clicked, _ = imgui.selectable(DANGER_SECTION, section == DANGER_SECTION)
        imgui.pop_style_color(1)
        if clicked:
            STATE["section"] = DANGER_SECTION


def general_page(d, width):
    inner = width - 2 * d["card"] - 2
    desc_h = imgui.calc_text_size(STATE["description"], wrap_width=inner).y
    lh, fh = imgui.get_text_line_height(), imgui.get_frame_height()
    height = stacked_height(d, [fh, fh, lh, desc_h, fh, fh])
    with card("card_project", width, height, d):
        imgui.set_next_item_width(width - 2 * d["card"] - 170)
        _, STATE["name"] = imgui.input_text("Name", STATE["name"], 64)
        imgui.set_next_item_width(width - 2 * d["card"] - 170)
        _, STATE["slug"] = imgui.input_text("Slug", STATE["slug"], 64)
        with face("small"):
            imgui.text_colored("Description", *MUTED)
        imgui.push_text_wrap_pos(0.0)
        imgui.text_wrapped(STATE["description"])
        imgui.pop_text_wrap_pos()
        _, STATE["public"] = imgui.checkbox("Public project", STATE["public"])
        imgui.set_next_item_width(200)
        _, STATE["branch"] = imgui.combo("Default branch", STATE["branch"], BRANCHES)


def notifications_page(d, width):
    fh = imgui.get_frame_height()
    rows = [fh]
    if STATE["digest_open"]:
        rows += [fh, fh] if STATE["digest"] else [fh]
        rows += [fh, fh]
    height = stacked_height(d, rows)
    with card("card_notify", width, height, d):
        imgui.set_next_item_open(STATE["digest_open"])
        STATE["digest_open"], _ = imgui.collapsing_header("Email digests", None)
        if STATE["digest_open"]:
            _, STATE["digest"] = imgui.checkbox("Send a digest", STATE["digest"])
            if STATE["digest"]:
                imgui.set_next_item_width(160)
                _, STATE["digest_freq"] = imgui.combo("Frequency", STATE["digest_freq"], FREQUENCIES)
            _, STATE["notify_mentions"] = imgui.checkbox("Mentions", STATE["notify_mentions"])
            _, STATE["notify_builds"] = imgui.checkbox("Failed builds", STATE["notify_builds"])


def members_page(d, width):
    avail = imgui.get_content_region_available().x
    button_w = imgui.calc_text_size("Invite").x + 2 * imgui.get_style().frame_padding.x
    imgui.set_next_item_width(avail - button_w - imgui.get_style().item_spacing.x)
    _, STATE["invite"] = imgui.input_text_with_hint("##invite", "Email address", STATE["invite"], 128)
    imgui.same_line()
    imgui.button("Invite", button_w, 0)

    flags = imgui.TABLE_ROW_BACKGROUND
    if STATE["borders"]:
        flags |= imgui.TABLE_BORDERS_INNER_HORIZONTAL
    if imgui.begin_table("member_table", 5, flags):
        imgui.table_setup_column("Member", imgui.TABLE_COLUMN_WIDTH_STRETCH, 3)
        imgui.table_setup_column("Email", imgui.TABLE_COLUMN_WIDTH_STRETCH, 4)
        imgui.table_setup_column("Role", imgui.TABLE_COLUMN_WIDTH_FIXED, 120)
        imgui.table_setup_column("Last seen", imgui.TABLE_COLUMN_WIDTH_FIXED, 100)
        imgui.table_setup_column("", imgui.TABLE_COLUMN_WIDTH_FIXED, 72)
        imgui.table_headers_row()
        removed = None
        for i, member in enumerate(STATE["members"]):
            imgui.push_id(str(i))
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.text(member["name"])
            imgui.table_next_column()
            imgui.text_colored(member["email"], *MUTED)
            imgui.table_next_column()
            imgui.set_next_item_width(110)
            _, member["role"] = imgui.combo("##role", member["role"], ROLES)
            imgui.table_next_column()
            imgui.text_disabled(member["seen"])
            imgui.table_next_column()
            if imgui.small_button("Remove"):
                removed = i
            imgui.pop_id()
        if not STATE["members"]:
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.text_disabled("No members yet. Invite someone above.")
        if removed is not None:
            del STATE["members"][removed]
        imgui.end_table()


def danger_page(d, width):
    inner = width - 2 * d["card"] - 2
    with face("title"):
        lh = imgui.get_text_line_height()
    fh = imgui.get_frame_height()
    text = ("Transferring ownership moves every setting and member to a new owner. Deleting the project "
            "removes its builds, tokens and history for good, and cannot be undone.")
    text_h = imgui.calc_text_size(text, wrap_width=inner).y
    height = stacked_height(d, [lh, text_h, fh])
    imgui.push_style_var(imgui.STYLE_CHILD_BORDERSIZE, 1.0)
    imgui.push_style_color(imgui.COLOR_BORDER, *DANGER)
    with card("card_danger", width, height, d):
        with face("title"):
            imgui.text_colored("Irreversible actions", *DANGER)
        imgui.push_text_wrap_pos(0.0)
        imgui.text_wrapped(text)
        imgui.pop_text_wrap_pos()
        imgui.push_style_color(imgui.COLOR_BUTTON, *DANGER)
        imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, *DANGER_HOVER)
        imgui.button("Transfer ownership", 0, 0)
        imgui.same_line()
        imgui.button("Delete project", 0, 0)
        imgui.pop_style_color(2)
    imgui.pop_style_color(1)
    imgui.pop_style_var(1)


def page(section, d, width, height):
    if section == "Members":
        with imgui.begin_child("page_members", width, height, False):
            heading("Members")
            members_page(d, width)
    elif section == "Notifications":
        with imgui.begin_child("page_notify", width, height, False):
            heading("Notifications")
            notifications_page(d, width)
    elif section == DANGER_SECTION:
        with imgui.begin_child("page_danger", width, height, False):
            heading(DANGER_SECTION)
            danger_page(d, width)
    else:
        with imgui.begin_child("page_general", width, height, False):
            heading("General")
            general_page(d, width)


def draw():
    d = DENSITY[density_index()]
    section = STATE["section"]
    if section == DANGER_SECTION and not STATE["show_danger"]:
        section = "General"

    push_look(d)
    toolbar(d)
    imgui.separator()

    avail = imgui.get_content_region_available()
    side_w = min(max(float(STATE["sidebar_width"]), SIDEBAR_MIN), SIDEBAR_MAX)
    gap = d["item"][0]
    with imgui.begin_child("sidebar", side_w, avail.y, False):
        sidebar(section, d)
    imgui.same_line(0, gap)
    page(section, d, avail.x - side_w - gap, avail.y)
    pop_look()
