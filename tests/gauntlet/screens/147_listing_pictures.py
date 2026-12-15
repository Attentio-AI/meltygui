import meltygui_imgui as imgui

TITLE = "Sunny Oak Terrace"       # what the screen is
SIZE = (1000, 760)

# Layout values
HEAD_ACTIONS_W = 200           # header: the Save and Share buttons column
GALLERY_GAP = 6                # space between thumbnails in the strip
THUMB_FRAME = 2                # frame padding of a thumbnail, its selected border sits in it
THUMB_ASPECT = 0.68            # thumbnail height as a share of its width
SIMILAR_PHOTO_W = 128
SIMILAR_PHOTO_H = 84
SIMILAR_PRICE_W = 110
SIMILAR_BEDS_W = 96
AGENT_PHOTO = 56
BUTTON_W = 92

# Colours
MUTED = (0.42, 0.45, 0.50, 1)
ACCENT = (0.13, 0.41, 0.86, 1)
WHITE = (1, 1, 1, 1)
DIMMED = (1, 1, 1, 0.55)       # tint of an unselected thumbnail
NO_BORDER = (0, 0, 0, 0)

PHOTOS = ["photo_0", "photo_1", "photo_2", "photo_3", "photo_4"]
PHOTO_SIZE = (640, 400)
SIMILAR_PHOTOS = ["home_0", "home_1", "home_2", "home_3"]

FONTS = {
    "title": ("serif-bold", 26),
    "price": ("sans-bold", 24),
    "heading": ("serif-bold", 18),
    "strong": ("sans-bold", 15),
    "body": ("sans", 15),
    "small": ("sans", 13),
    "icon": ("icons", 15),
}
FONT = {}           # filled for you: name -> font. A face the machine lacks is left out

IMAGES = {
    **{name: PHOTO_SIZE for name in PHOTOS},
    **{name: (SIMILAR_PHOTO_W, SIMILAR_PHOTO_H) for name in SIMILAR_PHOTOS},
    "agent": (96, 96),
}
IMAGE = {}          # filled for you: name -> texture id


class face:         # with face("title"): imgui.text("Heading")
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


# Everything that changes at run time. The layout follows each value.
STATE = {
    "selected": 0,          # index of the large picture, framed in the strip
    "thumb_size": 120,      # width of a thumbnail, the strip wraps to fit
    "main_height": 320,     # height of the large picture
    "facts_width": 280,     # width of the facts column beside the photos
    "details_open": True,   # the "Facts and features" section
    "description": (
        "A light-filled single storey home on a quiet street, set back from the road behind a mature oak. "
        "The living room opens through French doors onto a covered terrace and a garden that has been kept "
        "for thirty years, with fruit trees along the south fence and raised beds by the kitchen. The kitchen "
        "was rebuilt in 2021 with white oak cabinets, a gas range and a pantry. Three bedrooms sit down the "
        "hall; the primary has its own bath with a walk-in shower. Hardwood floors run through the house, and "
        "the attic is insulated and floored for storage."
    ),
    "similar": [
        ("home_0", "14 Birch Court", "Riverside", "$612,000", "3 bd, 2 ba"),
        ("home_1", "208 Cedar Hollow", "Riverside", "$588,500", "3 bd, 2 ba"),
        ("home_2", "77 Linden Way", "Oak Hill", "$695,000", "4 bd, 2 ba"),
        ("home_3", "3 Maple Rise", "Riverside", "$641,000", "3 bd, 2.5 ba"),
    ],
}

FACTS = [
    ("Type", "Single family, built 1958"),
    ("Living area", "1,860 sq ft"),
    ("Lot", "0.21 acres"),
    ("Heating", "Forced air, gas"),
    ("Parking", "2 car garage, driveway"),
    ("HOA", "None"),
    ("Schools", "Oak Hill Elementary, Riverside USD"),
]


def cover_uv(picture_size, w, h):
    # The part of a picture that fills a w x h box, centred: (uv0, uv1)
    pic_w, pic_h = picture_size
    w, h = max(w, 1), max(h, 1)
    pic_ratio, box_ratio = pic_w / pic_h, w / h
    if box_ratio >= pic_ratio:
        span = pic_ratio / box_ratio
        return (0, (1 - span) / 2), (1, (1 + span) / 2)
    span = box_ratio / pic_ratio
    return ((1 - span) / 2, 0), ((1 + span) / 2, 1)


def picture(name, w, h, tint=WHITE, border=NO_BORDER):
    uv0, uv1 = cover_uv(IMAGES[name], w, h)
    return imgui.image(texture(name), w, h, uv0, uv1, tint, border)


