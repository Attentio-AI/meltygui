import meltygui_imgui as imgui

TITLE = "Invoice"
SIZE = (702, 1148)

STATE = {
    "items_open": True,          # the Items header is a collapsing header: it shows and hides the table
    "items": [                   # one row per line item; minutes is None when there is no duration
        {"date": "2016-04-03", "text": "Arc reactor", "minutes": None, "qty": 1, "price": 13000.00, "total": 13000.00},
        {"date": "2016-04-05", "text": "Flux capacitor", "minutes": None, "qty": 1, "price": 27000.00, "total": 27000.00},
        {"date": "2016-04-07", "text": "Lightsaber", "minutes": None, "qty": 2, "price": 3600.00, "total": 7200.00},
        {"date": "2016-04-08", "text": "Sonic screwdriver", "minutes": None, "qty": 10, "price": 800.00, "total": 8000.00},
        {"date": "2016-04-12", "text": "Assembly", "minutes": 160, "qty": 1, "price": 53.33, "total": 266.67},
    ],
    "vat_percent": 19,
    "payment_note": "Please transfer the money onto following bank account due to 2024-03-20:",  # wraps when longer
}

# Page
PAD = 10                       # window padding: content runs from PAD to the right edge
BANNER_H = 85
PAPER = (0.98, 0.98, 0.99, 1)
INK = (0.08, 0.08, 0.1, 1)
RULE = (0.25, 0.25, 0.28, 1)
FRAME = (0.6, 0.6, 0.64, 1)    # outline of a panel
BANNER_FILL = (0.9, 0.91, 0.93, 1)
LOGO_BLUE = (0.2, 0.45, 0.8, 1)
TOTAL_FILL = (0.94, 0.94, 0.95, 1)
BANK_FILL = (0.93, 0.93, 0.94, 1)

# Text boxes: a line is LINE_BOX tall, its panels pad around it
LINE_BOX = 19
TITLE_SCALE = 2.2
TITLE_H = 38
META_PITCH = 23
META_PAD = 5
ADDR_PITCH = 21.6
ADDR_PAD = 4
COL_GAP = 33                   # from the centre of the page to the Biller column

# Items table: its top rule sits TABLE_TOP under the Items heading; the rest are offsets from that rule
TABLE_TOP = 46
TABLE_HEAD = 5.5               # header row text
TABLE_SUBHEAD = 28
TABLE_HEAD_RULE = 48
ROW_TOP = 49
ROW_H = 28.8
ROW_TEXT = 5
ROW_X0, ROW_X1 = 23, 686
NO_RIGHT, DATE_X, DESC_X = 35.0, 53.0, 143.5
DURATION, QTY, PRICE, TOTAL = (412.7, 446.6), (498.0, 531.4), (578.0, 606.7), (653.4, 682.1)  # (centre, right)

# Totals, under the table
TOTAL_GAP = 24
TOTAL_PITCH = 25.9
TOTAL_D_TOP = 73.6             # the total row's fill, from the first totals row
TOTAL_D_H = 26
TOTAL_LABEL_INSET = 98.3       # labels end this far left of the page's right edge
TOTAL_VALUE_INSET = 8.4

BANK = [("Owner:", "Gyro Gearloose"), ("IBAN:", "DE89370400440532013000")]
BANK_W = 368
BANK_PAD = 16
BANK_PITCH = 30.7

LETTERHEAD = "InvoiceMaker"
RECIPIENT = ["Scrooge McDuck", "Treasure Hunter", "Disneyland", "Duckburg 123456", "Killmotor Hill 1", "DL7654321"]
BILLER = ["Gyro Gearloose", "Inventor", "Disneyland", "Duckburg 123456", "Inventor Drive 23", "DL1234567"]
META = [("Invoice ID:", "2024-03-101172205"), ("Issuing Date:", "2024-03-10"), ("Delivery Date:", "2024-02-29")]


def width(text):
    return imgui.calc_text_size(text).x


