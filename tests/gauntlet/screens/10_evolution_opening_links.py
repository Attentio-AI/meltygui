import meltygui_imgui as imgui

TITLE = "Evolution: opening links in the web browser"
SIZE = (607, 1091)

LEFT = 10                               # the text column; its right edge is the window's width less RIGHT_MARGIN
RIGHT_MARGIN = 11
SECTION_LEFT = 6                        # outlines around the sections
STEP_LEFT, STEP_X, NUM_X = 46, 50, 36   # step box, step text, step number
NOTE_LEFT, NOTE_X = 34, 38              # note box, and the note text and the advanced text
GVFS_WIDTH = 524                        # the gvfs note is narrower than the page
MAIL_RIGHT = 546                        # the mail heading wraps at this edge
LINE, ROW = 22, 17                      # pitch and height of a body line
HEAD_LINE, HEAD_ROW = 33, 27            # pitch and height of a heading line
HEAD_GAP = 20                           # from a heading to what follows it
SECTION_GAP = 22                        # from one outlined section to the next
PAD = 4                                 # from an outline to what it holds
HEAD_SCALE = 1.7                        # headings are this many times the body font
TEXT = (0.92, 0.92, 0.92, 1.0)
OUTLINE = (0.55, 0.55, 0.6, 1.0)

INTRO = "In case you use Evolution under a different environment from GNOME,"
XDG_NOTE = ('If the error message "xdg-settings: command not found" is shown, '
            'you need to install the package xdg-utils.')
GVFS_NOTE = ('If the error message "Could not open the link: Operation not supported" '
             'is shown, you need to install the package gvfs.')
PREFERRED = ("If the preferred browser is set as default application but still does not work correctly "
             "please contact your distribution via their forum or bug tracker.")
MAIL = "Change which mail application is used to write emails"
HELP = "Please see the GNOME Desktop Help."
TYPE_COMMAND = "Type this command, replace browser.desktop by the actual filename, and press Enter:"

STATE = {
    "show_mail": True,              # the mail application section
    "show_error_notes": True,       # the two "If the error message" notes
    "steps": [                      # [text, command or ""]: a list of one, or empty, reflows the page
        ["Open a terminal application.", ""],
        ["Find out the name of the .desktop file for your preferred browser. Depending on your browser "
         "and distribution, the file might be called for example epiphany.desktop, firefox.desktop, "
         "google-chrome.desktop, konqbrowser.desktop, or opera-browser.desktop. If you are unsure you can "
         "look up most .desktop files in the folder /usr/share/applications/.", ""],
        [TYPE_COMMAND, "xdg-settings set default-url-scheme-handler https browser.desktop"],
        [TYPE_COMMAND, "xdg-settings set default-url-scheme-handler http browser.desktop"],
        ["Evolution may need to be restarted for the settings to take effect.", ""],
    ],
    "advanced": ("If you have a technical background you can also tweak these settings by defining "
                 "scheme-handlers in $HOME/.local/share/applications/mimeapps.list."),
    "gap": 16.5,                    # space between paragraphs, on top of one line pitch
}


def measure(text, big):
    return imgui.calc_text_size(text).x * (HEAD_SCALE if big else 1)


def wrap(text, width, big):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}" if line else word
        if line and measure(trial, big) > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line] if line else lines


class Page:
    """Rows top to bottom in window coordinates: text, outlines, and the room each text block takes."""

    def __init__(self, gap):
        self.y, self.gap = 10.0, gap
        self.last, self.last_h = 0.0, 0.0
        self.texts, self.frames, self.blocks = [], [], []

    def put(self, x, y, text, big=False):
        self.texts.append((x, y, text, big))
        self.last, self.last_h = y, HEAD_ROW if big else ROW

    def text(self, x, right, text, big=False):
        """Wrap text into lines from x to right; returns the top of the first line."""
        top = self.y
        lines = wrap(text, right - x, big)
        for line in lines:
            self.put(x, self.y, line, big)
            self.y += HEAD_LINE if big else LINE
        if lines:
            self.y += HEAD_GAP if big else self.gap
            self.blocks.append((x, top, right - x, self.last + self.last_h - top))
        return top

    def box(self, x0, x1, top):
        """Outline from top to the bottom of the last row; none when no row was placed below top."""
        if self.last >= top:
            self.frames.append((x0, top - PAD, x1, self.last + self.last_h + PAD))

    def section_gap(self):
        self.y = self.last + self.last_h + PAD + SECTION_GAP


def steps(page, items, right):
    if not items:
        return
    top = page.y
    for number, (text, command) in enumerate(items, 1):
        page.put(NUM_X, page.y, f"{number}.")
        step_top = page.text(STEP_X, right - 8, text)
        box_right = right - 25 if command else right - 4
        page.box(STEP_LEFT, box_right, step_top)
        if command:
            page.text(STEP_X, right - 8, command)
            page.box(STEP_LEFT, box_right, step_top)
    page.box(STEP_LEFT, right - 4, top)


def note(page, text, command, right):
    top = page.text(NOTE_X, right, text)
    page.box(NOTE_LEFT, right, top)
    page.text(NOTE_X, right, command)
    page.box(NOTE_LEFT, right, top)


def draw():
    origin = imgui.get_window_position()
    ox, oy = origin.x, origin.y
    right = imgui.get_window_width() - RIGHT_MARGIN
    page = Page(STATE["gap"])

    page.text(LEFT, right, "Opening links in and from the web browser", big=True)
    section = page.text(LEFT, right, "Change which web browser websites are opened in", big=True)
    body = page.text(LEFT, right, INTRO)
    steps(page, STATE["steps"], right)
    if STATE["show_error_notes"]:
        note(page, XDG_NOTE, "Install xdg-utils", right + 1)
    page.text(LEFT, right, HELP)
    preferred = page.text(LEFT, right + 6, PREFERRED)
    page.box(SECTION_LEFT, right + 6, preferred)
    if STATE["show_error_notes"]:
        note(page, GVFS_NOTE, "Install gvfs", NOTE_X + GVFS_WIDTH)
    page.box(SECTION_LEFT, right + 4, body)
    page.box(SECTION_LEFT, right + 4, section)
    page.section_gap()

    if STATE["show_mail"]:
        mail = page.text(LEFT, MAIL_RIGHT, MAIL, big=True)
        page.box(SECTION_LEFT, MAIL_RIGHT, mail)
        page.text(LEFT, right, HELP)
        page.box(SECTION_LEFT, MAIL_RIGHT, mail)
        page.section_gap()

    advanced = page.text(LEFT, right, "Advanced options", big=True)
    inner = page.text(NOTE_X, right - 11, STATE["advanced"])
    page.box(NOTE_LEFT, right - 11, inner)
    page.box(SECTION_LEFT, right - 11, advanced)

    dl = imgui.get_window_draw_list()
    for x0, y0, x1, y1 in page.frames:
        dl.add_rect(ox + x0, oy + y0, ox + x1, oy + y1, OUTLINE)
    for x, y, text, big in page.texts:
        if big:
            imgui.set_window_font_scale(HEAD_SCALE)
        dl.add_text(ox + x, oy + y, TEXT, text)
        if big:
            imgui.set_window_font_scale(1.0)
    for i, (x, y, w, h) in enumerate(page.blocks):
        imgui.set_cursor_screen_pos((ox + x, oy + y))
        imgui.invisible_button(f"block{i}", w, h)
