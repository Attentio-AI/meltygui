"""Invoice page: letterhead, client and meta fields, line items with totals, payment slip."""
from contextlib import contextmanager

import meltygui_imgui as imgui

TITLE = "Facture 2026-214"
SIZE = (912, 1283)

MARGIN = 69             # text column starts here, and ends at MARGIN + TABLE_W
TOP = 57                # first line from the top of the page (the window's own padding is 8)
WINDOW_PAD = 8
TABLE_W = 774
LOGO_SCALE = 2.3        # the "Facture." word
HEAD_SCALE = 1.25       # section headings
LABEL_SCALE = 0.78      # field labels and column titles
COL_TEXT = (0.08, 0.08, 0.10, 1)
COL_GREY = (0.42, 0.42, 0.46, 1)
COL_RULE = (0.10, 0.10, 0.12, 1)
COL_FRAME = (0.55, 0.55, 0.60, 1)
COL_PAGE = (1, 1, 1, 1)
COL_HEAD_BG = (0.94, 0.94, 0.95, 1)

# Line-item columns: position, designation (takes the rest), quantity, unit, price, amount.
ITEM_COLS = (42.8, None, 76.4, 68.7, 88.9, 106.8)
ITEM_HEADS = ("POS.", "DÉSIGNATION", "QUANTITÉ", "UNITÉ", "PRIX CHF", "MONTANT CHF")
ITEM_RIGHT = (2, 4, 5)  # numeric columns, right aligned

STATE = {
    "show_slip": True,      # the detachable payment slip at the foot of the page
    "gap": 4,               # space between lines of text (item spacing y)
    "cell_pad": 9.5,        # vertical padding of the line-item rows
    "objet": "Chemin Exemple 21, Yverdon-les-Bains",
    "lines": [
        ["1", "Taille de haie de thuyas, des deux côtés, évacuation facturée séparement", "9.5", "h", "78.00", "741.00"],
        ["2", "Scarifier et regarnir le gazon", "180", "m²", "1.60", "288.00"],
        ["3", "Évacuation des déchets verts, compostière", "2.4", "m³", "45.00", "108.00"],
        ["4", "Semences de gazon, sport et jeu", "4", "kg", "14.50", "58.00"],
        ["5", "Déplacement, forfait", "1", "forfait", "35.00", "35.00"],
    ],
}

# Text kinds: font scale and colour.
KINDS = {
    "label": (LABEL_SCALE, COL_GREY),
    "note": (1.0, COL_GREY),
    "text": (1.0, COL_TEXT),
    "head": (HEAD_SCALE, COL_TEXT),
    "big": (1.5, COL_TEXT),
}


PALETTE = {
    imgui.COLOR_TEXT: COL_TEXT,
    imgui.COLOR_SEPARATOR: COL_FRAME,
    imgui.COLOR_TABLE_HEADER_BACKGROUND: COL_HEAD_BG,
    imgui.COLOR_TABLE_BORDER_LIGHT: COL_FRAME,
    imgui.COLOR_TABLE_BORDER_STRONG: COL_FRAME,
}


@contextmanager
def style(var, value):
    imgui.push_style_var(var, value)
    try:
        yield
    finally:
        imgui.pop_style_var()


def say(text, color=COL_TEXT, scale=1.0, wrap=False):
    imgui.set_window_font_scale(scale)
    imgui.push_style_color(imgui.COLOR_TEXT, *color)
    (imgui.text_wrapped if wrap else imgui.text)(text)
    imgui.pop_style_color()
    imgui.set_window_font_scale(1.0)


def aligned(text, where, color=COL_TEXT, scale=1.0):
    """Places text across the free width: where 0 is left, 0.5 centred, 1 right."""
    imgui.set_window_font_scale(scale)
    room = (imgui.get_content_region_available().x - imgui.calc_text_size(text).x) * where
    imgui.set_window_font_scale(1.0)
    imgui.indent(room)
    say(text, color, scale)
    imgui.unindent(room)


