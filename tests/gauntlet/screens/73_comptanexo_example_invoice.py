import meltygui_imgui as imgui

TITLE = "Facture INV-2026-001"
SIZE = (913, 1217)

STATE = {
    "notice": 1.0,      # the "not to pay" band under the letterhead: 0 closed, 1 open
    "client": 1.0,      # the customer's address block: 0 closed, 1 open
    "lines": [          # one row per line item; totals are worked out from these
        {"desc": "Création de site vitrine", "qty": 1, "price": 2000.00, "vat": 8.1},
        {"desc": "Séance photo produits", "qty": 1, "price": 266.42, "vat": 8.1},
    ],
    "terms": "Conditions : Payable à 30 jours. Exemple fictif - ne pas payer.",
    "slip": 1.0,        # the payment slip at the foot of the page: 0 closed, 1 open
}

PAGE_W, PAGE_H = SIZE
LEFT, RIGHT = 85.0, 827.5
CENTRE = (LEFT + RIGHT) / 2

INK = (0.12, 0.12, 0.14, 1.0)
MUTED = (0.45, 0.46, 0.50, 1.0)
RULE = (0.74, 0.75, 0.78, 1.0)
PAPER = (0.985, 0.985, 0.99, 1.0)
ALERT = (1.0, 0.93, 0.93, 1.0)
ALERT_INK = (0.80, 0.12, 0.12, 1.0)
GREEN = (0.35, 0.62, 0.40, 1.0)
CUT = (0.85, 0.35, 0.60, 1.0)
WHITE = (1.0, 1.0, 1.0, 1.0)

# Each section sits at its nominal top; a section takes its fraction of the height and what is below moves up.
HEAD_H = 127
NOTICE_TOP, NOTICE_H, NOTICE_GAP = 127, 28, 6
CLIENT_TOP, CLIENT_H, CLIENT_GAP = 161, 96, 54
LINES_TOP, LINES_FIRST, LINES_ROW = 311, 33.7, 24
TOTALS_TOP, TOTALS_H, TOTALS_GAP = 408, 81, 15.3
TERMS_TOP, TERMS_GAP, TERMS_PAD = 506.7, 17.7, 4
SLIP_TOP, SLIP_H, SLIP_GAP = 760, PAGE_H - 760, 236.3
COL_QTY, COL_PRICE, COL_VAT = 520, 625, 715
HEAD_SCALE, TOTAL_SCALE = 1.8, 1.2


def fraction(value):
    return min(1.0, max(0.0, float(value)))


def money(cents, sep="'"):
    return f"{cents // 100:,}".replace(",", sep) + f".{cents % 100:02d}"


def put(o, x, y, text, color=INK, at="l", scale=1.0):
    """Text at x, y inside section origin o. at: l, r (right edge) or c (centre)."""
    imgui.set_window_font_scale(scale)
    width = imgui.calc_text_size(text).x
    x -= {"l": 0.0, "r": width, "c": width / 2}[at]
    imgui.set_cursor_screen_pos((o[0] + x, o[1] + y))
    imgui.text_colored(text, *color)
    imgui.set_window_font_scale(1.0)


def box(dl, o, x0, y0, x1, y1, col):
    dl.add_rect_filled(o[0] + x0, o[1] + y0, o[0] + x1, o[1] + y1, col)


def reveal(dl, ox, top, shown):
    """Clip what follows to the part of a section that is open."""
    dl.push_clip_rect(ox, top, ox + PAGE_W, top + shown, True)


