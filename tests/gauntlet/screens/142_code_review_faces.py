import meltygui_imgui as imgui

TITLE = "Code review"
SIZE = (960, 720)

STATE = {
    "size": "medium",          # small, medium or large: picks the body and code faces below
    "details_open": True,      # the code section under the summary
    "sidebar_width": 250,      # width of the review panel on the right
    "comment_gap": 12,         # space between two comments
    "summary": (
        "This change replaces the fixed retry delay in `uploader/retry.py` with exponential backoff. "
        "Each failed part waits `BASE_DELAY * 2 ** attempt` seconds, honours a `Retry-After` header when the "
        "server sends one, and never waits longer than `MAX_DELAY`. The uploader also gives up after "
        "`max_attempts` and raises `UploadFailed` with the part name, so the caller can show which file failed."
    ),
    "comments": [
        {"author": "Jun Park", "when": "Dec 13, 10:12",
         "text": "Should the cap also apply after the jitter? As written, `next_delay` can return about 45 s "
                 "for a large attempt."},
        {"author": "Maya Okafor", "when": "Dec 13, 15:03",
         "text": "Good catch. The cap now runs after the jitter, so `next_delay` never returns more than "
                 "`MAX_DELAY`. The `retry_after` branch already returns early."},
        {"author": "Sam Reyes", "when": "Dec 14, 16:40",
         "text": "Looks right. Can we add a test for `max_attempts = 0`? It should raise `UploadFailed` "
                 "without calling `send`."},
    ],
}

# Faces: "body", "code" and their small and large cuts follow STATE["size"]
FONTS = {
    "title": ("serif-bold", 24),
    "heading": ("sans-bold", 16),
    "name": ("sans-bold", 14),
    "role": ("sans-italic", 14),
    "caption": ("sans-light", 12),
    "figure": ("mono-light", 13),
    "icon": ("icons", 15),
    "body_small": ("sans", 13),
    "body": ("sans", 15),
    "body_large": ("sans", 18),
    "code_small": ("mono", 11),
    "code": ("mono", 13),
    "code_large": ("mono", 16),
}
FONT = {}           # filled for you: name -> font. A face the machine lacks is left out

SIZE_KEYS = ["small", "medium", "large"]
SIZE_LABELS = ["Small", "Medium", "Large"]
SIZE_SUFFIX = {"small": "_small", "medium": "", "large": "_large"}

# Icons (f-codes from the icon font)
ICON_FILE = ""
ICON_TAG = ""
ICON_CLOCK = ""
ICON_CHECK = ""
ICON_TIMES = ""
ICON_COMMENT = ""

INK = (0.90, 0.91, 0.93, 1.0)
MUTED = (0.58, 0.62, 0.68, 1.0)
ACCENT = (0.38, 0.66, 0.96, 1.0)
CODE_INK = (0.78, 0.86, 1.0, 1.0)
GOOD = (0.45, 0.82, 0.55, 1.0)
BAD = (0.95, 0.45, 0.45, 1.0)
CODE_BG = (0.14, 0.15, 0.18, 1.0)
ADDED_BG = (0.16, 0.31, 0.21, 1.0)

SIDEBAR_GAP = 12
AVATAR = 28
AVATAR_GAP = 10
ASCENT = 0.8        # a baseline sits this fraction of a font size below the top of its line
CODE_PAD = 8        # space above and below the code lines
CODE_TEXT_X = 48    # where code starts, after the line numbers
LINE_NUMBER_RIGHT = 36
CHIP_PAD = 8
CHIP_GAP = 6

CODE_PATH = "src/uploader/retry.py"
CODE = [
    ("MAX_DELAY = 30.0", False),
    ("BASE_DELAY = 0.5", False),
    ("", False),
    ("def next_delay(attempt, retry_after=None):", False),
    ("    if retry_after is not None:", True),
    ("        return min(retry_after, MAX_DELAY)", True),
    ("    delay = BASE_DELAY * 2 ** attempt", False),
    ("    jittered = delay * (0.5 + random.random())", False),
    ("    return min(jittered, MAX_DELAY)", True),
    ("", False),
    ("def upload(part, policy):", False),
    ("    for attempt in range(policy.max_attempts):", False),
    ("        try:", False),
    ("            return send(part)", False),
    ("        except TransientError as err:", False),
    ("            time.sleep(next_delay(attempt, err.retry_after))", False),
    ("    raise UploadFailed(part.name)", False),
]

