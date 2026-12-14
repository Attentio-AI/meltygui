import math

import meltygui_imgui as imgui

TITLE = "AT&T bill"
SIZE = (835, 1464)

STATE = {
    "intro": "Managing your AT&T bills, products, and services on the go? It's a snap with myAT&T. "
             "Go to example.com/my to sign in or sign up.",
    "summary_open": True,     # click the "Account summary" heading to fold its rows
    "show_ways": True,        # the "Ways to pay" panel
    "services": [("TV", "Page 2", 171.45), ("Internet", "Page 2", 51.27),
                 ("Phone", "Page 2", 36.98), ("Wireless", "Page 3", 186.24)],
}

# Positions are pixels from the window's top left, as measured on the original.
LEFT, RIGHT = 10.8, 566.7                 # content column
NAME_X, NOTE_X = 62.9, 262.6              # service table columns
PAGE_LABEL_X, PAGE_VALUE_X = 557.2, 689.4 # page block columns
INTRO_TOP, INTRO_WIDTH, INTRO_LINE = 188.7, 556, 15
RULE_TO_INTRO = 219.7                     # intro top to the account rule, after two intro lines
SUMMARY_OPEN_H, SUMMARY_CLOSED_H = 140.5, 40
SERVICE_HEAD_H, ROW_H = 35, 44
TOTAL_GAP = 73                            # total services row to the total due box
WAYS_GAP, WAYS_H = 206, 92                # total due box to the ways panel
BILL, CREDIT = -354.05, -354.05
DUE_TEXT = "AutoPay is scheduled to charge your card on Dec 19, 20XX"
BARCODE = "00000000000000000000000000000000000000000000000000000"

PAPER = (1, 1, 1, 1)
INK = (0.13, 0.13, 0.15, 1)
MUTED = (0.42, 0.42, 0.46, 1)
RULE = (0.3, 0.3, 0.33, 1)
RULE_LIGHT = (0.88, 0.88, 0.9, 1)
PANEL = (0.93, 0.94, 0.95, 1)
BLUE = (0.0, 0.62, 0.87, 1)
SKY = (0.45, 0.79, 0.95, 1)
NAVY = (0.0, 0.40, 0.75, 1)
GREEN = (0.45, 0.78, 0.25, 1)
ORANGE = (0.98, 0.70, 0.12, 1)
WHITE = (1, 1, 1, 1)


def money(value):
    return f"{'-' if value < 0 else ''}${abs(value):,.2f}"


def wrap(text, width):
    lines, line = [], ""
    for word in text.split():
        trial = word if not line else line + " " + word
        if line and imgui.calc_text_size(trial).x > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + ([line] if line else [])


class Page:
    """Paints at window coordinates; each reserve() also takes its room in the layout and reports clicks."""

    def __init__(self):
        x, y = imgui.get_window_position()
        self.x, self.y = x, y
        self.dl = imgui.get_window_draw_list()

    def text(self, x, y, s, col=INK, scale=1.0, align="left"):
        imgui.set_window_font_scale(scale)
        w = imgui.calc_text_size(s).x
        left = x - w if align == "right" else x - w / 2 if align == "center" else x
        self.dl.add_text(self.x + left, self.y + y, col, s)
        imgui.set_window_font_scale(1.0)

    def rule(self, y, col=RULE, thick=1.0):
        self.dl.add_line(self.x + LEFT, self.y + y, self.x + RIGHT, self.y + y, col, thick)

    def rect(self, x0, y0, x1, y1, col, rounding=0, thick=None):
        if thick is None:
            self.dl.add_rect_filled(self.x + x0, self.y + y0, self.x + x1, self.y + y1, col, rounding)
        else:
            self.dl.add_rect(self.x + x0, self.y + y0, self.x + x1, self.y + y1, col, rounding, 0, thick)

    def reserve(self, name, x, y, w, h):
        imgui.set_cursor_screen_pos((self.x + x, self.y + y))
        return imgui.invisible_button(name, w, h)

    def logo(self, x, y):
        cx, cy, r = self.x + x + 27, self.y + y + 27, 26
        self.dl.add_circle_filled(cx, cy, r, BLUE, 40)
        for dy in (-14, -4, 6):
            half = math.sqrt(r * r - dy * dy) - 2
            self.dl.add_line(cx - half, cy + dy, cx + half, cy + dy, WHITE, 2.5)
        self.text(x + 64, y + 12, "AT&T", INK, 2.3)

    def icon(self, name, x, y):
        if name == "TV":
            self.rect(x, y + 1, x + 27, y + 18, BLUE, 2, thick=2)
            self.dl.add_line(self.x + x + 8, self.y + y + 21, self.x + x + 19, self.y + y + 21, BLUE, 2)
        elif name == "Internet":
            self.dl.add_circle(self.x + x + 12, self.y + y + 11, 10, GREEN, 24, 2)
        elif name == "Phone":
            self.dl.add_line(self.x + x + 15, self.y + y, self.x + x + 6, self.y + y + 22, ORANGE, 4)
        elif name == "Wireless":
            self.rect(x + 6, y, x + 21, y + 22, SKY, 3, thick=2)
        else:
            self.rect(x + 4, y + 4, x + 20, y + 18, MUTED)

    def qr(self, x, y, size):
        self.rect(x, y, x + size, y + size, INK, thick=2)
        for fx, fy in ((4, 4), (size - 18, 4), (4, size - 18)):
            self.rect(x + fx, y + fy, x + fx + 14, y + fy + 14, INK)