def stack(rows, gap):
    """Lines of (kind, text, extra): extra is the space added below that line."""
    for kind, text, *extra in rows:
        scale, color = KINDS[kind]
        with style(imgui.STYLE_ITEM_SPACING, (8, gap + (extra[0] if extra else 0))):
            say(text, color, scale)


def money(value):
    return f"{value:,.2f}".replace(",", "'")


def totals(lines):
    sub = round(sum(float(line[5]) for line in lines), 2)
    tax = round(sub * 0.081, 2)
    due = round(sub + tax, 2)
    rounded = round(round(due * 20) / 20, 2)
    return [("Sous-total", money(sub)), (f"TVA 8,1 % sur CHF {money(sub)}", money(tax)),
            ("Arrond 5 centimes", money(round(rounded - due, 2))), ("Total CHF", money(rounded))]


def header(gap):
    with style(imgui.STYLE_CELL_PADDING, (0, TOP - WINDOW_PAD)):
        if imgui.begin_table("head", 2, imgui.TABLE_NONE, TABLE_W):
            imgui.table_setup_column("", imgui.TABLE_COLUMN_WIDTH_STRETCH)
            imgui.table_setup_column("", imgui.TABLE_COLUMN_WIDTH_FIXED, 130)
            imgui.table_next_row()
            imgui.table_next_column()
            stack([("big", "Paysagisme Exemple Sàrl", 0), ("note", "Rue Exemple 7, 1400 Yverdon-les-Bains"),
                   ("note", "jardin@example.com"), ("note", "CHE-123.456.789 TVA")], gap)
            imgui.table_next_column()
            aligned("Facture.", 1.0, scale=LOGO_SCALE)
            imgui.end_table()


def meta(objet, gap):
    rows = [("FACTURE A", "N° de facture", "2026-214"),
            ("Exemple Immobilier SA", "Date de facture", "10.11.2026"),
            ("Mme Anna Modèle", "Date de la prestation", "du 3 au 6.11.2026"),
            ("Chemin Exemple 21", "Objet", objet),
            ("1400 Yverdon-les-Bains", "", ""),
            ("", "Payable jusqu'au", "10.12.2026")]
    with style(imgui.STYLE_CELL_PADDING, (0, 4.5)):
        if imgui.begin_table("meta", 3, imgui.TABLE_NONE, TABLE_W):
            imgui.table_setup_column("", imgui.TABLE_COLUMN_WIDTH_FIXED, 459.2)
            imgui.table_setup_column("", imgui.TABLE_COLUMN_WIDTH_FIXED, 165)
            imgui.table_setup_column("", imgui.TABLE_COLUMN_WIDTH_STRETCH)
            for i, (left, label, value) in enumerate(rows):
                imgui.table_next_row()
                imgui.table_next_column()
                if i == 0:
                    say(left, COL_GREY, LABEL_SCALE)
                else:
                    say(left)
                imgui.table_next_column()
                say(label, COL_GREY)
                imgui.table_next_column()
                say(value, wrap=True)
            imgui.end_table()


def items(lines, cell_pad):
    with style(imgui.STYLE_CELL_PADDING, (6, cell_pad)):
        if imgui.begin_table("items", 6, imgui.TABLE_BORDERS_HORIZONTAL, TABLE_W):
            for width in ITEM_COLS:
                if width is None:
                    imgui.table_setup_column("", imgui.TABLE_COLUMN_WIDTH_STRETCH)
                else:
                    imgui.table_setup_column("", imgui.TABLE_COLUMN_WIDTH_FIXED, width)
            imgui.table_next_row(imgui.TABLE_ROW_HEADERS)
            for i, head in enumerate(ITEM_HEADS):
                imgui.table_next_column()
                if i in ITEM_RIGHT:
                    aligned(head, 1.0, COL_GREY, LABEL_SCALE)
                else:
                    say(head, COL_GREY, LABEL_SCALE)
            for row in lines:
                imgui.table_next_row()
                for i, cell in enumerate(row):
                    imgui.table_next_column()
                    if i in ITEM_RIGHT:
                        aligned(cell, 1.0)
                    elif i == 1:
                        say(cell, wrap=True)
                    else:
                        say(cell)
            imgui.end_table()


