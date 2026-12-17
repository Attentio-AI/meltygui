import re

import meltygui_imgui as imgui

TITLE = "Field Notes"             # what the screen is
SIZE = (820, 800)                  # the window it is designed for

# Reading sizes: each sized role has one face per name, declared below.
SIZE_NAMES = ("small", "medium", "large")
SIZED = ("title", "body", "em", "note")

# Layout values
PAD = 8                  # window padding around the whole screen
BAR_PAD = 8              # space above and below the bottom edge of the page
BAR_W = 3                # left accent bar of the quoted passage
QUOTE_PAD = 14           # inside a quoted passage box
QUOTE_INDENT = 28        # quoted passage is set in from the reading column
LEADING = 4              # extra space between wrapped lines

# Colours (r, g, b, a)
CHROME = (0.13, 0.14, 0.16, 1.0)
PAPER = (0.98, 0.96, 0.92, 1.0)
PANEL = (0.93, 0.90, 0.84, 1.0)
INK = (0.12, 0.11, 0.10, 1.0)
MUTED = (0.40, 0.38, 0.35, 1.0)
ACCENT = (0.62, 0.22, 0.12, 1.0)
LIGHT = (0.93, 0.93, 0.95, 1.0)
LIGHT_MUTED = (0.62, 0.64, 0.68, 1.0)

FONTS = {
    "title_small": ("serif-bold", 22),
    "title_medium": ("serif-bold", 26),
    "title_large": ("serif-bold", 30),
    "body_small": ("serif", 14),
    "body_medium": ("serif", 16),
    "body_large": ("serif", 19),
    "em_small": ("serif-italic", 14),
    "em_medium": ("serif-italic", 16),
    "em_large": ("serif-italic", 19),
    "note_small": ("sans", 11),
    "note_medium": ("sans", 12),
    "note_large": ("sans", 14),
    "label": ("sans-bold", 13),
    "meta": ("sans-light", 13),
    "figure": ("mono", 13),
    "icon": ("icons", 14),
}
FONT = {}
IMAGES = {}
IMAGE = {}

STATE = {
    "size": "medium",          # small, medium or large: which declared faces the text uses
    "notes_open": True,        # the Notes section is expanded
    "column": 600.0,           # widest reading column, in px; it narrows to the window
    "passage": "The river takes what it is given and returns it, eventually, downstream, "
               "where someone else is standing.",
    "notes": [
        "The Barrow Lane ferry was licensed for eleven passengers and one cart. The licence was surrendered in `1961`.",
        "Drovers' walls in this county were built without mortar; each stone was laid to shed water, not to hold its neighbour.",
        "The ledger keeps the old calendar for its first decade and changes without comment in `1823`.",
    ],
}

CHAPTER = "CHAPTER 7"
HEADING = "The Long Way Round"
BYLINE = [("label", "Ada Marlowe", INK), ("meta", "    ", MUTED), ("icon", "", MUTED),
          ("meta", " 14 March 2026    ", MUTED), ("icon", "", MUTED), ("meta", " ", MUTED),
          ("figure", "12", INK), ("meta", " min read", MUTED)]
BODY = [
    "The ferry had not run since the spring floods, so the village learned to walk the long way round. "
    "*Nobody* argued about it. The track followed the old drovers' wall for nearly `6 km`, past three gates "
    "and a chapel that lost its roof in the winter of `1947`, and by the second week the children could name "
    "every stile between the bridge and the mill.",
    "My grandmother kept a ledger of those walks. She wrote the times in pencil, the weather in ink, and beside "
    "each entry she drew a small square for anything she considered *unfinished*. There were a great many "
    "squares. Some of them, I think, were simply hopes.",
    "What I remember best is the quiet on the upper path. Sound travelled strangely there: a dog barking across "
    "the valley sounded close enough to touch, while the river, which we could see the whole way, made no "
    "noise at all. We learned to stop talking at the ridge, and not to look down unless we meant to stay a while.",
    "By autumn the water had dropped and the ferry was mended, but nobody went back to the old crossing. The new "
    "path had become the road. *That* is the thing I have never been able to explain to people from the city: a "
    "route is not chosen once. It is chosen again every morning, until it is simply the way things are.",
]
ATTRIBUTION = "Ferry log, Barrow Lane, 1958"


def size_name():
    return STATE["size"] if STATE["size"] in SIZE_NAMES else "medium"


def face_key(role):
    return f"{role}_{size_name()}" if role in SIZED else role


class face:         # with face("title"): imgui.text("Heading")
    def __init__(self, name):
        self.font = FONT.get(name)

    def __enter__(self):
        if self.font is not None:
            imgui.push_font(self.font)

    def __exit__(self, *exc):
        if self.font is not None:
            imgui.pop_font()


def paint(colour):
    return imgui.get_color_u32_rgba(*colour)


def markup(text, role="body", colour=INK):
    """`*word*` is emphasis and `figure` is a mono figure; everything else is plain body text."""
    runs = []
    for part in re.split(r"(\*[^*]+\*|`[^`]+`)", text):
        if not part:
            continue
        if part[0] == "*":
            runs.append(("em", part[1:-1], colour))
        elif part[0] == "`":
            runs.append(("figure", part[1:-1], colour))
        else:
            runs.append((role, part, colour))
    return runs


