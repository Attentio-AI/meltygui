import meltygui_imgui as imgui

TITLE = "Create PGP keys"
SIZE = (912, 700)

STATE = {
    "width": 880.0,        # the main region's width: 8 px steps, never wider than the window
    "height": 600.0,       # the main region's height: whole rows of 22 px, never taller than the window
    "show_note": True,     # the note about the user ID
    "steps": [
        "Press the + button in the top-left corner of the window.",
        "Select GPG Key from the list.",
        "Enter your full name in the Full Name field.",
        "Optionally, add your email address and a comment to describe the key.",
        "Press Create.",
        "In the password dialog, enter a password for the key. Retype the password to confirm your choice.",
        "Press OK to finish.",
    ],
    "strength_text": "The key strength is measured in terms of the size of the key in bits. It is difficult and more "
                     "time consuming to break a strong key, but strong keys will slow down the encryption and signing "
                     "process. You should choose your key strength in Passwords and Keys depending on how long you want "
                     "to use the key. A small key is sufficient for short term use while a large key is more suitable "
                     "for long term use.",
}
BREAKS = ("width", "height")

GRID = 8                   # width steps, in px
ROW = 22                   # height steps: one body line and its gap
GAP = 16                   # between panes
TOOLBAR_GAP = 16           # toolbar to the main region
TOOL_WIDTH = 160           # the sliders in the toolbar
PANE_PADDING = 8
LINE_GAP = 9               # item spacing: body lines 22 px apart
BLOCK_GAP = 16             # between paragraphs and list items
SECTION_GAP = 21           # before a heading or a bullet
HEADING_GAP = 18           # heading to its text
HEADING_SCALE = 1.9
TEXT_X = 40                # list text, after its number
NOTE_X = 28                # the indented note
BOX_RATIO = (4, 3)         # the preview box, width : height

# Panes most important first: (name, share of the width, min, max). The last ones are left out when the minimums do not fit.
PANES = (("text", 3, 240, 720), ("contents", 1, 120, 200), ("preview", 2, 160, 320))
TOPICS = ("Create PGP keys", "Advanced PGP key options", "Encryption type", "Key Strength", "Expiration Date")

PREVIEW_BG = (0.97, 0.97, 0.98, 1.0)
PREVIEW_BAR = (0.22, 0.45, 0.78, 1.0)
PREVIEW_LINE = (0.62, 0.64, 0.68, 1.0)
PREVIEW_BUTTON = (0.30, 0.56, 0.90, 1.0)

PASSWORDS_TEXT = ("Passwords and Keys will take some time to generate your key. While your key is being created, move your "
                  "mouse around, press some keys on your keyboard, or browse the web. This will help Passwords and Keys "
                  "to create a truly random key. The key will be listed under GnuPG keys.")
NOTE_TEXT = ("The Full Name, Email Address and Comment details of a GnuPG key are called the user ID of the key.")


