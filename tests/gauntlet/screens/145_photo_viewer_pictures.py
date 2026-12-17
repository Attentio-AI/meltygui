import meltygui_imgui as imgui

TITLE = "Photos"           # what the screen is
SIZE = (960, 640)          # the window it is designed for

FONTS = {"title": ("serif-bold", 22), "caption": ("sans-bold", 15), "icon": ("icons", 14)}
FONT = {}                  # filled for you: name -> font. A face the machine lacks is left out
IMAGES = {                 # name -> (width, height) of the picture, in pixels
    "lake": (320, 200), "pine": (320, 200), "harbour": (320, 200),
    "dune": (320, 200), "meadow": (320, 200), "ridge": (320, 200),
}
IMAGE = {}                 # filled for you: name -> texture id

STATE = {
    "photos": [
        {"name": "IMG_2041", "image": "lake", "place": "Still Bay", "taken": "14 Oct 2026, 06:52",
         "caption": "Morning mist over Still Bay before the boats go out.",
         "camera": "Fuji X-T5", "lens": "35 mm f/1.4", "pixels": "6240 x 4160"},
        {"name": "IMG_2057", "image": "pine", "place": "Pine path", "taken": "14 Oct 2026, 11:20",
         "caption": "The path through the pines above the harbour, after rain.",
         "camera": "Fuji X-T5", "lens": "18 mm f/2.8", "pixels": "6240 x 4160"},
        {"name": "IMG_2104", "image": "harbour", "place": "Harbour wall", "taken": "15 Oct 2026, 17:08",
         "caption": "Fishing boats tied up along the harbour wall.",
         "camera": "Fuji X-T5", "lens": "35 mm f/1.4", "pixels": "6240 x 4160"},
        {"name": "IMG_2131", "image": "dune", "place": "Dunes east", "taken": "15 Oct 2026, 18:41",
         "caption": "Marram grass on the dunes at low sun.",
         "camera": "iPhone 16 Pro", "lens": "24 mm f/1.78", "pixels": "4032 x 3024"},
        {"name": "IMG_2186", "image": "meadow", "place": "Campsite", "taken": "16 Oct 2026, 09:14",
         "caption": "Wild flowers in the meadow behind the campsite.",
         "camera": "iPhone 16 Pro", "lens": "13 mm f/2.2", "pixels": "4032 x 3024"},
        {"name": "IMG_2203", "image": "ridge", "place": "Ridge trail", "taken": "17 Oct 2026, 13:37",
         "caption": "The ridge line from the top of the trail, under a clear sky.",
         "camera": "Fuji X-T5", "lens": "16 mm f/4", "pixels": "6240 x 4160"},
    ],
    "selected": 0,          # index of the photo in the preview and framed in the strip
    "crop": False,          # False: the whole picture inside its box; True: fill the box and crop
    "details_open": True,   # the Details header
    "thumb_width": 160,     # width of a thumbnail in the strip; height follows the picture
    "notes": "Lake trip, 14 to 17 October. Six pictures from the north shore: the first morning in mist, "
             "the pine path above the harbour and the dunes at sunset. Click a thumbnail or use the arrows "
             "to step through. Crop to fill trims each picture to the box instead of showing it whole. "
             "Details lists the camera data saved with each file.",
}

# Sizes, in pixels. Change them here.
PAD = 8
HEADER_H = 40
TOOLBAR_W = 290            # room for the arrows, the count and the crop checkbox, at the right
ICON_BUTTON_W = 36
STRIP_EXTRA_W = 30         # the strip's padding and its scrollbar, beside the thumbnails
THUMB_ASPECT = 0.625       # thumbnail height per width (the pictures are 320 x 200)
PREVIEW_H = 330
DETAIL_LABEL_W = 96
COLUMN_GAP = 12

# Colours, as (r, g, b, a) from 0 to 1.
BOX_COLOR = (0.09, 0.09, 0.11, 1)
EDGE_COLOR = (0.30, 0.30, 0.34, 1)
SELECT_COLOR = (0.25, 0.55, 0.95, 1)
DIM_TINT = (0.55, 0.55, 0.55, 1)
LIT_TINT = (1, 1, 1, 1)
MUTED_TEXT = (0.70, 0.70, 0.74, 1)

ICON_PREV = ""       # arrow-left
ICON_NEXT = ""       # arrow-right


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


def picture_size(name):
    return IMAGES.get(name, (320, 200))


def cover_uv(box_w, box_h, pic_w, pic_h):
    """The part of the picture (u0, v0, u1, v1) that fills the box without stretching."""
    box, pic = box_w / box_h, pic_w / pic_h
    if box > pic:                       # box is wider: crop top and bottom
        v = (1 - pic / box) / 2
        return 0, v, 1, 1 - v
    u = (1 - box / pic) / 2             # box is taller: crop the sides
    return u, 0, 1 - u, 1