class Sheet:
    """Paints on the window's draw list in window coordinates; text is placed with set_cursor_pos."""

    def __init__(self):
        self.dl = imgui.get_window_draw_list()
        self.ox, self.oy = imgui.get_window_position()

    def box(self, x0, y0, x1, y1, col):
        self.dl.add_rect_filled(self.ox + x0, self.oy + y0, self.ox + x1, self.oy + y1, col)

    def frame(self, x0, y0, x1, y1):
        self.dl.add_rect(self.ox + x0, self.oy + y0, self.ox + x1, self.oy + y1, FRAME)

    def rule(self, x0, x1, y):
        self.dl.add_line(self.ox + x0, self.oy + y, self.ox + x1, self.oy + y, RULE)

    def text(self, x, y, s):
        imgui.set_cursor_pos((x, y))
        imgui.text(s)

    def text_right(self, right, y, s):
        self.text(right - width(s), y, s)

    def text_centre(self, centre, y, s):
        self.text(centre - width(s) / 2, y, s)


def address(sheet, x, y, lines):
    """A panel sized from its lines, painted first, then the lines. Returns the panel's height."""
    panel_w = max(width(line) for line in lines) + 2 * ADDR_PAD
    panel_h = 2 * ADDR_PAD + (len(lines) - 1) * ADDR_PITCH + LINE_BOX
    sheet.frame(x - ADDR_PAD, y, x - ADDR_PAD + panel_w, y + panel_h)
    for i, line in enumerate(lines):
        sheet.text(x, y + ADDR_PAD + i * ADDR_PITCH, line)
    return panel_h


def money(value):
    return f"{value:.2f}"


def draw():
    imgui.push_style_color(imgui.COLOR_TEXT, *INK)
    imgui.push_style_color(imgui.COLOR_HEADER, 0, 0, 0, 0)
    imgui.push_style_color(imgui.COLOR_HEADER_HOVERED, 0, 0, 0, 0.05)
    imgui.push_style_color(imgui.COLOR_HEADER_ACTIVE, 0, 0, 0, 0.1)
    imgui.set_cursor_pos((PAD, PAD))
    sheet = Sheet()
    sheet.box(0, 0, SIZE[0], SIZE[1], PAPER)   # the window's own background is already drawn before draw() runs
    left = PAD
    right = PAD + imgui.get_content_region_available().x
    mid = (left + right) / 2
    col_right = mid + COL_GAP
    items = STATE["items"]

    # Letterhead
    y = PAD
    sheet.box(left, y, right, y + BANNER_H, BANNER_FILL)
    sheet.dl.add_rect_filled(sheet.ox + mid - 68, sheet.oy + y + 28, sheet.ox + mid - 52, sheet.oy + y + 44, LOGO_BLUE)
    sheet.dl.add_text(sheet.ox + mid - 44, sheet.oy + y + 30, LOGO_BLUE, LETTERHEAD)
    y += BANNER_H + 45

    # Title, bold in the original, scaled up here
    imgui.set_window_font_scale(TITLE_SCALE)
    sheet.text_centre(mid, y, "Invoice")
    imgui.set_window_font_scale(1.0)
    y += TITLE_H + 41

    # Invoice metadata, one centred panel
    meta_h = len(META) * META_PITCH + 4
    sheet.frame(mid - 127, y, mid + 127, y + meta_h)
    for i, (label, value) in enumerate(META):
        row = y + META_PAD + i * META_PITCH
        sheet.text_right(mid - 8, row, label)
        sheet.text(mid - 4, row, value)
    y += meta_h + 47

    # Recipient and Biller
    sheet.text(left, y, "Recipient")
    sheet.text(col_right, y, "Biller")
    y += LINE_BOX + 8
    h = address(sheet, left, y, RECIPIENT)
    address(sheet, col_right, y, BILLER)
    y += h + 59

    # Items heading, a collapsing header that shows or hides the table
    imgui.set_cursor_pos((left, y))
    imgui.set_next_item_open(STATE["items_open"])
    STATE["items_open"], _ = imgui.collapsing_header("Items", None)
    if STATE["items_open"]:
        y = items_table(sheet, y + TABLE_TOP, left, right, items)
    else:
        y += LINE_BOX
    y += TOTAL_GAP

    # Totals
    subtotal = sum(item["total"] for item in items)
    minutes = sum(item["minutes"] or 0 for item in items)
    vat = int(subtotal * STATE["vat_percent"]) / 100   # cents truncated, as the source does
    totals = [
        ("Total working time:", f"{minutes} min"),
        ("Subtotal:", f"{money(subtotal)} EUR"),
        (f"VAT of {STATE['vat_percent']} %:", f"{money(vat)} EUR"),
    ]
    label_right, value_right = right - TOTAL_LABEL_INSET, right - TOTAL_VALUE_INSET
    for i, (label, value) in enumerate(totals):
        row = y + i * TOTAL_PITCH
        label_x = label_right - width(label)
        sheet.frame(min(label_x, value_right - width(value)) - 4, row - 4, value_right + 4.4, row + LINE_BOX + 4)
        sheet.text_right(label_right, row, label)
        sheet.text_right(value_right, row, value)
    d_top = y + TOTAL_D_TOP
    sheet.box(mid + 100, d_top, right, d_top + TOTAL_D_H, TOTAL_FILL)
    sheet.rule(mid + 100, right, d_top)
    sheet.rule(mid + 100, right, d_top + TOTAL_D_H)
    sheet.text_right(label_right, d_top + 4, "Total:")
    sheet.text_right(value_right, d_top + 4, f"{money(subtotal + vat)} EUR")
    y = d_top + TOTAL_D_H + 33

    # Payment note and bank box
    imgui.set_cursor_pos((left, y))
    imgui.text_wrapped(STATE["payment_note"])
    y += imgui.calc_text_size(STATE["payment_note"], False, right - left).y + 32
    bank_h = 2 * BANK_PAD + BANK_PITCH + LINE_BOX
    sheet.box(mid - BANK_W / 2, y, mid + BANK_W / 2, y + bank_h, BANK_FILL)
    sheet.rule(mid - BANK_W / 2, mid + BANK_W / 2, y)
    sheet.rule(mid - BANK_W / 2, mid + BANK_W / 2, y + bank_h)
    for i, (label, value) in enumerate(BANK):
        row = y + BANK_PAD + i * BANK_PITCH
        sheet.text_right(mid - 60, row, label)
        sheet.text(mid - 41, row, value)
    y += bank_h + 33

    sheet.text(left, y, "Thank you for your business!")
    imgui.pop_style_color()
    imgui.pop_style_color()
    imgui.pop_style_color()
    imgui.pop_style_color()


