import meltygui_imgui as imgui

TITLE = "Rechnung RE-2026-0830"
SIZE = (912, 1283)

# Sizes and colours, as named values
BODY = 1.0                  # body text scale
LABEL = 0.9                # small caps labels
NAME = 1.2                 # party names
BIG = 2.3                   # invoice number
TOTAL = 1.4                 # amount due
NOTE_SCALE = 0.8            # VAT note under the category
NOTE_W = 72                 # VAT note width
NOTE_PITCH = 15
ROW_H = 50                  # one line item
ROW_TOP = 538
HEAD_GAP = 32               # table end to the next section heading
SUM_TOPS = [28.5, 63.5, 98.5]  # summary rows, offsets from the section heading
SUM_DUE = 138.5               # the amount due row, taller
SUM_H = 27
CARD_ROUND = 6
PAY_BODY_BOTTOM = 111       # payment card bottom, offset from its heading, open and closed
PAY_HEAD_BOTTOM = 30

PAGE = (0.985, 0.985, 0.99, 1)
INK = (0.12, 0.12, 0.14, 1)
MUTED = (0.42, 0.44, 0.50, 1)
BOX = (0.66, 0.67, 0.72, 1)
RULE = (0.92, 0.36, 0.62, 1)

STATE = {
    "items": [
        {"name": "IT-Beratung", "detail": "Remote-Workshop E-Rechnungs-Workflow",
         "qty": 10, "unit": "HUR", "price": 120.0, "vat": 0},
    ],
    "payment_open": True,
    "vat_note": "Steuerschuld des Leistungsempfängers, VATEX-EU-AE",
}


def de(value):
    """German number format: 1200.0 -> 1.200,00"""
    return f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def put(x, y, text, color=None, scale=BODY, align="left"):
    """Text at window coordinates, with an optional scale and right or centre alignment."""
    imgui.set_window_font_scale(scale)
    width = imgui.calc_text_size(text).x
    if align == "right":
        x -= width
    elif align == "center":
        x -= width / 2
    imgui.set_cursor_pos((x, y))
    if color:
        imgui.text_colored(text, *color)
    else:
        imgui.text(text)
    imgui.set_window_font_scale(1.0)


def rule(x0, x1, y):
    ox, oy = imgui.get_window_position()
    imgui.get_window_draw_list().add_line(ox + x0, oy + y, ox + x1, oy + y, RULE, 1.5)


def box(x0, y0, x1, y1):
    ox, oy = imgui.get_window_position()
    imgui.get_window_draw_list().add_rect(ox + x0, oy + y0, ox + x1, oy + y1, BOX)


def paint_page():
    ox, oy = imgui.get_window_position()
    imgui.get_window_draw_list().add_rect_filled(ox, oy, ox + SIZE[0], oy + SIZE[1], PAGE)


def card(x0, y0, x1, y1):
    """A white card with a grey edge, painted before its text."""
    ox, oy = imgui.get_window_position()
    dl = imgui.get_window_draw_list()
    dl.add_rect_filled(ox + x0, oy + y0, ox + x1, oy + y1, (1, 1, 1, 1), CARD_ROUND)
    dl.add_rect(ox + x0, oy + y0, ox + x1, oy + y1, BOX, CARD_ROUND)


def header():
    put(70, 70.5, "RECHNUNG", MUTED, LABEL)
    box(66, 67, 272, 133)
    put(70, 93, "RE-2026-0830", None, BIG)
    put(842.5, 70.5, "RECHNUNGSDATUM  30.06.2026", None, BODY, "right")
    put(842.5, 90, "FÄLLIGKEITSDATUM  30.07.2026", None, BODY, "right")
    rule(69, 843, 153)
    put(70, 171, "Lieferdatum: 26.06.2026")


def parties():
    put(88, 229.6, "VERKÄUFER", MUTED, LABEL)
    put(483.7, 229.6, "KÄUFER", MUTED, LABEL)
    put(88, 253.4, "Muster & Soehne GmbH", None, NAME)
    put(483.2, 253.4, "Exemple Conseil SARL", None, NAME)

    box(84, 275, 179, 336)
    for i, line in enumerate(["Lindenallee 12", "10115 Berlin", "DE"]):
        put(88, 278.6 + i * 18.3, line)
    box(479, 275, 604, 336)
    for i, line in enumerate(["12 rue de l'Exemple", "75001 Paris", "FR"]):
        put(483.2, 278.6 + i * 18.3, line)

    put(88, 342.3, "St.-Nr.: DE123456789")
    put(483.2, 342.3, "St.-Nr.: FR12345678901")

    box(84, 361, 349, 420)
    for y, line in zip((365.7, 383, 400.2), ("Ansprechpartner: Petra Muster",
                                             "Tel: +49 30 0000 000",
                                             "E-Mail: buchhaltung@muster-soehne.example")):
        put(88, y, line)


