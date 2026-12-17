import meltygui_imgui as imgui

TITLE = "Facture 5540 / 1235"
SIZE = (913, 1240)

STATE = {
    "width": 913,           # the main region, a child window of this size
    "height": 1240,
    "show_vat": True,       # the TVA rows under the totals
    "service_date": "Date de prestation = Date de facturation",
    "lines": [              # designation, unit, quantity, unit price, total
        ["Analyse", "heure", "2.5", "180.00", "450.00"],
        ["Frais de déplacement", "pce", "1", "67.50", "67.50"],
        ["rondelles de 4", "pce", "12", "5.00", "60.00"],
    ],
}

# Layout levers, in pixels from the region's top left (right edges count from the region's right edge).
MARGIN_L = 86.5         # left edge of the logo, the table and its rules
MARGIN_R = 67.5         # table right edge
RULE_PAST = 52.2        # the table rules run this far short of the region's right edge
TEXT_L = 90.8           # text inside the left margin
RIGHT_COL = 490.5       # the address and invoice column
LINE = 15.9             # pitch of the address lines
HEAD_GAP = 18.9         # table header below the invoice meta line
ROW = 22.3              # table row pitch
CELL = 25.5             # table cell height
COL_W = [59.6, 51.0, 82.9, 57.4, 82.9]  # Unité to Total; the Désignation column takes the rest
NAME_MIN = 160.0
CELL_PAD = 4.3
TOTAL_INSET = 73.8      # amounts end this far short of the region's right edge
VAT_VALUE_R = 584.0
BOTTOM_PAD = 10.0       # the slip's margin from the region's sides and bottom
SLIP_MIN = 60.0

PINK = (0.86, 0.31, 0.55, 1.0)
ORANGE = (0.95, 0.6, 0.2, 1.0)
GREEN = (0.35, 0.72, 0.45, 1.0)
GREY = (0.55, 0.55, 0.55, 1.0)

SENDER = ["TechnoPME SA", "Rue Exemple 32", "1400 Yverdon-les-Bains", "Tél : +41 00 000 00 00",
          "Fax : +41 00 000 00 01", "info@example.ch", "CHE-123.456.789 TVA"]
RECIPIENT_LINE = "TechnoPME SA | Rue Exemple 32 | 1400 Yverdon-les-Bains"
PAYEE = ["TIMBO Sàrl", "Av. de l'Exemple 28", "1800 Vevey"]
HEADS = ["Désignation", "Unité", "Nombre", "Prix HT", None, "Total"]
ALIGNS = ["left", "left", "right", "right", None, "right"]     # per column, for the values
HEAD_ALIGNS = ["left", "left", "left", "right", None, "center"]
VALUE_COLS = [0, 1, 2, 3, 5]                                    # a row's fields in table columns


def money(cents):
    return f"{cents / 100:.2f}"


