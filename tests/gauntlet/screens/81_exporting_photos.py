import meltygui_imgui as imgui

TITLE = "Exporting photos"
SIZE = (619, 1244)
STATE = {
    # Opening fraction per section: 0 closed, 1 open, in between caught half way (clamped).
    "format_open": 1.0,
    "original_open": 1.0,
    "longest_open": 1.0,
    "width_open": 1.0,
    "height_open": 1.0,
    # The sub-items under "A format for export.", one wrapped item each; cut or empty them to change the layout.
    "formats": [
        "Choose Unmodified to export photos in their original format without any edits made in Shotwell. "
        "RAW photos will be exported in their original RAW format.",
        "Choose Current to export photos including edits made in Shotwell. RAW photos will be exported in JPEG "
        "format if you have edited them in Shotwell, and otherwise in their original RAW format.",
        "Or you can choose a particular image format (JPEG, PNG, TIFF, BMP) to be used for exporting. Any edits "
        "made in Shotwell will be included, and Shotwell will convert photos to the destination format.",
    ],
}

INTRO = [
    "To export photos from Shotwell via drag and drop, drag the photos from Shotwell onto a file manager window "
    "or your desktop. The new files will be full-sized copies of the photos in your library. To export the "
    "original file, hold Shift while dropping the photo to the file manager.",
    "Alternatively, select a set of photos and choose the File, Export... command or press Shift+Ctrl+E, which "
    "exports photos while letting you fine-tune the size and dimensions of your photo files. A window will "
    "appear allowing you to make several choices:",
]
QUALITY = "The image quality for exporting (Low, Medium, High, or Maximum)."
SCALING = ("A scaling constraint (which means how Shotwell will decide to scale the photos down), "
           "and the desired pixel size.")
METADATA = ("The option whether you like to export metadatas such as tags or ratings. This can help to save your "
            "privacy if you have geolocation tags or tags which shouldn't be seen by anyone.")
OUTRO = "If selected, Shotwell will write tags, titles, and other metadata to the new files."

PAD = 10                 # margin of the page; change to move the whole screen
LIST_INDENT = 40         # bullet and heading text, from the page margin
SUB_INDENT = 40          # sub-bullets, from the bullet text
HEADING_SCALE = 1.7      # font scale of the title and section headings
HEADING_H = 27           # a heading's line box, also its click area
HEADING_TO_BODY = 26     # heading to body, part of what a section reveals
LINE = 22.3              # pitch of a wrapped line
GAP = 16.5               # between a paragraph or bullet and the next
HEADING_GAP = 21         # above a heading
TEXT = (0.92, 0.92, 0.92, 1.0)
DOT = (0.7, 0.7, 0.7, 1.0)


def wrap(text, width):
    """Greedy word wrap, measured with ImGui's own font."""
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}" if line else word
        if line and imgui.calc_text_size(trial).x > width:
            lines.append(line)
            line = word
        else:
            line = trial
    if line:
        lines.append(line)
    return lines


def place(items, x, right):
    """Lines of (indent, text, dot) items from x: (x, y, text, dot) per line, and the block's height."""
    placed, y = [], 0.0
    for indent, text, dot in items:
        lines = wrap(text, right - x - indent)
        for i, line in enumerate(lines):
            placed.append((x + indent, y + i * LINE, line, dot if i == 0 else None))
        y += len(lines) * LINE + GAP
    return placed, max(0.0, y - GAP)


def paint(dl, placed, top):
    for x, dy, line, dot in placed:
        y = top + dy
        if dot == "disc":
            dl.add_circle_filled(x - 12, y + 8, 2.5, DOT, 8)
        elif dot == "ring":
            dl.add_circle(x - 14, y + 8, 3.5, DOT, 12, 1)
        dl.add_text(x, y, TEXT, line)


def block(dl, items, x, right, y):
    placed, height = place(items, x, right)
    paint(dl, placed, y)
    return y + height


def section(dl, key, title, items, x, right, y, heading):
    """A head line, then its body, revealed as STATE[key] goes from 0 (closed) to 1 (open). Returns the bottom."""
    f = min(1.0, max(0.0, STATE[key]))
    head_h = HEADING_H if heading else LINE
    gap = HEADING_TO_BODY if heading else GAP
    placed, body_h = place(items, x, right)
    imgui.set_window_font_scale(HEADING_SCALE if heading else 1.0)
    dl.add_text(x, y, TEXT, title)
    dl.add_circle_filled(x - 12, y + (14 if heading else 8), 2.5, DOT, 8)
    imgui.set_window_font_scale(1.0)
    reveal = f * (gap + body_h)
    if f > 0:
        # The body is painted at full size and clipped to the part that has opened, so what follows slides down.
        dl.push_clip_rect(x, y + head_h, right, y + head_h + reveal, True)
        paint(dl, placed, y + head_h + gap)
        dl.pop_clip_rect()
    imgui.set_cursor_screen_pos((x, y))
    if imgui.invisible_button(f"{key}##head", right - x, head_h):
        STATE[key] = 0.0 if f >= 0.5 else 1.0
    return y + head_h + reveal


def draw():
    dl = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    right = x + imgui.get_content_region_available().x
    list_x = x + LIST_INDENT

    imgui.set_window_font_scale(HEADING_SCALE)
    dl.add_text(x, y, TEXT, TITLE)
    imgui.set_window_font_scale(1.0)
    y += HEADING_H + HEADING_TO_BODY
    for text in INTRO:
        y = block(dl, [(0, text, None)], x, right, y) + GAP

    subs = [(SUB_INDENT, text, "ring") for text in STATE["formats"]]
    y = section(dl, "format_open", "A format for export.", subs, list_x, right, y, False) + GAP
    y = block(dl, [(0, QUALITY, "disc")], list_x, right, y) + GAP
    y = block(dl, [(0, SCALING, "disc")], list_x, right, y) + HEADING_GAP

    sizes = [
        ("original_open", "Original size", "Image will be exported without any scaling applied"),
        ("longest_open", "Longest edge", "Image will be exported by having its longest edge scaled to Pixels "
                                         "and the other according to the aspect ratio"),
        ("width_open", "Width", "The image width will have its width scaled to the given pixel size and its height "
                                "according to the aspect ratio. This is equivalent to Longest Edge for landscape "
                                "pictures."),
        ("height_open", "Height", "The image height will have its height scaled to the given pixel size and its width "
                                  "according to the aspect ratio. This is equivalent to Longest Edge for portrait "
                                  "pictures."),
    ]
    for key, title, text in sizes:
        y = section(dl, key, title, [(0, text, None)], list_x, right, y, True) + HEADING_GAP

    y = block(dl, [(0, METADATA, "disc")], list_x, right, y - HEADING_GAP + GAP) + GAP
    block(dl, [(0, OUTRO, None)], x, right, y)