def ways(p, top):
    p.text(20, top + 8, "Ways to pay and manage your account:", INK, 1.15)
    items = [(20, "myAT&T app", "iPhone and Android", SKY),
             (170, "example.com", "", BLUE),
             (300, "800.555.0100", "TTY: 800.555.1111", ORANGE)]
    for x, label, sub, col in items:
        p.rect(x, top + 37, x + 12, top + 52, col, 2, thick=2)
        p.text(x + 18, top + 36, label, INK, 1.0)
        if sub:
            p.text(x + 18, top + 52, sub, MUTED, 0.7)
    p.text(455, top + 2, "Scan to pay", INK, 0.7)
    p.qr(455, top + 16, 50)


def donut(p, due):
    cx, cy, r, width = 728, 262, 94, 14     # ring centre and radius: keep the ring inside the window
    for start, end, col in ((-90, 55, SKY), (55, 215, NAVY), (215, 250, GREEN), (250, 270, ORANGE)):
        p.dl.path_clear()
        p.dl.path_arc_to(p.x + cx, p.y + cy, r, math.radians(start), math.radians(end), 48)
        p.dl.path_stroke(col, 0, width)
    p.text(cx, 215, "Total due", INK, 1.0, "center")
    p.text(cx, 242, money(due), INK, 2.9, "center")
    p.text(cx, 306, "AutoPay is scheduled for", INK, 1.0, "center")
    p.text(cx, 324, "Dec 19, 20XX", INK, 1.0, "center")


def account(p, top):
    p.rule(top, RULE, 1.5)
    p.text(LEFT, top + 9, "Account summary", INK, 1.2)
    if p.reserve("summary", LEFT, top + 2, RIGHT - LEFT, 34):
        STATE["summary_open"] = not STATE["summary_open"]
    if not STATE["summary_open"]:
        return top + SUMMARY_CLOSED_H
    p.text(LEFT, top + 45, "Your last bill")
    p.text(RIGHT, top + 45, money(BILL), INK, 1.0, "right")
    p.rule(top + 71.4)
    p.text(LEFT, top + 80, "Credit balance", INK, 1.2)
    p.text(RIGHT, top + 80, money(CREDIT), INK, 1.2, "right")
    return top + SUMMARY_OPEN_H


def services(p, top):
    p.rule(top, RULE, 1.5)
    p.text(LEFT, top + 8.5, "Service summary", INK, 1.2)
    rows = STATE["services"]
    for i, (name, note, amount) in enumerate(rows):
        y = top + SERVICE_HEAD_H + ROW_H * i
        p.reserve(f"service{i}", LEFT, y, RIGHT - LEFT, ROW_H)
        p.icon(name, 23.6, y + 12)
        p.text(NAME_X, y + 14, name)
        p.text(NOTE_X, y + 17, note, MUTED, 0.75)
        p.text(RIGHT, y + 14, money(amount), INK, 1.0, "right")
        p.rule(y + ROW_H, RULE if i == len(rows) - 1 else RULE_LIGHT)
    bottom = top + SERVICE_HEAD_H + ROW_H * len(rows)
    p.text(LEFT, bottom + 10, "Total services")
    p.text(RIGHT, bottom + 10, money(sum(a for _, _, a in rows)), INK, 1.0, "right")
    return bottom


def draw():
    p = Page()
    p.dl.add_rect_filled(p.x, p.y, p.x + SIZE[0], p.y + SIZE[1], PAPER)

    # Header: logo, customer address, page block.
    p.logo(LEFT, 12.9)
    for i, line in enumerate(("CUSTOMER NAME", "123 ANY STREET", "CITY ST 12345-1234")):
        p.text(240.7, 10.2 + i * 14.4, line)
    for i, (label, value) in enumerate((("Page:", "1 of 8"), ("Issue Date:", "Dec 09, 20XX"),
                                        ("Account Number:", "123456789"))):
        p.text(PAGE_LABEL_X, 10 + i * 19.45, label)
        p.text(PAGE_VALUE_X, 10 + i * 19.45, value)

    # Intro paragraph, then the account block; its place follows the intro's length.
    intro = wrap(STATE["intro"], INTRO_WIDTH)
    for i, line in enumerate(intro):
        p.text(LEFT, INTRO_TOP + i * INTRO_LINE, line)
    account_top = INTRO_TOP + len(intro) * INTRO_LINE + RULE_TO_INTRO
    services_top = account(p, account_top)

    total = sum(a for _, _, a in STATE["services"])
    due = total + CREDIT
    donut(p, due)

    # Service table, then the total due box.
    bottom = services(p, services_top)
    fill_top = bottom + TOTAL_GAP
    p.rect(LEFT, fill_top, RIGHT, fill_top + 33, PANEL)
    p.text(18.2, fill_top + 4.5, "Total due", INK, 1.25)
    p.text(559.3, fill_top + 4.5, money(due), INK, 1.25, "right")
    p.text(18.2, fill_top + 32, DUE_TEXT)

    # Ways to pay, then the bottom address and autopay block.
    ways_top = fill_top + WAYS_GAP
    if STATE["show_ways"]:
        ways(p, ways_top)
    bottom_top = ways_top + (128 if STATE["show_ways"] else 40)
    p.logo(LEFT, bottom_top)
    for i, line in enumerate(("CUSTOMER NAME", "123 ANY STREET", "CITY ST 12345-1234")):
        p.text(180, bottom_top + 12.3 + i * 15, line)
    p.text(498.6, bottom_top + 10, f"AutoPay of {money(due)} is scheduled for", INK, 1.2)
    p.text(498.6, bottom_top + 30.7, "Dec 19, 20XX", INK, 1.2)
    p.text(498.6, bottom_top + 55, "Account number: 123456789")
    for i, line in enumerate(("AT&T", "PO BOX 0000", "SAMPLE CITY, ST 00000-0000")):
        p.text(498.6, bottom_top + 109.5 + i * 14.4, line)
    p.text(136, bottom_top + 238, BARCODE, INK, 1.4)
