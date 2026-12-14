import meltygui_imgui as imgui

TITLE = "Invoice"
SIZE = (785, 1193)
STATE = {
    "items": [{"name": "Web Design", "note": "This is a sample description...", "qty": 1.0, "rate": 85.0}],
    "terms": "Payment is due within 30 days from date of invoice. Late payment is subject to fees of 5% per month.",
    "show_bank": True,
    "show_paid": True,
}

# Geometry in window pixels, as measured in the original
LEFT, RIGHT = 10.0, 775.0
LINE = 18.8                                     # pitch of the address and footer lines
TEXT_DY = 0.0                                   # nudge all text against the measured boxes
TITLE_TOP, TITLE_SCALE, LOGO_SCALE, WATERMARK_SCALE = 53.6, 2.5, 1.9, 6.5
PAGE = (10.0, 120.6, 775.4, 758.2)              # the measured page panel
FROM_TOP, TO_TOP = 158.4, 323.1
META_X = [456.5, 612.3, 775.4]                  # invoice number table columns
META_TOP, ROW = 143.1, 23.7                     # top of that table, height of its rows and totals rows
COLS = [10.0, 88.0, 427.0, 543.0, 659.0, 775.0] # line item columns
TABLE_TOP, HEAD_H = 458.3, 36.1
ROW_MIN, NOTE_DY = 38.0, 21.4                   # shortest line item row, note line under the name
TOTALS_X = [456.5, 610.5, 775.4]
GAP, BANK_GAP = 22.5, 53.7                      # table to totals, totals to bank details
FOOTER_TOP = 1132.4
PAD = 12.0                                      # text inset from a cell edge
TAX_RATE = 0.10
WATERMARK = (202.8, 766.8, 598.5, 371.0)        # the diagonal "Paid" stamp, from bottom left to top right

PAPER = (1.0, 1.0, 1.0, 1.0)
PAGE_FILL = (0.985, 0.99, 0.995, 1.0)
INK = (0.12, 0.12, 0.14, 1.0)
RULE = (0.62, 0.64, 0.68, 1.0)
SHADE = (0.93, 0.94, 0.95, 1.0)
BLUE = (0.16, 0.45, 0.78, 1.0)
STAMP = (0.8, 0.82, 0.84, 1.0)

FROM_LINES = ["From:", "DEMO - Sliced Invoices", "Suite 5A-1204", "123 Somewhere Street", "Your City AZ 12345",
              "admin@slicedinvoices.com"]
TO_LINES = ["To:", "Test Business", "123 Somewhere St", "Melbourne, VIC 3000", "test@test.com"]
BANK_LINES = ["ANZ Bank", "ACC # 1234 1234", "BSB # 4321 432"]
META_HEAD = [("Invoice Number", "INV-3337"), ("Order Number", "12345"), ("Invoice Date", "January 25, 2016"),
             ("Due Date", "January 31, 2016")]


def money(value):
    return f"${value:,.2f}"


def text_in(x0, x1, y, s, align="left"):
    """Text in a cell from x0 to x1: left, centred or right, inset by PAD."""
    w = imgui.calc_text_size(s).x
    x = {"left": x0 + PAD, "center": (x0 + x1 - w) / 2, "right": x1 - PAD - w}[align]
    imgui.set_cursor_pos((x, y + TEXT_DY))
    imgui.text(s)


def lines(x, y, items):
    for s in items:
        imgui.set_cursor_pos((x, y + TEXT_DY))
        imgui.text(s)
        y += LINE
    return y


def big(x1, y, s, scale):
    """Right aligned text at a larger size, for the title and logo."""
    imgui.set_window_font_scale(scale)
    w = imgui.calc_text_size(s).x
    imgui.set_cursor_pos((x1 - w, y))
    imgui.text(s)
    imgui.set_window_font_scale(1.0)


def grid(d, o, xs, ys, shaded=()):
    """Cell outlines and shaded rows for a table with column edges xs and row edges ys, behind its text."""
    for r in range(len(ys) - 1):
        for c in range(len(xs) - 1):
            x0, y0, x1, y1 = o[0] + xs[c], o[1] + ys[r], o[0] + xs[c + 1], o[1] + ys[r + 1]
            if r in shaded:
                d.add_rect_filled(x0, y0, x1, y1, SHADE)
            d.add_rect(x0, y0, x1, y1, RULE)