def page():
    width, height = imgui.get_content_region_available()
    ox, oy = imgui.get_cursor_screen_pos()
    dl = imgui.get_window_draw_list()

    def box(x0, y0, x1, y1, col):
        dl.add_rect(ox + x0, oy + y0, ox + x1, oy + y1, col)

    def rule(x0, y, x1, col):
        dl.add_line(ox + x0, oy + y, ox + x1, oy + y, col)

    def put(s, x, y, align="left", scale=1.0):
        imgui.set_window_font_scale(scale)
        w = imgui.calc_text_size(s).x
        imgui.set_cursor_pos((x - {"left": 0, "right": w, "center": w / 2}[align], y))
        imgui.text(s)
        imgui.set_window_font_scale(1.0)
        return w

    right = width - MARGIN_R
    center = (MARGIN_L + width - RULE_PAST) / 2

    # Letterhead: logo box, rule, sender and recipient blocks.
    box(MARGIN_L, 10, width - 61.1, 95, ORANGE)
    rule(MARGIN_L, 91.5, width - 66.0, PINK)
    for i, s in enumerate(SENDER):
        put(s, TEXT_L, 101.1 + LINE * i)
    w = put(RECIPIENT_LINE, RIGHT_COL, 158.2, scale=0.85)
    rule(RIGHT_COL, 172.0, RIGHT_COL + w + 8, GREY)
    for i, s in enumerate(PAYEE):
        put(s, RIGHT_COL, 179.7 + LINE * i)

    # Invoice title, date, and the service line, which wraps in its column.
    put("Facture N° 5540 / 1235", TEXT_L, 334.4, scale=1.3)
    put("Yverdon-les-Bains, le 10 décembre 2019", RIGHT_COL, 339.2)
    meta_top, wrap = 364.7, RIGHT_COL - TEXT_L - 12
    imgui.set_cursor_pos((TEXT_L, meta_top))
    imgui.push_text_wrap_pos(ox + TEXT_L + wrap)
    imgui.text_wrapped(STATE["service_date"])
    imgui.pop_text_wrap_pos()
    meta_h = imgui.calc_text_size(STATE["service_date"], wrap_width=wrap).y
    rule(44.7, 368.0, 57.1, PINK)

    # Line items: the first column takes the spare width, the others keep their size.
    edges = [MARGIN_L, MARGIN_L + max(NAME_MIN, right - MARGIN_L - sum(COL_W))]
    for w in COL_W:
        edges.append(edges[-1] + w)

    def anchor(col, align):
        a, b = edges[col], edges[col + 1]
        return {"left": (a + CELL_PAD, "left"), "right": (b - CELL_PAD, "right"),
                "center": ((a + b) / 2, "center")}[align]

    head_top = meta_top + meta_h + HEAD_GAP
    for col, head in enumerate(HEADS):
        if head:
            x, align = anchor(col, HEAD_ALIGNS[col])
            put(head, x, head_top, align)
    rule(MARGIN_L, head_top + 18.0, width - RULE_PAST, PINK)

    lines = STATE["lines"]
    top = head_top + 19.5
    for i, fields in enumerate(lines):
        y = top + ROW * i
        for col in range(6):
            box(edges[col], y, edges[col + 1], y + CELL, GREEN)
        for col, text in zip(VALUE_COLS, fields):
            x, align = anchor(col, ALIGNS[col])
            put(text, x, y + 6, align)
    table_end = top + ROW * len(lines) + 3.2 if lines else top

    # Totals, computed from the lines in cents; the amount is rounded to 5 cents.
    ht = sum(round(float(fields[4]) * 100) for fields in lines)
    tva = round(ht * 0.077)
    total = ht + tva
    rounded = round(total / 5) * 5
    tot_y = table_end + 93.2
    put("Total HT", 148.3, tot_y)
    put(money(ht), 252.8, tot_y)
    put("Total facturé CHF", 639.3, tot_y)
    put(money(rounded), width - TOTAL_INSET, tot_y, "right")
    if STATE["show_vat"]:
        put("TVA 7.7 %", RIGHT_COL, tot_y, "right")
        put(money(tva), VAT_VALUE_R, tot_y, "right")
        rule(515.1, tot_y + 15, VAT_VALUE_R, GREY)
        put("TVA totale", RIGHT_COL, tot_y + 32, "right")
        put(money(tva), VAT_VALUE_R, tot_y + 32, "right")
        put("Arrondi", RIGHT_COL, tot_y + 48, "right")
        put(money(rounded - total), VAT_VALUE_R, tot_y + 48, "right")
        below = 96.8
    else:
        below = 33.0

    # Thanks, payment terms, pink rule, footer, then the payment slip stretched to the bottom.
    y = tot_y + below
    put("Avec nos remerciements.", 538.5, y, "right")
    put("Paiement net à 30 jours", width - TOTAL_INSET, y, "right")
    put("Paiement à l'aide du bulletin joint exclusivement.", center, y + 21.2, "center")
    rule_y = y + 45.6
    rule(MARGIN_L, rule_y, width - RULE_PAST, PINK)
    footer_y = rule_y + 5.1
    put("TechnoPME SA", center, footer_y, "center", scale=0.85)
    slip_top = footer_y + 36.8
    slip_bottom = max(slip_top + SLIP_MIN, height - BOTTOM_PAD)
    box(BOTTOM_PAD, slip_top, width - BOTTOM_PAD, slip_bottom, ORANGE)
    imgui.set_cursor_pos((0, slip_bottom))
    imgui.dummy(0, 0)


def draw():
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    with imgui.begin_child("page", STATE["width"], STATE["height"], False):
        page()
    imgui.pop_style_var()