PEOPLE = [
    ("Maya Okafor", "author", (0.26, 0.40, 0.62, 1.0), "MO"),
    ("Jun Park", "reviewer", (0.42, 0.36, 0.60, 1.0), "JP"),
    ("Sam Reyes", "reviewer", (0.30, 0.52, 0.42, 1.0), "SR"),
]
REVIEW_STATUS = [
    (ICON_CHECK, GOOD, "Jun Park approved"),
    (ICON_TIMES, BAD, "Sam Reyes requested changes"),
]
CHECKS = [
    (ICON_CHECK, GOOD, "build passed on 3.12"),
    (ICON_CHECK, GOOD, "uploader tests, 48 passed"),
    (ICON_TIMES, BAD, "integration: 1 failing"),
]
LABELS = ["bug", "backoff", "uploader"]


class face:         # with face("title"): imgui.text("Heading")
    def __init__(self, name):
        self.font = FONT.get(name)

    def __enter__(self):
        if self.font is not None:
            imgui.push_font(self.font)

    def __exit__(self, *exc):
        if self.font is not None:
            imgui.pop_font()


def packed(rgba):
    return imgui.get_color_u32_rgba(*rgba)


def size_key():
    return STATE["size"] if STATE["size"] in SIZE_SUFFIX else "medium"


def sized(kind):
    return kind + SIZE_SUFFIX[size_key()]


def avail_width():
    return imgui.get_content_region_available().x


def measure(text, name):
    """Width, font size and line height of text in a face."""
    with face(name):
        return imgui.calc_text_size(text).x, imgui.get_font_size(), imgui.get_text_line_height()


def inline(text, colour=INK):
    """Prose in the body face; `backticked` spans in the code face, on the same baseline."""
    runs = []
    for n, part in enumerate(text.split("`")):
        if part:
            runs.append((part, sized("code"), CODE_INK) if n % 2 else (part, sized("body"), colour))
    return runs


def paragraph(runs, width):
    """Paint (text, face, colour) runs wrapped at width, words of a line on one baseline; reserves the height."""
    lines, x = [[]], 0.0
    for text, name, colour in runs:
        for n, piece in enumerate(text.split(" ")):
            words = ([(" ", sized("body"), colour)] if n else []) + ([(piece, name, colour)] if piece else [])
            for word, word_face, word_colour in words:
                w, size, line_h = measure(word, word_face)
                if word != " " and x > 0 and x + w > width:
                    lines.append([])
                    x = 0.0
                if word == " " and x == 0:
                    continue
                lines[-1].append((x, word, word_face, word_colour, w, size, line_h))
                x += w

    origin = imgui.get_cursor_screen_pos()
    draw = imgui.get_window_draw_list()
    top = origin.y
    for line in lines:
        if not line:
            continue
        ascent = max(item[5] * ASCENT for item in line)
        descent = max(item[6] - item[5] * ASCENT for item in line)
        for left, word, word_face, word_colour, w, size, line_h in line:
            if word == " ":
                continue
            y = top + ascent - size * ASCENT
            if word_face.startswith("code"):
                draw.add_rect_filled(origin.x + left - 2, y, origin.x + left + w + 2, y + line_h, packed(CODE_BG), 3)
            with face(word_face):
                draw.add_text(origin.x + left, y, packed(word_colour), word)
        top += ascent + descent
    imgui.dummy(width, top - origin.y)


def heading(text, icon=None, count=None):
    runs = [(text, "heading", INK)]
    if count is not None:
        runs.append(("  " + str(count), "figure", MUTED))
    if icon:
        runs.insert(0, (icon + " ", "icon", ACCENT))
    paragraph(runs, avail_width())


def person(name, role, colour, initials):
    origin = imgui.get_cursor_screen_pos()
    draw = imgui.get_window_draw_list()
    draw.add_circle_filled(origin.x + AVATAR / 2, origin.y + AVATAR / 2, AVATAR / 2, packed(colour), 24)
    _, _, initials_h = measure(initials, "name")
    with face("name"):
        initials_w = imgui.calc_text_size(initials).x
        draw.add_text(origin.x + (AVATAR - initials_w) / 2, origin.y + (AVATAR - initials_h) / 2,
                      packed(INK), initials)
    imgui.dummy(AVATAR, AVATAR)
    imgui.same_line(0, AVATAR_GAP)
    imgui.set_cursor_screen_pos((origin.x + AVATAR + AVATAR_GAP, origin.y + (AVATAR - initials_h) / 2))
    paragraph([(name, "name", INK), ("  " + role, "role", MUTED)], avail_width())
    imgui.set_cursor_screen_pos((origin.x, origin.y + AVATAR))