def draw():
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    imgui.push_style_color(imgui.COLOR_TEXT, *INK)
    ox, oy = imgui.get_cursor_screen_pos()
    dl = imgui.get_window_draw_list()
    dl.add_rect_filled(ox, oy, ox + PAGE_W, oy + PAGE_H, PAPER)
    cur = 0.0
    page = (ox, oy)

    # Letterhead: supplier on the left, document title and dates on the right.
    put(page, LEFT, 11, "Atelier Léman Sàrl", scale=HEAD_SCALE)
    put(page, RIGHT, 11, "FACTURE", at="r", scale=HEAD_SCALE)
    for y, text in ((50.7, "Rue du Lac 12"), (66.3, "1820 Montreux"),
                    (81.9, "IDE : CHE-123.456.789"), (97.5, "TVA : CHE-123.456.789 TVA")):
        put(page, LEFT, y, text, MUTED)
    put(page, RIGHT, 47.7, "N° INV-2026-001", at="r")
    for y, text in ((63.3, "Date : 03.04.2026"), (78.9, "Échéance : 03.05.2026"), (94.5, "Devise : CHF")):
        put(page, RIGHT, y, text, MUTED, at="r")
    cur = HEAD_H

    # Notice band: red text on a pale strip, with a green rule above it.
    shown = NOTICE_H * fraction(STATE["notice"])
    s = (ox, oy + cur - NOTICE_TOP)
    reveal(dl, ox, oy + cur, shown)
    box(dl, s, LEFT, 127.5, RIGHT, 154.5, ALERT)
    dl.add_line(s[0] + 84, s[1] + 133.5, s[0] + 828.5, s[1] + 133.5, GREEN, 2)
    put(s, CENTRE, 135, "Exemple fictif - ne pas payer", ALERT_INK, at="c")
    dl.pop_clip_rect()
    cur += shown + NOTICE_GAP

    # Customer block.
    shown = CLIENT_H * fraction(STATE["client"])
    s = (ox, oy + cur - CLIENT_TOP)
    reveal(dl, ox, oy + cur, shown)
    put(s, LEFT, 165, "FACTURE A", MUTED)
    put(s, LEFT, 181.7, "Montreux Design SA", scale=TOTAL_SCALE)
    put(s, LEFT, 203.7, "Avenue des Alpes 3")
    put(s, LEFT, 219.3, "1820 Montreux")
    put(s, LEFT, 234.9, "CH")
    dl.pop_clip_rect()
    cur += shown + CLIENT_GAP

    # Line items: a header row, then one row per entry in STATE["lines"].
    s = (ox, oy + cur - LINES_TOP)
    lines = STATE["lines"]
    put(s, LEFT, 315, "DESCRIPTION", MUTED)
    put(s, COL_QTY, 315, "QTE", MUTED, at="r")
    put(s, COL_PRICE, 315, "PRIX HT", MUTED, at="r")
    put(s, COL_VAT, 315, "TVA", MUTED, at="r")
    put(s, RIGHT, 315, "TOTAL HT", MUTED, at="r")
    dl.add_line(s[0] + 84, s[1] + 336.4, s[0] + 828.6, s[1] + 336.4, RULE)
    net = vat = 0
    for i, row in enumerate(lines):
        y = 344.7 + LINES_ROW * i
        cents = round(row["qty"] * row["price"] * 100)
        line_vat = round(cents * row["vat"] / 100)
        net += cents
        vat += line_vat
        put(s, LEFT, y, row["desc"])
        put(s, COL_QTY, y, str(row["qty"]), at="r")
        put(s, COL_PRICE, y, money(round(row["price"] * 100)), at="r")
        put(s, COL_VAT, y, f"{row['vat']}%", at="r")
        put(s, RIGHT, y, money(cents), at="r")
    cur += LINES_FIRST + LINES_ROW * len(lines) + TOTALS_GAP

    # Totals, right aligned under the table.
    s = (ox, oy + cur - TOTALS_TOP)
    dl.add_line(s[0] + 533.9, s[1] + 408.4, s[0] + 828.6, s[1] + 408.4, RULE)
    put(s, COL_VAT, 419.7, "Sous-total HT", MUTED, at="r")
    put(s, RIGHT, 419.7, money(net) + " CHF", at="r")
    put(s, COL_VAT, 442.2, "TVA", MUTED, at="r")
    put(s, RIGHT, 442.2, money(vat) + " CHF", at="r")
    put(s, COL_VAT, 463.7, "Total TTC", at="r", scale=TOTAL_SCALE)
    put(s, RIGHT, 463.7, money(net + vat) + " CHF", at="r", scale=TOTAL_SCALE)
    cur += TOTALS_H + TERMS_GAP

    # Conditions: wraps inside the page width, and pushes the slip down as it grows.
    s = (ox, oy + cur - TERMS_TOP)
    imgui.set_cursor_screen_pos((s[0] + LEFT, s[1] + TERMS_TOP))
    imgui.push_text_wrap_pos(s[0] + RIGHT)
    imgui.push_style_color(imgui.COLOR_TEXT, *MUTED)
    imgui.text_wrapped(STATE["terms"])
    imgui.pop_style_color()
    imgui.pop_text_wrap_pos()
    terms_h = imgui.calc_text_size(STATE["terms"], wrap_width=RIGHT - LEFT).y + TERMS_PAD
    cur = TERMS_TOP + terms_h + SLIP_GAP

    # Payment slip, cut off from the invoice by a rule and a vertical guide.
    shown = SLIP_H * fraction(STATE["slip"])
    s = (ox, oy + cur - SLIP_TOP)
    reveal(dl, ox, oy + cur, shown)
    dl.add_line(s[0] + 10, s[1] + 760.3, s[0] + 903, s[1] + 760.3, CUT)
    dl.add_line(s[0] + 273.6, s[1] + 760, s[0] + 273.6, s[1] + 1207, CUT)

    put(s, 31.3, 776.3, "Récépissé", scale=1.6)
    put(s, 31.3, 808.7, "Compte / Payable à", MUTED, scale=0.8)
    put(s, 31.3, 819.8, "CH00 0000 0000 0000 0000 0")
    put(s, 31.3, 833.0, "Atelier Léman Sàrl")
    put(s, 31.3, 846.1, "Rue du Lac 12")
    put(s, 31.3, 859.2, "1820 Montreux")
    put(s, 31.3, 889.0, "Payable par", MUTED, scale=0.8)
    put(s, 31.3, 900.1, "Montreux Design SA")
    put(s, 31.3, 913.3, "Avenue des Alpes 3")
    put(s, 31.3, 926.4, "1820 Montreux")
    put(s, 31.3, 1046.8, "Monnaie", MUTED)
    put(s, 31.3, 1058.5, "CHF")
    put(s, 124.8, 1046.8, "Montant", MUTED)
    put(s, 124.8, 1058.5, money(net + vat, sep=" "))
    put(s, 190.2, 1106.4, "Point de dépôt", MUTED, scale=0.8)

    put(s, 294.9, 776.3, "Section paiement", scale=1.6)
    box(dl, s, 377.8, 916.1, 407.6, 945.8, WHITE)
    dl.add_rect(s[0] + 377.8, s[1] + 916.1, s[0] + 407.6, s[1] + 945.8, GREEN, 0, 0, 1)
    box(dl, s, 390.2, 922.7, 395.2, 939.2, GREEN)
    box(dl, s, 384.4, 928.5, 400.9, 933.4, GREEN)
    put(s, 294.9, 1045.8, "Monnaie", MUTED)
    put(s, 294.9, 1061.7, "CHF")
    put(s, 388.4, 1045.8, "Montant", MUTED)
    put(s, 388.4, 1061.7, money(net + vat, sep=" "))

    right = 511.7
    for y, text, color in ((777.9, "Compte / Payable à", MUTED), (792.6, "CH00 0000 0000 0000 0000 0", INK),
                           (808.8, "Atelier Léman Sàrl", INK), (825.0, "Rue du Lac 12", INK),
                           (841.2, "1820 Montreux", INK), (874.2, "Informations supplémentaires", MUTED),
                           (888.8, "Facture INV-2026-001", INK), (921.8, "Payable par", MUTED),
                           (936.4, "Montreux Design SA", INK), (952.6, "Avenue des Alpes 3", INK),
                           (968.8, "1820 Montreux", INK)):
        put(s, right, y, text, color)
    dl.pop_clip_rect()
    cur += shown

    imgui.set_cursor_screen_pos((ox, oy + cur))
    imgui.dummy(1, 0)
    imgui.pop_style_color()
    imgui.pop_style_var()