def share(region, panes):
    """(name, width) of each pane that fits, in order. Fractions share the room within min and max, on the 8 px grid."""
    shown = list(panes)
    while len(shown) > 1 and sum(p[2] for p in shown) + GAP * (len(shown) - 1) > region:
        shown.pop()
    if len(shown) == 1:
        return [(shown[0][0], region)]
    room = region - GAP * (len(shown) - 1)
    sizes, free = {}, shown
    while free:
        part = room / sum(p[1] for p in free)
        out = [p for p in free if not p[2] <= part * p[1] <= p[3]]
        if not out:
            break
        for name, frac, lo, hi in out:
            sizes[name] = lo if part * frac < lo else hi
            room -= sizes[name]
        free = [p for p in free if p not in out]
    for name, frac, lo, hi in free:
        sizes[name] = part * frac
    widths = [[name, int(sizes[name]) // GRID * GRID] for name, *_ in shown]
    widths[0][1] += region - GAP * (len(shown) - 1) - sum(w for _, w in widths)  # spare goes to the first pane
    return [tuple(w) for w in widths]


def gap(extra):
    """Space beyond the normal item spacing (a dummy adds its own spacing too)."""
    imgui.dummy(0, extra - LINE_GAP)


def heading(text):
    imgui.set_window_font_scale(HEADING_SCALE)
    imgui.text_wrapped(text)
    imgui.set_window_font_scale(1.0)
    gap(HEADING_GAP)


def item(number, text):
    imgui.text(f"{number}.")
    imgui.same_line(TEXT_X)
    imgui.text_wrapped(text)


def text_pane():
    heading(TITLE)
    imgui.text_wrapped("To make a new PGP key:")
    gap(BLOCK_GAP)
    for number, step in enumerate(STATE["steps"], 1):
        item(number, step)
        gap(BLOCK_GAP)
    imgui.text_wrapped(PASSWORDS_TEXT)
    if STATE["show_note"]:
        gap(BLOCK_GAP)
        imgui.indent(NOTE_X)
        imgui.text_wrapped(NOTE_TEXT)
        imgui.unindent(NOTE_X)
    gap(SECTION_GAP)

    heading("Advanced PGP key options")
    imgui.text_wrapped("Under Advanced key options, you can choose custom values for encryption type, key strength and key "
                       "expiration date.")
    gap(BLOCK_GAP)
    imgui.bullet_text("")
    gap(SECTION_GAP)

    heading("Encryption type")
    imgui.text_wrapped("Depending on your needs, create keys that can be used for signing only or for both encryption and "
                       "signing. The RSA and DSA-Elgamal algorithms generate equally secure keys.")
    gap(BLOCK_GAP)
    imgui.bullet_text("")
    gap(SECTION_GAP)

    heading("Key Strength")
    imgui.text_wrapped(STATE["strength_text"])
    gap(BLOCK_GAP)
    imgui.bullet_text("")
    gap(SECTION_GAP)

    heading("Expiration Date")
    imgui.text_wrapped("When a key expires, certain actions no longer work. In Passwords and Keys, you can either set your "
                       "key to Never Expire or select an expiration date for it.")
    gap(BLOCK_GAP)
    imgui.text_wrapped("It is recommended that you set an expiration date in case you lose access to the key. Even if your "
                       "key expires, you can change the expiration to a later date.")


def contents_pane():
    imgui.text_disabled("On this page")
    gap(BLOCK_GAP)
    for topic in TOPICS:
        imgui.text_wrapped(topic)
        gap(BLOCK_GAP)


def draw_dialog(draw_list, x, y, w, h):
    """The dialog in proportion to its box: title bar, three fields, one button."""
    def at(fx, fy):
        return x + w * fx, y + h * fy
    draw_list.add_rect_filled(x, y, x + w, y + h, PREVIEW_BG)
    draw_list.add_rect_filled(x, y, x + w, y + h * 0.14, PREVIEW_BAR)
    for row in range(3):
        top = 0.28 + row * 0.18
        draw_list.add_rect_filled(*at(0.10, top), *at(0.90, top + 0.10), (1.0, 1.0, 1.0, 1.0))
        draw_list.add_rect(*at(0.10, top), *at(0.90, top + 0.10), PREVIEW_LINE)
    draw_list.add_rect_filled(*at(0.60, 0.84), *at(0.90, 0.94), PREVIEW_BUTTON, 3)
    draw_list.add_rect(x, y, x + w, y + h, PREVIEW_LINE)


def preview_pane():
    imgui.text_disabled("New key dialog")
    gap(BLOCK_GAP)
    room = imgui.get_content_region_available()
    box_w = min(room.x, room.y * BOX_RATIO[0] / BOX_RATIO[1]) // GRID * GRID
    box_h = box_w * BOX_RATIO[1] // BOX_RATIO[0]
    origin = imgui.get_cursor_screen_pos()
    imgui.dummy(box_w, box_h)
    draw_dialog(imgui.get_window_draw_list(), origin.x, origin.y, box_w, box_h)


PANE_DRAWS = {"text": text_pane, "contents": contents_pane, "preview": preview_pane}


def toolbar():
    imgui.set_next_item_width(TOOL_WIDTH)
    _, STATE["width"] = imgui.slider_float("Width", STATE["width"], 160.0, 1000.0)
    imgui.same_line()
    imgui.set_next_item_width(TOOL_WIDTH)
    _, STATE["height"] = imgui.slider_float("Height", STATE["height"], 120.0, 1000.0)
    imgui.same_line()
    _, STATE["show_note"] = imgui.checkbox("Show the user ID note", STATE["show_note"])


def draw():
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, LINE_GAP))
    full = imgui.get_content_region_available()
    width = min(round(STATE["width"] / GRID) * GRID, full.x // GRID * GRID)
    height = min(round(STATE["height"] / ROW) * ROW, (full.y - imgui.get_frame_height() - TOOLBAR_GAP) // ROW * ROW)
    toolbar()
    gap(TOOLBAR_GAP)

    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    with imgui.begin_child("region", width, height, False):
        for i, (name, pane_width) in enumerate(share(width, PANES)):
            if i:
                imgui.same_line(0, GAP)
            imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (PANE_PADDING, PANE_PADDING))
            with imgui.begin_child(name, pane_width, height, True):
                PANE_DRAWS[name]()
            imgui.pop_style_var()
    imgui.pop_style_var(2)
