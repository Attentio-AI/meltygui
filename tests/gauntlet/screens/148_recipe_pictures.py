import meltygui_imgui as imgui

TITLE = "Lemon and Herb Roast Chicken"
SIZE = (1000, 720)

FONTS = {
    "title": ("serif-bold", 26),
    "section": ("serif-bold", 18),
    "body": ("sans", 15),
    "strong": ("sans-bold", 15),
    "icon": ("icons", 15),
}
IMAGES = {
    "banner": (1200, 340),
    "chicken": (96, 96),
    "lemon": (96, 96),
    "thyme": (96, 96),
    "garlic": (96, 96),
    "butter": (96, 96),
    "potato": (96, 96),
    "step1": (300, 200),
    "step2": (300, 200),
    "step3": (300, 200),
    "step4": (300, 200),
}
FONT = {}
IMAGE = {}

STATE = {
    "intro": ("A weeknight-friendly roast that fills the kitchen with lemon and thyme. The butter under the skin "
              "keeps the breast moist while the potatoes soak up the pan juices. Serve with a green salad and "
              "plenty of bread for the gravy."),
    "notes_open": False,
    "notes": ("Use a meat thermometer: the thickest part of the thigh should read 74 °C. Keep the carcass "
              "for a stock the next day."),
    "thumb": 48,        # ingredient thumbnail size in pixels
    "selected": 0,      # index of the ingredient whose picture is framed
    "ingredients": [
        {"name": "Whole chicken", "amount": "1.6 kg", "pic": "chicken"},
        {"name": "Lemons", "amount": "2, zest and juice", "pic": "lemon"},
        {"name": "Fresh thyme", "amount": "a small bunch", "pic": "thyme"},
        {"name": "Garlic", "amount": "4 cloves", "pic": "garlic"},
        {"name": "Unsalted butter", "amount": "60 g, softened", "pic": "butter"},
        {"name": "Waxy potatoes", "amount": "800 g", "pic": "potato"},
    ],
    "steps": [
        {"pic": "step1", "text": "Dry the chicken with kitchen paper and season it inside and out with salt, "
                                  "pepper and the zest of one lemon."},
        {"pic": "step2", "text": "Mix the softened butter with the chopped thyme and crushed garlic, then rub it "
                                  "under the skin and over the breast."},
        {"pic": "step3", "text": "Halve the potatoes, toss them with olive oil and spread them around the chicken "
                                  "in a roasting tin."},
        {"pic": "step4", "text": "Roast for 75 minutes, basting twice, until the juices run clear. Rest for 15 "
                                  "minutes before carving."},
    ],
}

BANNER_H = 170
INGREDIENT_W = 300
TEXT_BLOCK_H = 34       # two text lines of a row
STEP_W, STEP_H = 150, 100
GAP = 12
ICON_GAP = 6
META_GAP = 24
SELECT_BORDER = (0.95, 0.55, 0.15, 1)
DIM_TINT = (0.55, 0.55, 0.55, 1)
META = [("", "Prep 20 min"), ("", "Cook 90 min"), ("", "Serves 4"), ("", "4.8 (212 reviews)")]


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


def cover_uv(name, box_w, box_h):
    """Crop picture `name` to fill a box without stretching it: returns (uv0, uv1)."""
    pic_w, pic_h = IMAGES[name]
    pic, box = pic_w / pic_h, box_w / box_h
    if pic > box:   # wider than the box: crop the sides
        keep = box / pic
        return (0.5 - keep / 2, 0), (0.5 + keep / 2, 1)
    keep = pic / box    # taller than the box: crop top and bottom
    return (0, 0.5 - keep / 2), (1, 0.5 + keep / 2)