def header():
    if imgui.begin_table("header", 2, 0):
        imgui.table_setup_column("Address", imgui.TABLE_COLUMN_WIDTH_STRETCH, 1.0)
        imgui.table_setup_column("Actions", imgui.TABLE_COLUMN_WIDTH_FIXED, HEAD_ACTIONS_W)
        imgui.table_next_row()
        imgui.table_next_column()
        with face("title"):
            imgui.text(TITLE)
        with face("icon"):
            imgui.text("")                 # map marker
        imgui.same_line()
        imgui.text_colored("1420 Alder Lane, Riverside, CA 92504", *MUTED)
        imgui.table_next_column()
        imgui.button("Save", BUTTON_W, 0)
        imgui.same_line()
        imgui.button("Share", BUTTON_W, 0)
        imgui.end_table()


def gallery(width):
    size = STATE["thumb_size"]
    height = int(size * THUMB_ASPECT)
    step = size + 2 * THUMB_FRAME
    used = 0
    for i, name in enumerate(PHOTOS):
        if used and used + GALLERY_GAP + step <= width:
            imgui.same_line(0, GALLERY_GAP)
            used += GALLERY_GAP + step
        else:
            used = step
        chosen = i == STATE["selected"]
        uv0, uv1 = cover_uv(PHOTO_SIZE, size, height)
        imgui.push_id(name)
        if imgui.image_button(texture(name), size, height, uv0, uv1,
                              WHITE if chosen else DIMMED,
                              ACCENT if chosen else NO_BORDER, THUMB_FRAME):
            STATE["selected"] = i
        imgui.pop_id()


def photos_column():
    width = imgui.get_content_region_available().x
    index = min(max(STATE["selected"], 0), len(PHOTOS) - 1)
    picture(PHOTOS[index], width, STATE["main_height"])
    imgui.spacing()
    gallery(width)
    imgui.spacing()
    with face("heading"):
        imgui.text("About this home")
    imgui.text_wrapped(STATE["description"])


def facts_table():
    if imgui.begin_table("facts", 2, imgui.TABLE_BORDERS_INNER_HORIZONTAL):
        imgui.table_setup_column("Label", imgui.TABLE_COLUMN_WIDTH_STRETCH, 1.0)
        imgui.table_setup_column("Value", imgui.TABLE_COLUMN_WIDTH_STRETCH, 2.0)
        for label, value in FACTS:
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.text_colored(label, *MUTED)
            imgui.table_next_column()
            imgui.text_wrapped(value)
        imgui.end_table()


def agent_card():
    picture("agent", AGENT_PHOTO, AGENT_PHOTO)
    imgui.same_line()
    with imgui.begin_group():
        with face("strong"):
            imgui.text("Maya Okafor")
        imgui.text_wrapped("Listing agent, Riverside Realty. Usually replies within the hour.")


def facts_column():
    with face("price"):
        imgui.text("$648,000")
    imgui.text_colored("Estimated $3,412 a month", *MUTED)
    imgui.spacing()
    imgui.button("Request a tour", imgui.get_content_region_available().x, 0)
    imgui.spacing()
    agent_card()
    imgui.spacing()
    imgui.set_next_item_open(STATE["details_open"])
    STATE["details_open"], _ = imgui.collapsing_header("Facts and features", None)
    if STATE["details_open"]:
        facts_table()


def listing():
    if imgui.begin_table("listing", 2, 0):
        imgui.table_setup_column("Photos", imgui.TABLE_COLUMN_WIDTH_STRETCH, 1.0)
        imgui.table_setup_column("Facts", imgui.TABLE_COLUMN_WIDTH_FIXED, STATE["facts_width"])
        imgui.table_next_row()
        imgui.table_next_column()
        photos_column()
        imgui.table_next_column()
        facts_column()
        imgui.end_table()


def similar():
    with face("heading"):
        imgui.text("Similar homes nearby")
    if not STATE["similar"]:
        imgui.text_colored("No similar homes in this area.", *MUTED)
        return
    flags = imgui.TABLE_ROW_BACKGROUND | imgui.TABLE_BORDERS_INNER_HORIZONTAL
    if imgui.begin_table("similar", 4, flags):
        imgui.table_setup_column("Photo", imgui.TABLE_COLUMN_WIDTH_FIXED, SIMILAR_PHOTO_W)
        imgui.table_setup_column("Address", imgui.TABLE_COLUMN_WIDTH_STRETCH, 1.0)
        imgui.table_setup_column("Price", imgui.TABLE_COLUMN_WIDTH_FIXED, SIMILAR_PRICE_W)
        imgui.table_setup_column("Beds", imgui.TABLE_COLUMN_WIDTH_FIXED, SIMILAR_BEDS_W)
        imgui.table_headers_row()
        for i, (photo, address, town, price, beds) in enumerate(STATE["similar"]):
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.push_id(f"home{i}")
            picture(photo, SIMILAR_PHOTO_W, SIMILAR_PHOTO_H)
            imgui.pop_id()
            imgui.table_next_column()
            with face("strong"):
                imgui.text(address)
            imgui.text_colored(town, *MUTED)
            imgui.table_next_column()
            imgui.text(price)
            imgui.table_next_column()
            imgui.text(beds)
        imgui.end_table()


def draw():
    with imgui.begin_child("page", 0, 0, False):
        header()
        imgui.spacing()
        listing()
        imgui.spacing()
        similar()
