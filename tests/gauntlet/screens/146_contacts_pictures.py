import meltygui_imgui as imgui

TITLE = "Contacts"
SIZE = (960, 600)

FONTS = {"title": ("serif-bold", 22), "name": ("sans-bold", 15), "body": ("sans", 14)}
FONT = {}
IMAGES = {
    "mail": (24, 24),
    "avatar_ada": (96, 96),
    "avatar_ben": (96, 96),
    "avatar_chloe": (96, 96),
    "avatar_dev": (96, 96),
    "avatar_elena": (96, 96),
    "avatar_farid": (96, 96),
}
IMAGE = {}

# Layout sizes: how the rows and the profile are spaced.
ROW_PAD = 8
ROW_GAP = 6
TEXT_GAP = 12
MAIL_SIZE = 18
PHOTO_H = 200
FIELD_LABEL_W = 84
ACTION_W = (96, 72, 72)

# Colours: a dimmed thumbnail is unselected, a framed one is the selected contact.
DIM = (1, 1, 1, 0.5)
FRAME = (0.2, 0.45, 0.9, 1)
BORDER = (0.55, 0.55, 0.55, 1)
DIVIDER = (0.5, 0.5, 0.5, 0.35)
MAIL_TINT = (0.6, 0.6, 0.6, 1)


class face:  # with face("title"): imgui.text("Heading")
    def __init__(self, name):
        self.font = FONT.get(name)

    def __enter__(self):
        if self.font is not None:
            imgui.push_font(self.font)

    def __exit__(self, *exc):
        if self.font is not None:
            imgui.pop_font()


def texture(name):  # 0 where no pictures were loaded: the picture's box stays, empty
    return IMAGE.get(name, 0)


def aspect(name):
    w, h = IMAGES[name]
    return w / h


def cover_uv(box_w, box_h, pic_aspect):
    # The part of the picture that fills the box without stretching.
    box = box_w / box_h
    if box > pic_aspect:
        v = pic_aspect / box
        return (0, (1 - v) / 2), (1, (1 + v) / 2)
    u = box / pic_aspect
    return ((1 - u) / 2, 0), ((1 + u) / 2, 1)


def draw_photo(name, box_w):
    # STATE["profile_fill"] picks crop (fill the box) or fit (whole picture, room around it).
    pic_aspect = aspect(name)
    if STATE["profile_fill"]:
        uv0, uv1 = cover_uv(box_w, PHOTO_H, pic_aspect)
        imgui.image(texture(name), box_w, PHOTO_H, uv0=uv0, uv1=uv1, border_color=BORDER)
        return
    fit_w = min(box_w, PHOTO_H * pic_aspect)
    fit_h = fit_w / pic_aspect
    imgui.indent((box_w - fit_w) / 2)
    imgui.image(texture(name), fit_w, fit_h, border_color=BORDER)
    imgui.unindent((box_w - fit_w) / 2)
    imgui.dummy(0, PHOTO_H - fit_h)


def draw_list_panel():
    contacts = STATE["contacts"]
    with face("title"):
        imgui.text("Contacts")
    imgui.text_disabled(f"{len(contacts)} people")
    imgui.spacing()
    if not contacts:
        imgui.text_disabled("No contacts yet")
        return

    width = imgui.get_content_region_available().x
    thumb = STATE["thumb"]
    text_w = max(width - (2 * ROW_PAD + thumb + 2 * TEXT_GAP + MAIL_SIZE), 40)
    divider = imgui.get_color_u32_rgba(*DIVIDER)
    draw_list = imgui.get_window_draw_list()

    for i, c in enumerate(contacts):
        imgui.push_id(str(i))
        with face("name"):
            name_h = imgui.get_text_line_height()
        with face("body"):
            detail_h = imgui.calc_text_size(c["detail"], wrap_width=text_w).y
        row_h = max(thumb, name_h + detail_h) + 2 * ROW_PAD
        x, y = imgui.get_cursor_screen_pos()
        selected = i == STATE["selected"]

        # The row is one selectable; the picture, text and mail button are drawn over it.
        if imgui.selectable("##row", selected, 0, width, row_h)[0]:
            STATE["selected"] = i

        imgui.set_cursor_screen_pos((x + ROW_PAD, y + (row_h - thumb) / 2))
        imgui.image(
            texture(c["photo"]), thumb, thumb,
            tint_color=(1, 1, 1, 1) if selected else DIM,
            border_color=FRAME if selected else (0, 0, 0, 0),
        )

        text_x = x + ROW_PAD + thumb + TEXT_GAP
        text_top = y + (row_h - name_h - detail_h) / 2
        imgui.set_cursor_screen_pos((text_x, text_top))
        with face("name"):
            imgui.text(c["name"])
        imgui.set_cursor_screen_pos((text_x, text_top + name_h))
        wrap_x = imgui.get_cursor_pos().x + text_w
        with face("body"):
            imgui.push_text_wrap_pos(wrap_x)
            imgui.text_disabled(c["detail"])
            imgui.pop_text_wrap_pos()

        imgui.set_cursor_screen_pos((x + width - ROW_PAD - MAIL_SIZE, y + (row_h - MAIL_SIZE) / 2))
        imgui.push_id("mail")
        if imgui.image_button(texture("mail"), MAIL_SIZE, MAIL_SIZE, tint_color=MAIL_TINT, frame_padding=2):
            STATE["selected"] = i
        imgui.pop_id()

        line_y = y + row_h + ROW_GAP / 2
        draw_list.add_line(x + ROW_PAD, line_y, x + width - ROW_PAD, line_y, divider)
        imgui.set_cursor_screen_pos((x, y + row_h + ROW_GAP))
        imgui.pop_id()


