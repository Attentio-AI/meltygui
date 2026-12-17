import meltygui_imgui as imgui

TITLE = "Harbor admin"        # what the screen is
SIZE = (1016, 680)            # 1000 px of page plus the window padding
BREAKS = ("width",)           # STATE numbers where the layout changes abruptly

SIDE_BY_SIDE_FROM = 860       # at or above: sidebar beside the page, five-column table
CARDS_BELOW = 640             # below: table rows become cards, header buttons fold into More

NAV_W = 190                   # sidebar width, side by side only
NAV_INDENT = 12               # sidebar items under a group heading
PAD = 8
SEARCH_W = 220                # search field in the top bar, side by side only
ACTION_W = 72                 # header button width
ACTION_GAP = 8
FORM_LABEL_W = 80             # invite form label column, side by side only
FORM_FIELD_W = 260
ROLE_W = 96
STATUS_W = 96
SEEN_W = 110
CARD_H = 72                   # one user card in the narrow layout
NAV_BG = (0.11, 0.13, 0.17, 1.0)
CARD_BG = (0.13, 0.15, 0.20, 1.0)
NOTICE_BG = (0.36, 0.27, 0.08, 1.0)
MUTED = (0.62, 0.65, 0.70, 1.0)
STATUS_COLOR = {
    "Active": (0.45, 0.85, 0.55, 1.0),
    "Invited": (0.95, 0.75, 0.35, 1.0),
    "Suspended": (0.95, 0.45, 0.45, 1.0),
}

NAV = [
    ("Overview", ["Dashboard", "Activity"]),
    ("Access", ["Users", "Roles", "Invites"]),
    ("Billing", ["Plans", "Invoices"]),
    ("System", ["Settings", "Logs"]),
]
STRIP = ["Home", "Users", "Roles", "Bills", "Logs"]    # sidebar as a strip, below SIDE_BY_SIDE_FROM
ROLES = ["Owner", "Admin", "Editor", "Viewer"]

STATE = {
    "width": 1000,            # width of the main region, the number the layout follows
    "access_open": True,      # the Access group of the sidebar
    "page": "Users",          # selected sidebar item
    "search": "",
    "show_invite": True,      # the invite form under the header
    "invite": {"name": "Jonas Keller", "email": "jonas.keller@harbor.example", "role": 2},
    "notice": (
        "Two accounts are waiting for approval and will be disabled on Friday if nobody reviews them. "
        "Owners receive the weekly access digest every Monday at 08:00, and suspended accounts keep "
        "their audit history for ninety days before it is removed."
    ),
    "users": [
        {"name": "Ada Brandt", "email": "ada.brandt@harbor.example", "role": "Owner", "status": "Active", "seen": "2 min ago"},
        {"name": "Miguel Santos", "email": "miguel.santos@harbor.example", "role": "Admin", "status": "Active", "seen": "14 min ago"},
        {"name": "Priya Raman", "email": "priya.raman@harbor.example", "role": "Editor", "status": "Active", "seen": "1 h ago"},
        {"name": "Tomas Lindqvist", "email": "tomas.lindqvist@harbor.example", "role": "Editor", "status": "Invited", "seen": "never"},
        {"name": "Hana Okoye", "email": "hana.okoye@harbor.example", "role": "Viewer", "status": "Active", "seen": "3 h ago"},
        {"name": "Ben Whitaker", "email": "ben.whitaker@harbor.example", "role": "Viewer", "status": "Suspended", "seen": "9 days ago"},
        {"name": "Sofia Marin", "email": "sofia.marin@harbor.example", "role": "Admin", "status": "Active", "seen": "Yesterday"},
        {"name": "Kenji Mori", "email": "kenji.mori@harbor.example", "role": "Editor", "status": "Invited", "seen": "never"},
    ],
}


def draw():
    width = STATE["width"]
    wide = width >= SIDE_BY_SIDE_FROM
    folded = width < CARDS_BELOW
    with imgui.begin_child("page", width, 0):
        top_bar(wide)
        if wide:
            sidebar()
            imgui.same_line()
        else:
            strip()
        with imgui.begin_child("main", 0, 0):
            main_view(wide, folded)


def top_bar(wide):
    avail = imgui.get_content_region_available().x
    user = "Maya Okafor, Owner"
    user_w = imgui.calc_text_size(user).x
    imgui.set_window_font_scale(1.25)
    imgui.text("Harbor admin")
    imgui.set_window_font_scale(1.0)
    if wide:
        imgui.same_line(avail - user_w - 3 * PAD - SEARCH_W)
        imgui.set_next_item_width(SEARCH_W)
        _, STATE["search"] = imgui.input_text("##search", STATE["search"], 64)
        imgui.same_line(avail - user_w)
        imgui.text(user)
    else:
        imgui.set_next_item_width(avail)
        _, STATE["search"] = imgui.input_text("##search", STATE["search"], 64)
        imgui.text_disabled(user)