def items_table(sheet, top, left, right, items):
    """Rules, header, one outlined row per item. Returns the y under the table."""
    sheet.rule(left, right, top)
    head = top + TABLE_HEAD
    sheet.text_right(NO_RIGHT, head, "No.")
    sheet.text(DATE_X, head, "Date")
    sheet.text(DESC_X, head, "Description")
    for (centre, _), title in ((DURATION, "Duration"), (QTY, "Quantity"), (PRICE, "Price"), (TOTAL, "Total")):
        sheet.text_centre(centre, head, title)
    sub = top + TABLE_SUBHEAD
    sheet.text_centre(DURATION[0], sub, "( min )")
    sheet.text_centre(PRICE[0], sub, "( EUR )")
    sheet.text_centre(TOTAL[0], sub, "( EUR )")
    sheet.rule(left, right, top + TABLE_HEAD_RULE)
    y = top + ROW_TOP
    for i, item in enumerate(items):
        row = y + i * ROW_H
        sheet.frame(ROW_X0, row, ROW_X1, row + ROW_H - 0.8)
        text = row + ROW_TEXT
        sheet.text_right(NO_RIGHT, text, str(i + 1))
        sheet.text(DATE_X, text, item["date"])
        sheet.text(DESC_X, text, item["text"])
        if item["minutes"] is not None:
            sheet.text_right(DURATION[1], text, str(item["minutes"]))
        sheet.text_right(QTY[1], text, str(item["qty"]))
        sheet.text_right(PRICE[1], text, money(item["price"]))
        sheet.text_right(TOTAL[1], text, money(item["total"]))
    bottom = y + len(items) * ROW_H
    sheet.rule(left, right, bottom)
    return bottom