def draw_profile():
    contacts = STATE["contacts"]
    if not contacts:
        imgui.text_disabled("Add a contact to see its profile")
        return
    c = contacts[STATE["selected"]]
    width = imgui.get_content_region_available().x

    draw_photo(c["photo"], width)
    imgui.spacing()
    with face("title"):
        imgui.text(c["name"])
    imgui.text_disabled(f"{c['role']}, {c['company']}")
    imgui.spacing()
    imgui.button("Message", ACTION_W[0], 0)
    imgui.same_line()
    imgui.button("Call", ACTION_W[1], 0)
    imgui.same_line()
    imgui.button("Edit", ACTION_W[2], 0)
    imgui.spacing()
    imgui.separator()

    fields = (("Email", c["email"]), ("Phone", c["phone"]), ("City", c["city"]), ("Joined", c["joined"]))
    if imgui.begin_table("fields", 2, 0):
        imgui.table_setup_column("Field", imgui.TABLE_COLUMN_WIDTH_FIXED, FIELD_LABEL_W)
        imgui.table_setup_column("Value", imgui.TABLE_COLUMN_WIDTH_STRETCH, 1)
        for label, value in fields:
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.text_disabled(label)
            imgui.table_next_column()
            imgui.text_wrapped(value)
        imgui.end_table()

    imgui.spacing()
    imgui.set_next_item_open(STATE["notes_open"])
    STATE["notes_open"], _ = imgui.collapsing_header("Team notes", None)
    if STATE["notes_open"]:
        imgui.text_wrapped(STATE["note"])


def draw():
    contacts = STATE["contacts"]
    STATE["selected"] = min(max(STATE["selected"], 0), max(len(contacts) - 1, 0))
    avail = imgui.get_content_region_available()
    list_w = STATE["list_width"]
    with imgui.begin_child("contacts", list_w, avail.y, True):
        draw_list_panel()
    imgui.same_line()
    with imgui.begin_child("profile", avail.x - list_w - 8, avail.y, True):
        draw_profile()


STATE = {
    "contacts": [
        {"name": "Ada Okafor", "detail": "Design lead, Lisbon", "role": "Design lead",
         "company": "Northwind Studio", "city": "Lisbon", "email": "ada.okafor@example.com",
         "phone": "+351 912 555 018", "joined": "March 2021", "photo": "avatar_ada"},
        {"name": "Ben Lindqvist", "detail": "Backend engineer, Stockholm", "role": "Backend engineer",
         "company": "Kestrel Labs", "city": "Stockholm", "email": "ben.lindqvist@example.com",
         "phone": "+46 70 555 0134", "joined": "January 2019", "photo": "avatar_ben"},
        {"name": "Chloe Martin", "detail": "Product manager, Paris", "role": "Product manager",
         "company": "Northwind Studio", "city": "Paris", "email": "chloe.martin@example.com",
         "phone": "+33 6 55 01 42 17", "joined": "September 2022", "photo": "avatar_chloe"},
        {"name": "Dev Patel", "detail": "Photographer, London", "role": "Photographer",
         "company": "Patel Frames", "city": "London", "email": "dev@example.com",
         "phone": "+44 7700 900 412", "joined": "June 2023", "photo": "avatar_dev"},
        {"name": "Elena Rossi", "detail": "Translator, Milan", "role": "Translator",
         "company": "Parola", "city": "Milan", "email": "elena.rossi@example.com",
         "phone": "+39 02 5550 1187", "joined": "November 2020", "photo": "avatar_elena"},
        {"name": "Farid Haddad", "detail": "Architect, Amman", "role": "Architect",
         "company": "Haddad & Partners", "city": "Amman", "email": "farid.haddad@example.com",
         "phone": "+962 6 555 0199", "joined": "February 2024", "photo": "avatar_farid"},
    ],
    "selected": 0,        # index of the contact the list highlights and the profile shows
    "list_width": 340,    # width of the contact list; the profile takes the rest
    "thumb": 44,          # avatar size in the list rows
    "profile_fill": False,  # True crops the profile picture to fill its box, False shows it whole
    "notes_open": True,   # the Team notes section
    "note": ("Send the spring offsite invitations by Friday. Ada is handling the venue and needs final headcount "
             "from design and product before the deposit is due. Ben asked for a quiet room near the backend "
             "team for the Thursday architecture review. Chloe has the roadmap draft; please comment before the "
             "planning call. Dev will bring the team portraits for the wall. Elena and Farid are not on the "
             "invite list yet, check with them about the translation and site visit."),
}