def sums(lines):
    rows = totals(lines)
    with style(imgui.STYLE_CELL_PADDING, (6, 6.5)):
        if imgui.begin_table("sums", 2, imgui.TABLE_NONE, TABLE_W):
            imgui.table_setup_column("", imgui.TABLE_COLUMN_WIDTH_FIXED, 400.6)
            imgui.table_setup_column("", imgui.TABLE_COLUMN_WIDTH_STRETCH)
            for i, (label, value) in enumerate(rows):
                imgui.table_next_row()
                imgui.table_next_column()
                last = i == len(rows) - 1
                if last:
                    draw = imgui.get_window_draw_list()
                    x, y = imgui.get_cursor_screen_pos()
                    draw.add_line(MARGIN + 400.6, y - 2, MARGIN + TABLE_W, y - 2, COL_RULE, 1.5)
                say(label, COL_TEXT, 1.1 if last else 1.0)
                imgui.table_next_column()
                aligned(value, 1.0, COL_TEXT, 1.1 if last else 1.0)
            imgui.end_table()


def payment_line(gap):
    with style(imgui.STYLE_CELL_PADDING, (0, 2)), style(imgui.STYLE_ITEM_SPACING, (8, gap + 64)):
        if imgui.begin_table("pay", 2, imgui.TABLE_NONE, TABLE_W):
            imgui.table_setup_column("", imgui.TABLE_COLUMN_WIDTH_FIXED, 144.6)
            imgui.table_setup_column("", imgui.TABLE_COLUMN_WIDTH_STRETCH)
            imgui.table_next_row()
            imgui.table_next_column()
            say("Paiement", COL_GREY)
            imgui.table_next_column()
            say("Payable dans les 30 jours net, jusqu'au 10.12.2026. Merci de payer avec la section "
                "paiement QR ci-dessous.", wrap=True)
            imgui.end_table()


def cut_line(gap):
    """The scissors line above the slip: a centred caption, a dashed cut and a scissors box."""
    caption = "A détacher avant le versement"
    draw = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    draw.add_rect(x - 42, y + 8, x - 24, y + 22, COL_FRAME, 0, 0, 1)
    for dash in range(int(x - 44), int(x + TABLE_W - 2), 8):
        draw.add_line(dash, y + 24, dash + 4, y + 24, COL_FRAME, 1)
    imgui.set_window_font_scale(LABEL_SCALE)
    room = (TABLE_W - imgui.calc_text_size(caption).x) / 2
    imgui.set_window_font_scale(1.0)
    imgui.indent(room)
    with style(imgui.STYLE_ITEM_SPACING, (8, 24)):
        say(caption, COL_GREY, LABEL_SCALE)
    imgui.unindent(room)


def cash(total, width, gap):
    with style(imgui.STYLE_CELL_PADDING, (0, 0)), style(imgui.STYLE_ITEM_SPACING, (8, gap)):
        if imgui.begin_table("cash", 2, imgui.TABLE_NONE, 2 * width):
            imgui.table_setup_column("", imgui.TABLE_COLUMN_WIDTH_FIXED, width)
            imgui.table_setup_column("", imgui.TABLE_COLUMN_WIDTH_FIXED, width)
            imgui.table_next_row()
            imgui.table_next_column()
            stack([("label", "Monnaie", 0), ("text", "CHF")], gap)
            imgui.table_next_column()
            stack([("label", "Montant", 0), ("text", total)], gap)
            imgui.end_table()


def qr_box(size):
    """A placeholder for the QR code: a framed square with the Swiss cross."""
    imgui.invisible_button("qr", size, size)
    lo, hi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
    draw = imgui.get_window_draw_list()
    draw.add_rect(lo.x, lo.y, hi.x, hi.y, COL_FRAME, 0, 0, 1)
    cx, cy = (lo.x + hi.x) / 2, (lo.y + hi.y) / 2
    draw.add_rect_filled(cx - 2, cy - 8, cx + 2, cy + 8, COL_TEXT)
    draw.add_rect_filled(cx - 8, cy - 2, cx + 8, cy + 2, COL_TEXT)