def positions(items):
    """Table header, one row per line item. Returns the y where the table ends."""
    put(70.5, 470.6, "RECHNUNGSPOSITIONEN", MUTED, LABEL)
    box(66, 501, 838, 525)
    for x, text, align in ((70, "#", "left"), (103, "Position", "left"), (511.3, "Menge", "right"),
                           (628.5, "Einzelpreis", "right"), (709, "USt. %", "right"),
                           (833.5, "Netto", "right")):
        put(x, 505.6, text, MUTED, LABEL, align)
    rule(69, 843, 530.8)

    rows_end = ROW_TOP + max(len(items), 1) * ROW_H
    if not items:
        put(103, ROW_TOP + 4.3, "Keine Positionen", MUTED)
    for i, item in enumerate(items):
        y = ROW_TOP + i * ROW_H
        net = item["qty"] * item["price"]
        put(70, y + 4.3, str(i + 1))
        put(103, y + 4.3, item["name"])
        put(103, y + 22.8, item["detail"], MUTED, 0.8)
        put(511.3, y + 4.3, f"{item['qty']:g} {item['unit']}", None, BODY, "right")
        put(628.5, y + 4.3, de(item["price"]), None, BODY, "right")
        put(709, y + 4.3, f"{item['vat']}%", None, BODY, "right")
        put(833.5, y + 4.3, de(net), None, BODY, "right")
    rule(69, 843, rows_end - 0.7)
    return rows_end


def totals(items):
    """Returns (net, vat, gross) for the summary rows."""
    net = sum(item["qty"] * item["price"] for item in items)
    vat = sum(item["qty"] * item["price"] * item["vat"] / 100 for item in items)
    return net, vat, net + vat


def tax_and_summary(items, top):
    """Tax breakdown on the left, totals on the right. Returns the y where the note panel ends."""
    put(70, top, "UST.-AUFSCHLÜSSELUNG", MUTED, LABEL)
    put(503.2, top, "SUMMEN", MUTED, LABEL)

    head = top + 31
    box(66, head, 456, head + 29)
    for x, text, align in ((70, "Kategorie", "left"), (174, "Satz", "left"),
                           (341, "Bemessungsgrundlage", "right"), (451.7, "Steuerbetrag", "right")):
        put(x, head + 4.4, text, MUTED, LABEL, align)
    rule(69, 461, head + 28.6)

    net, vat, gross = totals(items)
    row = top + 72
    put(70, row, "AE")
    put(178, row, "0%")
    put(341, row, de(net), None, BODY, "right")
    put(451.7, row, de(vat), None, BODY, "right")
    note_w = NOTE_W
    imgui.set_window_font_scale(NOTE_SCALE)
    note_lines = round(imgui.calc_text_size(STATE["vat_note"], wrap_width=note_w).y / imgui.calc_text_size("Ag").y)
    imgui.set_window_font_scale(1.0)
    note_end = row + 19 + max(note_lines, 1) * NOTE_PITCH
    box(66, row - 4, 142, note_end - 2)
    box(174, row - 4, 456, row + 22)
    imgui.set_window_font_scale(NOTE_SCALE)
    ox, oy = imgui.get_window_position()
    imgui.push_text_wrap_pos(ox + 70 + note_w)
    imgui.set_cursor_pos((70, row + 19))
    imgui.text_colored(STATE["vat_note"], *MUTED)
    imgui.pop_text_wrap_pos()
    imgui.set_window_font_scale(1.0)

    summary = [("Nettosumme", de(net)), ("USt. gesamt", de(vat) + " EUR"), ("Bruttosumme", de(gross) + " EUR")]
    for (label, value), dy in zip(summary, SUM_TOPS):
        y = top + dy
        box(498, y, 846, y + SUM_H)
        put(502.7, y + 5, label)
        put(842.5, y + 5, value, None, BODY, "right")
        rule(502.4, 843, y + SUM_H + 3.8)
    due = top + SUM_DUE
    box(498, due, 846, due + 31)
    put(502.7, due + 5, "Zahlbetrag")
    put(842.5, due + 3, de(gross) + " EUR", None, TOTAL, "right")
    rule(69, 461, note_end + 10)
    return note_end + 10


def payment(top):
    """Payment card. Its text sits in channel 1 so the card can be painted behind it once its height is known."""
    dl = imgui.get_window_draw_list()
    dl.channels_split(2)
    dl.channels_set_current(1)
    imgui.set_window_font_scale(LABEL)
    imgui.set_cursor_pos((72, top))
    imgui.set_next_item_open(STATE["payment_open"])
    opened = imgui.tree_node("ZAHLUNG")
    imgui.set_window_font_scale(1.0)
    STATE["payment_open"] = opened
    bottom = top + PAY_BODY_BOTTOM if opened else top + PAY_HEAD_BOTTOM
    if opened:
        box(84, top + 22, 285, top + 65)
        put(88, top + 26, "Zahlungsart: SEPA-Überweisung")
        put(471.2, top + 26, "IBAN: DE00000000000000000000")
        put(88, top + 45, "BIC: XXXXDEXXXXX")
        put(88, top + 69, "Zahlungsbedingungen: Zahlbar innerhalb von 30 Tagen ohne Abzug.")
        imgui.tree_pop()
    dl.channels_set_current(0)
    card(61, top - 11, 848, bottom)
    dl.channels_merge()


def draw():
    paint_page()
    imgui.push_style_color(imgui.COLOR_TEXT, *INK)
    card(61, 205, 445, 431)
    card(464, 205, 848, 431)
    header()
    parties()
    rows_end = positions(STATE["items"])
    tax_top = rows_end + HEAD_GAP
    note_end = tax_and_summary(STATE["items"], tax_top)
    payment(note_end + 52)
    put(456, SIZE[1] - 86, "Erstellt von InvoiceXML - 1 / 1", MUTED, LABEL, "center")
    imgui.pop_style_color()
