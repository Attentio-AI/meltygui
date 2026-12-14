import meltygui_imgui as imgui

TITLE = "Disable command-line access"
SIZE = (615, 1164)

STATE = {
    "intro": "To disable command-line access for your desktop user, you need to make configuration changes in a number "
             "of different contexts. Bear in mind that the following steps do not remove the desktop user's permissions "
             "to access a command line, but rather remove the ways that the desktop user could access the command line.",
    "bullets": [
        "Set the org.gnome.desktop.lockdown.disable-command-line GSettings key, which prevents the user from accessing "
        "the terminal or specifying a command line to be executed (the Alt F2 command prompt).",
        "Prevent users from accessing the AltF2 command prompt.",
        "Disable switching to virtual terminals (VTs) with the CtrlAltfunction key shortcuts by modifying the X server "
        "configuration.",
        "Remove Terminal and all other terminal applications from the Activities overview in GNOME Shell. You will also "
        "need to prevent the user from installing a new terminal application.",
    ],
    "show_xorg": True,      # the last section, "Disable dropping to a virtual terminal"
    "item_gap": 16.5,       # space after each list item, paragraph and code block
}

PAPER = (0.98, 0.98, 0.99, 1.0)
INK = (0.08, 0.08, 0.09, 1.0)

BODY = 1.06             # font scale of body text, matched to the source line widths
HEADING = 1.8           # font scale of the section headings
BODY_OFFSET = 3.0       # distance from a line's top to its glyphs, at BODY scale
HEADING_OFFSET = 3.4    # the same at HEADING scale
LINE = 22.25            # line pitch of wrapped and code lines
PAD_TOP = 2             # the first heading's glyphs start 10 px down
LEFT = 2                # x of body text, from the content edge
INDENT = 42             # x of list and code text
BULLET_X = 27           # centre of a bullet dot
NUMBER_X = 24           # left of a list number
RIGHT = 2               # gap between text and the right edge
SECTION_GAP = 4.75      # extra space above each heading after the first
HEADING_STEP = 52.5     # a heading's top to the first line under it
CODE_TITLE_STEP = 51.0  # the file name heading to the code under it


class Page:
    """Paints each piece at self.y, then moves self.y down by the piece's height."""

    def __init__(self, width, item_gap):
        self.x, self.y = imgui.get_cursor_screen_pos()
        self.right = self.x + width - RIGHT
        self.item_gap = item_gap
        self.count = 0
        self.space(PAD_TOP)

    def space(self, height):
        imgui.dummy(self.right - self.x, height)
        self.y += height

    def reserve(self, height):
        self.count += 1
        imgui.invisible_button(f"piece{self.count}", self.right - self.x, height)
        self.y += height

    def paint(self, x, y, text, scale=BODY):
        imgui.set_window_font_scale(scale)
        offset = HEADING_OFFSET if scale == HEADING else BODY_OFFSET
        imgui.get_window_draw_list().add_text(self.x + x, y - offset, INK, text)
        imgui.set_window_font_scale(1.0)

    def wrap(self, text, x):
        imgui.set_window_font_scale(BODY)
        width = self.right - (self.x + x)
        lines, line = [], ""
        for word in text.split():
            trial = f"{line} {word}" if line else word
            if line and imgui.calc_text_size(trial).x > width:
                lines.append(line)
                line = word
            else:
                line = trial
        imgui.set_window_font_scale(1.0)
        return lines + [line] if line else lines

    def lines(self, lines, x, gap):
        for i, line in enumerate(lines):
            self.paint(x, self.y + i * LINE, line)
        self.reserve(len(lines) * LINE + gap)

    def heading(self, text, step=HEADING_STEP):
        self.space(SECTION_GAP)
        self.paint(LEFT, self.y, text, HEADING)
        self.reserve(step)

    def paragraph(self, text):
        self.lines(self.wrap(text, LEFT), LEFT, self.item_gap)

    def bullets(self, items):
        dl = imgui.get_window_draw_list()
        for text in items:
            dl.add_circle_filled(self.x + BULLET_X, self.y + 8, 2.6, INK, 12)
            self.lines(self.wrap(text, INDENT), INDENT, self.item_gap)

    def numbered(self, number, text):
        self.paint(NUMBER_X, self.y, f"{number}.")
        self.lines(self.wrap(text, INDENT), INDENT, self.item_gap)

    def code(self, lines):
        self.lines(lines, INDENT, self.item_gap)


def draw():
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, 0))
    origin = imgui.get_window_position()
    imgui.get_window_draw_list().add_rect_filled(origin.x, origin.y, origin.x + SIZE[0], origin.y + SIZE[1], PAPER)
    page = Page(imgui.get_content_region_available().x, STATE["item_gap"])

    page.heading("Disable command-line access")
    page.paragraph(STATE["intro"])
    page.bullets(STATE["bullets"])

    page.heading("Disable the command prompt")
    page.numbered(1, "Create a local database for machine-wide settings in /etc/dconf/db/local.d/00-lockdown:")
    page.code(["# Specify the dconf path [org/gnome/desktop/lockdown] #",
               "Disable the command prompt disable-command-line=true"])
    page.numbered(2, "Override the user's setting and prevent the user from changing it in "
                     "/etc/dconf/db/local.d/locks/lockdown:")
    page.code(["# List the keys used to configure lockdown",
               "/org/gnome/desktop/lockdown/disable-command-line"])

    if STATE["show_xorg"]:
        page.heading("Disable dropping to a virtual terminal")
        page.paragraph("Users can normally use the CtrlAltfunction key shortcuts (for example, CtrlAltF2) to switch "
                       "from the GNOME desktop to a virtual terminal.")
        page.paragraph("If the computer is running the X Window System, you can disable access to all virtual terminals "
                       "by adding a DontVTSwitch option to the Serverflags section in an X configuration file in the "
                       "/etc/X11/xorg.conf.d/ directory.")
        page.numbered(1, "Create or edit an X configuration file in /etc/X11/xorg.conf.d/. For example, "
                         "/etc/X11/xorg.conf.d/10-xorg.conf:")
        page.heading("/etc/X11/xorg.conf.d/10-xorg.conf", CODE_TITLE_STEP)
        page.code(['Section "Serverflags" Option "DontVTSwitch" "yes"', "EndSection"])
        page.numbered(2, "Restart the X server for the changes to take effect.")

    imgui.pop_style_var()