def slip(total, gap):
    """Receipt, payment section and payment details, three columns, starting left of the margin."""
    left = [("head", "Récépissé", 0), ("label", "Compte / Payable", 0), ("text", "CH00 0000 0000 0000 0000 0"),
            ("text", "Paysagisme Exemple Sàrl"), ("text", "Rue Exemple 7"),
            ("text", "1400 Yverdon-les-Bains", 12), ("label", "Référence"),
            ("text", "00 00000 00000 00000 00000 00000", 12), ("label", "Payable par"),
            ("text", "Exemple Immobilier SA"), ("text", "Chemin Exemple 21"), ("text", "1400 Yverdon-les-Bains", 22)]
    right = [("label", "Compte / Payable"), ("text", "CH00 0000 0000 0000 0000 0"),
             ("text", "Paysagisme Exemple Sàrl"), ("text", "Rue Exemple 7"),
             ("text", "1400 Yverdon-les-Bains", 16), ("label", "Référence"),
             ("text", "00 00000 00000 00000 00000 00000", 16), ("label", "Informations supplémentaires"),
             ("text", "Facture 2026-214", 16), ("label", "Payable par"), ("text", "Exemple Immobilier SA"),
             ("text", "Chemin Exemple 21"), ("text", "1400 Yverdon-les-Bains")]
    outdent = MARGIN - 31.3
    imgui.indent(-outdent)
    with style(imgui.STYLE_CELL_PADDING, (0, 0)):
        if imgui.begin_table("slip", 3, imgui.TABLE_NONE, TABLE_W + outdent):
            imgui.table_setup_column("", imgui.TABLE_COLUMN_WIDTH_FIXED, 263.6)
            imgui.table_setup_column("", imgui.TABLE_COLUMN_WIDTH_FIXED, 216.6)
            imgui.table_setup_column("", imgui.TABLE_COLUMN_WIDTH_STRETCH)
            imgui.table_next_row()
            imgui.table_next_column()
            stack(left, gap)
            cash(total, 62, gap)
            imgui.table_next_column()
            stack([("head", "Section paiement", 30)], gap)
            qr_box(195.5)
            cash(total, 74, gap)
            imgui.table_next_column()
            stack(right, gap)
            imgui.end_table()
    imgui.unindent(-outdent)


def draw():
    gap = STATE["gap"]
    # The window background is set before draw() runs, so the paper is painted here.
    draw_list = imgui.get_window_draw_list()
    x, y = imgui.get_cursor_screen_pos()
    draw_list.add_rect_filled(x - WINDOW_PAD, y - WINDOW_PAD, x - WINDOW_PAD + SIZE[0], y - WINDOW_PAD + SIZE[1], COL_PAGE)
    imgui.indent(MARGIN - WINDOW_PAD)
    for var, color in PALETTE.items():
        imgui.push_style_color(var, *color)
    with style(imgui.STYLE_ITEM_SPACING, (8, 14 - (TOP - WINDOW_PAD))):
        header(gap)
    with style(imgui.STYLE_ITEM_SPACING, (8, 14)):
        imgui.separator()
    with style(imgui.STYLE_ITEM_SPACING, (8, 20)):
        meta(STATE["objet"], gap)
    stack([("head", "Facture pour l'entretien d'automne du jardin 2026", 8),
           ("text", "Pour les travaux effectués, nous vous facturons le montant suivant :", 12)], gap)
    with style(imgui.STYLE_ITEM_SPACING, (8, 17)):
        items(STATE["lines"], STATE["cell_pad"])
        sums(STATE["lines"])
    payment_line(gap)
    if STATE["show_slip"]:
        cut_line(gap)
        slip(totals(STATE["lines"])[-1][1], gap)
    imgui.pop_style_color(len(PALETTE))
    imgui.unindent(MARGIN - WINDOW_PAD)