def line_items(d, o, items):
    """Header and one row per item. A row grows with its wrapped note, and the rows below move down."""
    ys = [TABLE_TOP, TABLE_TOP + HEAD_H]
    d.channels_set_current(1)
    with imgui.begin_group():
        for c, s, align in ((0, "Hrs/Qty", "center"), (1, "Service", "left"), (2, "Rate/Price", "right"),
                            (3, "Adjust", "right"), (4, "Sub Total", "right")):
            text_in(COLS[c], COLS[c + 1], TABLE_TOP + 12.7, s, align)
        for item in items:
            y = ys[-1]
            wrap = COLS[2] - COLS[1] - 2 * PAD
            note_h = imgui.calc_text_size(item["note"], wrap_width=wrap).y
            text_in(COLS[0], COLS[1], y + 12.9, f"{item['qty']:.2f}", "center")
            text_in(COLS[1], COLS[2], y + 5.8, item["name"])
            imgui.set_cursor_pos((COLS[1] + PAD, y + NOTE_DY + TEXT_DY))
            imgui.push_text_wrap_pos(COLS[2] - PAD)
            imgui.text_disabled(item["note"])
            imgui.pop_text_wrap_pos()
            text_in(COLS[2], COLS[3], y + 12.9, money(item["rate"]), "right")
            text_in(COLS[3], COLS[4], y + 12.9, "0.00%", "right")
            text_in(COLS[4], COLS[5], y + 12.9, money(item["qty"] * item["rate"]), "right")
            ys.append(y + max(ROW_MIN, NOTE_DY + note_h + 4))
    d.channels_set_current(0)
    grid(d, o, COLS, ys, shaded={0})
    return ys[-1]


def totals(d, o, top, sub, tax, total):
    """Sub total, tax and total in a two column box. The total row is shaded."""
    ys = [top + k * ROW for k in range(4)]
    d.channels_set_current(1)
    with imgui.begin_group():
        for k, (label, value) in enumerate((("Sub Total", sub), ("Tax", tax), ("Total", total))):
            text_in(TOTALS_X[0], TOTALS_X[1], ys[k] + 7.0, label, "right")
            text_in(TOTALS_X[1], TOTALS_X[2], ys[k] + 7.0, money(value), "right")
    d.channels_set_current(0)
    grid(d, o, TOTALS_X, ys, shaded={2})
    return ys[-1]


def watermark():
    """The diagonal stamp: each letter set along the line, drawn in the background channel. Text cannot rotate."""
    x0, y0, x1, y1 = WATERMARK
    word = "Paid"
    imgui.push_style_color(imgui.COLOR_TEXT, *STAMP)
    for i, ch in enumerate(word):
        f = (i + 0.5) / len(word)
        imgui.set_window_font_scale(WATERMARK_SCALE)
        size = imgui.calc_text_size(ch)
        imgui.set_cursor_pos((x0 + (x1 - x0) * f - size.x / 2, y0 + (y1 - y0) * f - size.y / 2))
        imgui.text(ch)
    imgui.set_window_font_scale(1.0)
    imgui.pop_style_color()


def draw():
    d = imgui.get_window_draw_list()
    o = imgui.get_window_position()
    items = STATE["items"]
    sub = sum(item["qty"] * item["rate"] for item in items)
    tax = sub * TAX_RATE
    total = sub + tax

    imgui.push_style_color(imgui.COLOR_TEXT, *INK)
    d.channels_split(2)
    d.channels_set_current(0)
    d.add_rect_filled(o[0], o[1], o[0] + SIZE[0], o[1] + SIZE[1], PAPER)
    x0, y0, x1, y1 = PAGE
    d.add_rect_filled(o[0] + x0, o[1] + y0, o[0] + x1, o[1] + y1, PAGE_FILL)
    d.add_rect(o[0] + x0, o[1] + y0, o[0] + x1, o[1] + y1, SHADE)

    d.channels_set_current(1)
    with imgui.begin_group():
        d.add_circle_filled(o[0] + 22.0, o[1] + 27.0, 12.0, BLUE, 24)
        imgui.set_cursor_pos((42.0, 10.0))
        imgui.set_window_font_scale(LOGO_SCALE)
        imgui.text_colored("SlicedInvoices", *BLUE)
        imgui.set_window_font_scale(1.0)
        big(RIGHT, TITLE_TOP, TITLE, TITLE_SCALE)

    with imgui.begin_group():
        lines(LEFT, FROM_TOP, FROM_LINES)
        lines(LEFT, TO_TOP, TO_LINES)
    with imgui.begin_group():
        for i, (label, value) in enumerate(META_HEAD + [("Total Due", money(total))]):
            top = META_TOP + i * ROW
            text_in(META_X[0], META_X[1], top + 6.9, label)
            text_in(META_X[1], META_X[2], top + 6.9, value)
    d.channels_set_current(0)
    grid(d, o, META_X, [META_TOP + i * ROW for i in range(6)], shaded={4})

    d.channels_set_current(1)
    table_bottom = line_items(d, o, items)
    totals_bottom = totals(d, o, table_bottom + GAP, sub, tax, total)

    if STATE["show_bank"]:
        with imgui.begin_group():
            lines(LEFT, totals_bottom + BANK_GAP, BANK_LINES)

    if STATE["show_paid"]:
        d.channels_set_current(0)
        watermark()
        d.channels_set_current(1)

    with imgui.begin_group():
        y = FOOTER_TOP
        imgui.set_cursor_pos((LEFT, y + TEXT_DY))
        imgui.push_text_wrap_pos(RIGHT)
        imgui.text_wrapped(STATE["terms"])
        imgui.pop_text_wrap_pos()
        y += max(LINE, imgui.calc_text_size(STATE["terms"], wrap_width=RIGHT - LEFT).y + 5.8)
        lines(LEFT, y, ["Thanks for choosing DEMO - Sliced Invoices | admin@slicedinvoices.com", "Page 1/1"])

    d.channels_merge()
    imgui.pop_style_color()