def place(runs, width):
    """Word-wrap runs of (role, text, colour) to width. Returns (placed, height, widest line).

    Each line sits on one baseline: a smaller face drops by 0.8 times the size difference.
    """
    tokens = []
    for role, text, colour in runs:
        key = face_key(role)
        words = text.split(" ")
        for i, word in enumerate(words):
            token = word + " " if i < len(words) - 1 else word
            if token:
                tokens.append((key, token, colour))
    lines, line, x, widest = [], [], 0.0, 0.0
    for key, token, colour in tokens:
        with face(key):
            advance = imgui.calc_text_size(token).x
            size = imgui.get_font_size()
            line_h = imgui.get_text_line_height()
        if x + advance > width and x > 0:
            lines.append((line, x))
            widest = max(widest, x)
            line, x = [], 0.0
        if x == 0 and not token.strip():
            continue
        line.append((key, token, colour, advance, size, line_h))
        x += advance
    lines.append((line, x))
    widest = max(widest, x)

    placed, y = [], 0.0
    for line, _ in lines:
        if not line:
            continue
        big = max(size for *_, size, _ in line)
        height = max((big - size) * 0.8 + line_h for *_, size, line_h in line)
        x = 0.0
        for key, token, colour, advance, size, _ in line:
            placed.append((x, y + (big - size) * 0.8, key, token, colour))
            x += advance
        y += height + LEADING
    return placed, max(0.0, y - LEADING), widest


def block(runs, width, x=0.0, panel=None, bar=None, pad=0.0):
    """Lay runs out in a box of width at x in the region; paints the panel, bar and text, then reserves its height."""
    draw_list = imgui.get_window_draw_list()
    left, top = imgui.get_cursor_screen_pos()
    left += x
    placed, height, _ = place(runs, width - 2 * pad)
    box = height + 2 * pad
    if panel is not None:
        draw_list.add_rect_filled(left, top, left + width, top + box, paint(panel))
    if bar is not None:
        draw_list.add_rect_filled(left, top, left + BAR_W, top + box, paint(bar))
    for dx, dy, key, token, colour in placed:
        with face(key):
            draw_list.add_text(left + pad + dx, top + pad + dy, paint(colour), token)
    imgui.dummy(imgui.get_content_region_available().x, box)
    return box


def centred_x(runs, avail):
    return max(0.0, (avail - place(runs, 1e9)[2]) / 2)


def draw():
    draw_list = imgui.get_window_draw_list()
    ox, oy = imgui.get_cursor_screen_pos()
    draw_list.add_rect_filled(ox - PAD, oy - PAD, ox - PAD + imgui.get_window_width(),
                              oy - PAD + imgui.get_window_height(), paint(CHROME))

    # Toolbar
    block([("icon", "", ACCENT), ("label", f"  {TITLE.upper()}", LIGHT),
           ("meta", "    Ada Marlowe's reading copy", LIGHT_MUTED)],
          imgui.get_content_region_available().x)
    imgui.set_next_item_width(140)
    _, index = imgui.combo("Text size", SIZE_NAMES.index(size_name()), list(SIZE_NAMES))
    STATE["size"] = SIZE_NAMES[index]

    # Page: a scrolling child that holds the reading column and the footer
    bar = imgui.get_frame_height() + 2 * BAR_PAD
    page_h = max(1.0, imgui.get_content_region_available().y - bar)
    imgui.push_style_color(imgui.COLOR_CHILD_BACKGROUND, *PAPER)
    with imgui.begin_child("page", 0, page_h, False):
        avail = imgui.get_content_region_available().x
        col = min(STATE["column"], avail)
        x = max(0.0, (avail - col) / 2)

        block([("label", CHAPTER, ACCENT)], col, x)
        block([("title", HEADING, INK)], col, x)
        block(BYLINE, col, x)
        imgui.spacing()

        for text in BODY:
            block(markup(text), col, x)
            imgui.dummy(0, 4)

        quote_x = x + QUOTE_INDENT
        block(markup(STATE["passage"], "em", INK), col - QUOTE_INDENT, quote_x,
              panel=PANEL, bar=ACCENT, pad=QUOTE_PAD)
        block([("note", ATTRIBUTION, MUTED)], col - QUOTE_INDENT, quote_x)
        imgui.spacing()
        imgui.set_next_item_open(STATE["notes_open"])
        with face("label"):
            STATE["notes_open"], _ = imgui.collapsing_header("Notes", None)
        if STATE["notes_open"]:
            if STATE["notes"]:
                for number, note in enumerate(STATE["notes"], 1):
                    block([("figure", f"{number}  ", ACCENT)] + markup(note, "note", MUTED), col, x)
            else:
                block([("note", "No notes on this page", MUTED)], col, x)

        imgui.separator()
        info = [("note", "Page ", MUTED), ("figure", "214", INK), ("note", " of ", MUTED), ("figure", "388", INK)]
        block(info, avail, centred_x(info, avail))
    imgui.pop_style_color()