def chips(labels):
    right = imgui.get_cursor_screen_pos().x + avail_width()
    last = 0.0
    for i, label in enumerate(labels):
        if i and last + CHIP_GAP + imgui.calc_text_size(label).x + 2 * CHIP_PAD <= right:
            imgui.same_line(0, CHIP_GAP)
        imgui.small_button(label)
        last = imgui.get_item_rect_max().x


def code_block():
    name = sized("code")
    width = avail_width()
    with face(name):
        line_h = imgui.get_text_line_height()
    origin = imgui.get_cursor_screen_pos()
    height = len(CODE) * line_h + 2 * CODE_PAD
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(origin.x, origin.y, origin.x + width, origin.y + height, packed(CODE_BG), 4)
    draw.push_clip_rect(origin.x, origin.y, origin.x + width, origin.y + height, True)
    for i, (text, added) in enumerate(CODE):
        y = origin.y + CODE_PAD + i * line_h
        if added:
            draw.add_rect_filled(origin.x, y, origin.x + width, y + line_h, packed(ADDED_BG))
        number = str(i + 1)
        with face(name):
            number_w = imgui.calc_text_size(number).x
            draw.add_text(origin.x + LINE_NUMBER_RIGHT - number_w, y, packed(MUTED), number)
            draw.add_text(origin.x + CODE_TEXT_X, y, packed(CODE_INK), text)
    draw.pop_clip_rect()
    imgui.dummy(width, height)


def code_section():
    added = sum(1 for _, is_added in CODE if is_added)
    imgui.set_next_item_open(STATE["details_open"])
    with face("name"):
        STATE["details_open"], _ = imgui.collapsing_header(f"{CODE_PATH}   +{added}", None)
    if STATE["details_open"]:
        code_block()


def header():
    paragraph([(ICON_FILE + " ", "icon", ACCENT), ("Tighten retry backoff in the uploader", "title", INK)],
              avail_width())
    paragraph([(ICON_TAG + " ", "icon", MUTED), ("feature/retry-backoff", "figure", INK),
               ("   opened ", "caption", MUTED), ("2026-12-11 09:14", "figure", INK),
               ("   last push ", "caption", MUTED), ("2026-12-14 17:02", "figure", INK)], avail_width())
    imgui.spacing()
    imgui.columns(len(PEOPLE), "people", False)
    for i, (name, role, colour, initials) in enumerate(PEOPLE):
        person(name, role, colour, initials)
        if i < len(PEOPLE) - 1:
            imgui.next_column()
    imgui.columns(1)


def thread():
    heading("Summary")
    paragraph(inline(STATE["summary"]), avail_width())
    imgui.spacing()
    code_section()
    imgui.spacing()
    heading("Comments", ICON_COMMENT, len(STATE["comments"]))
    if not STATE["comments"]:
        paragraph([("No comments yet.", sized("body"), MUTED)], avail_width())
    for comment in STATE["comments"]:
        paragraph([(comment["author"], "name", INK), ("  " + comment["when"], "caption", MUTED)], avail_width())
        paragraph(inline(comment["text"]), avail_width())
        imgui.dummy(0, STATE["comment_gap"])


def sidebar():
    imgui.set_next_item_width(avail_width())
    _, index = imgui.combo("Text size", SIZE_KEYS.index(size_key()), SIZE_LABELS)
    STATE["size"] = SIZE_KEYS[index]
    imgui.spacing()
    heading("Review")
    for icon, colour, text in REVIEW_STATUS:
        paragraph([(icon + " ", "icon", colour), (text, sized("body"), INK)], avail_width())
    heading("Checks")
    for icon, colour, text in CHECKS:
        paragraph([(icon + " ", "icon", colour), (text, sized("body"), INK)], avail_width())
    heading("Labels")
    chips(LABELS)
    imgui.spacing()
    paragraph([(ICON_CLOCK + " ", "icon", MUTED), ("Updated 2026-12-14 17:02", "caption", MUTED)], avail_width())


def draw():
    width = avail_width()
    header()
    imgui.separator()
    body_h = imgui.get_content_region_available().y
    main_w = width - STATE["sidebar_width"] - SIDEBAR_GAP
    with imgui.begin_child("thread", main_w, body_h, False):
        thread()
    imgui.same_line(0, SIDEBAR_GAP)
    with imgui.begin_child("review", STATE["sidebar_width"], body_h, True):
        sidebar()