def draw_banner():
    x, y = imgui.get_cursor_screen_pos().x, imgui.get_cursor_screen_pos().y
    width = imgui.get_content_region_available().x
    uv0, uv1 = cover_uv("banner", width, BANNER_H)
    imgui.image(texture("banner"), width, BANNER_H, uv0, uv1)
    draw_list = imgui.get_window_draw_list()
    clear = imgui.get_color_u32_rgba(0, 0, 0, 0)
    shade = imgui.get_color_u32_rgba(0, 0, 0, 0.72)
    draw_list.add_rect_filled_multicolor(x, y + BANNER_H - 80, x + width, y + BANNER_H, clear, clear, shade, shade)
    with face("title"):
        draw_list.add_text(x + 16, y + BANNER_H - 42, imgui.get_color_u32_rgba(1, 1, 1, 1), TITLE)


def draw_meta():
    for i, (icon, label) in enumerate(META):
        if i:
            imgui.same_line(0, META_GAP)
        with face("icon"):
            imgui.text(icon)
        imgui.same_line(0, ICON_GAP)
        with face("body"):
            imgui.text(label)


def draw_ingredients():
    thumb = STATE["thumb"]
    with face("section"):
        imgui.text("Ingredients")
    if not STATE["ingredients"]:
        imgui.text_disabled("No ingredients yet.")
    for i, item in enumerate(STATE["ingredients"]):
        imgui.push_id(f"ingredient{i}")
        selected = i == STATE["selected"]
        uv0, uv1 = cover_uv(item["pic"], thumb, thumb)
        tint = (1, 1, 1, 1) if selected else DIM_TINT
        imgui.push_style_color(imgui.COLOR_BUTTON, 0, 0, 0, 0)
        clicked = imgui.image_button(texture(item["pic"]), thumb, thumb, uv0, uv1, tint, (0, 0, 0, 0), 2)
        imgui.pop_style_color()
        if clicked:
            STATE["selected"] = i
        if selected:
            x0, y0 = imgui.get_item_rect_min().x, imgui.get_item_rect_min().y
            x1, y1 = imgui.get_item_rect_max().x, imgui.get_item_rect_max().y
            imgui.get_window_draw_list().add_rect(x0, y0, x1, y1, imgui.get_color_u32_rgba(*SELECT_BORDER), 0, 0, 2)
        imgui.same_line(0, GAP)
        with imgui.begin_group():
            imgui.dummy(0, max(0, (thumb - TEXT_BLOCK_H) / 2))
            with face("strong"):
                imgui.text(item["name"])
            with face("body"):
                imgui.text_disabled(item["amount"])
        imgui.pop_id()
        imgui.spacing()
    imgui.spacing()
    imgui.set_next_item_open(STATE["notes_open"])
    STATE["notes_open"], _ = imgui.collapsing_header("Notes", None)
    if STATE["notes_open"]:
        imgui.text_wrapped(STATE["notes"])


def draw_steps():
    with face("section"):
        imgui.text("Method")
    if not STATE["steps"]:
        imgui.text_disabled("No steps yet.")
    for i, step in enumerate(STATE["steps"]):
        imgui.push_id(f"step{i}")
        uv0, uv1 = cover_uv(step["pic"], STEP_W, STEP_H)
        imgui.image(texture(step["pic"]), STEP_W, STEP_H, uv0, uv1)
        imgui.same_line(0, GAP)
        with imgui.begin_group():
            with face("strong"):
                imgui.text(f"Step {i + 1}")
            imgui.text_wrapped(step["text"])
        imgui.pop_id()
        imgui.spacing()


def draw():
    draw_banner()
    imgui.spacing()
    draw_meta()
    imgui.spacing()
    imgui.text_wrapped(STATE["intro"])
    imgui.spacing()
    if imgui.begin_table("recipe", 2):
        imgui.table_setup_column("ingredients", imgui.TABLE_COLUMN_WIDTH_FIXED, INGREDIENT_W)
        imgui.table_setup_column("method", imgui.TABLE_COLUMN_WIDTH_STRETCH, 1.0)
        imgui.table_next_row()
        imgui.table_next_column()
        draw_ingredients()
        imgui.table_next_column()
        draw_steps()
        imgui.end_table()