def paint_box(width, text=None):
    """The preview box, painted at the cursor; text is shown centred when there is no picture."""
    draw = imgui.get_window_draw_list()
    x0, y0 = imgui.get_cursor_screen_pos()
    x1, y1 = x0 + width, y0 + PREVIEW_H
    draw.add_rect_filled(x0, y0, x1, y1, imgui.get_color_u32_rgba(*BOX_COLOR), 4)
    if text:
        tw, th = imgui.calc_text_size(text)
        draw.add_text(x0 + (width - tw) / 2, y0 + (PREVIEW_H - th) / 2, imgui.get_color_u32_rgba(*MUTED_TEXT), text)
    imgui.dummy(width, PREVIEW_H)
    return draw, x0, y0, x1, y1


def preview(photo, crop, width):
    draw, x0, y0, x1, y1 = paint_box(width)
    tex = texture(photo["image"])
    pic_w, pic_h = picture_size(photo["image"])
    white = imgui.get_color_u32_rgba(*LIT_TINT)
    if crop:
        u0, v0, u1, v1 = cover_uv(width, PREVIEW_H, pic_w, pic_h)
        if tex:
            draw.add_image(tex, (x0, y0), (x1, y1), (u0, v0), (u1, v1), white)
    else:
        scale = min(width / pic_w, PREVIEW_H / pic_h)
        w, h = pic_w * scale, pic_h * scale
        ox, oy = x0 + (width - w) / 2, y0 + (PREVIEW_H - h) / 2
        if tex:
            draw.add_image(tex, (ox, oy), (ox + w, oy + h), (0, 0), (1, 1), white)
    draw.add_rect(x0, y0, x1, y1, imgui.get_color_u32_rgba(*EDGE_COLOR), 4)


def icon_button(glyph):
    with face("icon"):
        return imgui.button(glyph, ICON_BUTTON_W)


def detail_rows(photo):
    return (("Taken", photo["taken"]), ("Camera", photo["camera"]), ("Lens", photo["lens"]),
            ("Pixels", photo["pixels"]), ("Place", photo["place"]))


def draw():
    photos = STATE["photos"]
    count = len(photos)
    sel = min(max(STATE["selected"], 0), count - 1)     # -1 when the album is empty
    photo = photos[sel] if count else None
    window_w = imgui.get_window_width()

    # Header: the title at the left, the step buttons and the crop option at the right.
    top = imgui.get_cursor_pos().y
    with face("title"):
        imgui.text(TITLE)
    imgui.set_cursor_pos((window_w - TOOLBAR_W - PAD, top))
    if icon_button(ICON_PREV) and count:
        STATE["selected"] = max(sel - 1, 0)
    imgui.same_line()
    imgui.text(f"{sel + 1 if count else 0} of {count}")
    imgui.same_line()
    if icon_button(ICON_NEXT) and count:
        STATE["selected"] = min(sel + 1, count - 1)
    imgui.same_line(0, COLUMN_GAP + 4)
    _, STATE["crop"] = imgui.checkbox("Crop to fill", STATE["crop"])

    imgui.set_cursor_pos((PAD, top + HEADER_H))
    thumb_w = STATE["thumb_width"]
    thumb_h = thumb_w * THUMB_ASPECT

    # Strip of thumbnails, scrolling on its own.
    with imgui.begin_child("strip", thumb_w + STRIP_EXTRA_W, 0, False):
        for i, item in enumerate(photos):
            imgui.push_id(str(i))
            tint = LIT_TINT if i == sel else DIM_TINT
            if imgui.image_button(texture(item["image"]), thumb_w, thumb_h, (0, 0), (1, 1), tint, (0, 0, 0, 0), 0):
                STATE["selected"] = i
            imgui.pop_id()
            if i == sel:
                x0, y0 = imgui.get_item_rect_min()
                x1, y1 = imgui.get_item_rect_max()
                imgui.get_window_draw_list().add_rect(x0, y0, x1, y1, imgui.get_color_u32_rgba(*SELECT_COLOR), 0, 0, 2)
            imgui.text(item["name"])
            imgui.spacing()

    # The preview, its caption and the details of the selected photo.
    imgui.same_line(0, COLUMN_GAP)
    with imgui.begin_child("info", 0, 0, False):
        if photo:
            preview(photo, STATE["crop"], imgui.get_content_region_available().x)
            imgui.spacing()
            with face("caption"):
                imgui.text_wrapped(photo["caption"])
            imgui.text_disabled(f"{photo['place']}, {photo['taken']}")
        else:
            paint_box(imgui.get_content_region_available().x, "No photos in this album")
        imgui.spacing()

        imgui.set_next_item_open(STATE["details_open"])
        STATE["details_open"], _ = imgui.collapsing_header("Details", None)
        if STATE["details_open"]:
            if photo and imgui.begin_table("details", 2):
                imgui.table_setup_column("Field", imgui.TABLE_COLUMN_WIDTH_FIXED, DETAIL_LABEL_W)
                imgui.table_setup_column("Value", imgui.TABLE_COLUMN_WIDTH_STRETCH, 1.0)
                for label, value in detail_rows(photo):
                    imgui.table_next_row()
                    imgui.table_next_column()
                    imgui.text_disabled(label)
                    imgui.table_next_column()
                    imgui.text(value)
                imgui.end_table()
            elif not photo:
                imgui.text_disabled("No photo selected")

        imgui.separator()
        imgui.text_wrapped(STATE["notes"])