def sidebar():
    imgui.push_style_color(imgui.COLOR_CHILD_BACKGROUND, *NAV_BG)
    with imgui.begin_child("nav", NAV_W, 0):
        for group, items in NAV:
            if group == "Access":
                imgui.set_next_item_open(STATE["access_open"])
                STATE["access_open"], _ = imgui.collapsing_header(group, None)
                expanded = STATE["access_open"]
            else:
                expanded, _ = imgui.collapsing_header(group, None, imgui.TREE_NODE_DEFAULT_OPEN)
            if expanded:
                imgui.indent(NAV_INDENT)
                for item in items:
                    clicked, _ = imgui.selectable(item, STATE["page"] == item)
                    if clicked:
                        STATE["page"] = item
                imgui.unindent(NAV_INDENT)
    imgui.pop_style_color()


def strip():
    for i, label in enumerate(STRIP):
        if i:
            imgui.same_line()
        clicked, _ = imgui.selectable(label, STATE["page"] == label)
        if clicked:
            STATE["page"] = label


def main_view(wide, folded):
    query = STATE["search"].lower()
    rows = [u for u in STATE["users"] if query in (u["name"] + " " + u["email"]).lower()]
    notice(STATE["notice"])
    header(folded)
    if STATE["show_invite"]:
        invite_form(wide)
    if folded:
        cards(rows)
    else:
        table(rows, wide)
    if not rows:
        imgui.text_disabled("No users match the search.")


def notice(text):
    avail = imgui.get_content_region_available().x
    height = imgui.calc_text_size(text, wrap_width=avail - 2 * PAD).y + 2 * PAD
    imgui.push_style_color(imgui.COLOR_CHILD_BACKGROUND, *NOTICE_BG)
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (PAD, PAD))
    with imgui.begin_child("notice", 0, height):
        imgui.text_wrapped(text)
    imgui.pop_style_var()
    imgui.pop_style_color()


def header(folded):
    avail = imgui.get_content_region_available().x
    imgui.set_window_font_scale(1.1)
    imgui.text("Users")
    imgui.set_window_font_scale(1.0)
    if folded:
        imgui.same_line(avail - ACTION_W)
        imgui.button("More", ACTION_W)
        return
    labels = ("Invite", "Export", "Import")
    imgui.same_line(avail - len(labels) * ACTION_W - (len(labels) - 1) * ACTION_GAP)
    if imgui.button("Invite", ACTION_W):
        STATE["show_invite"] = not STATE["show_invite"]
    imgui.same_line()
    imgui.button("Export", ACTION_W)
    imgui.same_line()
    imgui.button("Import", ACTION_W)


def form_row(label, wide):
    imgui.text(label)
    if wide:
        imgui.same_line(FORM_LABEL_W)
        imgui.set_next_item_width(FORM_FIELD_W)
    else:
        imgui.set_next_item_width(imgui.get_content_region_available().x)


def invite_form(wide):
    invite = STATE["invite"]
    imgui.text_disabled("Invite a user")
    form_row("Name", wide)
    _, invite["name"] = imgui.input_text("##invite_name", invite["name"], 64)
    form_row("Email", wide)
    _, invite["email"] = imgui.input_text("##invite_email", invite["email"], 96)
    form_row("Role", wide)
    _, invite["role"] = imgui.combo("##invite_role", invite["role"], ROLES)
    imgui.spacing()
    imgui.button("Send invite", 110)
    imgui.separator()


def table(rows, wide):
    if wide:
        columns = [
            ("Name", imgui.TABLE_COLUMN_WIDTH_STRETCH, 3.0),
            ("Email", imgui.TABLE_COLUMN_WIDTH_STRETCH, 4.0),
            ("Role", imgui.TABLE_COLUMN_WIDTH_FIXED, ROLE_W),
            ("Status", imgui.TABLE_COLUMN_WIDTH_FIXED, STATUS_W),
            ("Last seen", imgui.TABLE_COLUMN_WIDTH_FIXED, SEEN_W),
        ]
    else:
        columns = [
            ("Name", imgui.TABLE_COLUMN_WIDTH_STRETCH, 2.0),
            ("Role", imgui.TABLE_COLUMN_WIDTH_FIXED, ROLE_W),
            ("Status", imgui.TABLE_COLUMN_WIDTH_FIXED, STATUS_W),
        ]
    flags = imgui.TABLE_BORDERS_INNER_HORIZONTAL | imgui.TABLE_SIZING_STRETCH_PROP
    if imgui.begin_table("users", len(columns), flags):
        for label, kind, value in columns:
            imgui.table_setup_column(label, kind, value)
        imgui.table_headers_row()
        for user in rows:
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.text(user["name"])
            if not wide:
                imgui.text_disabled(user["email"])
            if wide:
                imgui.table_next_column()
                imgui.text_disabled(user["email"])
            imgui.table_next_column()
            imgui.text(user["role"])
            imgui.table_next_column()
            imgui.text_colored(user["status"], *STATUS_COLOR[user["status"]])
            if wide:
                imgui.table_next_column()
                imgui.text_disabled(user["seen"])
        imgui.end_table()


def cards(rows):
    imgui.push_style_color(imgui.COLOR_CHILD_BACKGROUND, *CARD_BG)
    for i, user in enumerate(rows):
        with imgui.begin_child(f"card{i}", 0, CARD_H, True):
            imgui.text(user["name"])
            imgui.text_disabled(user["email"])
            imgui.text(user["role"])
            imgui.same_line()
            imgui.text_colored(user["status"], *STATUS_COLOR[user["status"]])
            imgui.same_line()
            imgui.text_disabled(user["seen"])
    imgui.pop_style_color()
