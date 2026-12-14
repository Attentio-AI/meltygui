"""SAP invoice: letterhead, address, Facture box, line items, tax and totals on a white page."""
import meltygui_imgui as imgui

TITLE = "SAP invoice"
SIZE = (852, 1018)

# Page geometry, window pixels
LEFT = 15                  # body text column
PAGE_LEFT, PAGE_RIGHT = 11, 840   # grey section bands
HEAD_TOP = 153             # address and Facture box start under the logo
LOGO_X, LOGO_Y, LOGO_W, LOGO_H = 639, 10, 191, 95
ADDRESS_W = 425
FACTURE_X, FACTURE_W = 436, 405
FACTURE_TITLE_H = 42
FACTURE_LABEL_X, FACTURE_VALUE_X, FACTURE_VALUE_W = 9, 200, 190
DEVISE_X = 731
ITEM_NO_X, ITEM_LABEL_X, ITEM_VALUE_X = 15, 58, 228
CONTROLS_W, CONTROLS_ITEM_W = ADDRESS_W, 200

ROW_H = 22.5              # body line step, as measured in the original
BAND_H = 19.5             # grey section header
LINE_STEP = 17            # each extra wrapped line
GAP = 9                   # space between sections

INK = (0.05, 0.05, 0.05, 1)
PAPER = (1, 1, 1, 1)
BAND = (0.93, 0.93, 0.93, 1)
RULE = (0.55, 0.55, 0.55, 1)
LOGO_BLUE = (0.05, 0.35, 0.7, 1)
BAND_FULL = [(PAGE_LEFT, PAGE_RIGHT, BAND)]
NO_SCROLL = imgui.WINDOW_NO_SCROLLBAR

ITEM = {"no": "10", "material": "PROD-S01", "name": "Kleinteil, Schneidreher 01", "lot": "",
        "qty": "1", "unit": "Pce", "price": "120.00"}
REPRINT_LABEL = "Réimpression"
FACTURE = [
    (REPRINT_LABEL, ""), ("Numéro", "90015218"), ("Date", "13 janv. 20"),
    ("Numéro de référence", "Ihre Lieferung vom 1"), ("Numéro de livraison", "80005065"),
    ("Date", "13 janv. 20"), ("Numéro de commande", "37445"), ("Date", "13 janv. 20"),
    ("Numéro client", "9999999901"), ("Notre numéro d'identification fiscale", "CHE-000.000.000 MWST"),
]
ADDRESS = [("IDES Holding AG, Postfach 00 00 00, D-00000 Musterstadt", 19), ("Customer CH Test QR-bill", 17),
           ("Musterstrasse 1", 17), ("0000 Muster", 17)]
WEIGHTS = [("Poids net :", "0.001 KG"), ("Poids brut :", "0.001 KG"), ("Volume :", "0.001 DM3")]
PRICE_HEADER = [(232, 200, "Type"), (451, 60, "Taux"), (530, 40, "RU"), (572, 40, "par"), (612, 60, "CUD"),
                (790, 60, "Valeur")]

# Everything that changes at run time
STATE = {
    "reprint": True,                                  # shows the Réimpression row
    "label_width": 191,                               # Facture label column, wraps long labels
    "payment_terms": "Sans esc. jusqu'au 13.01.2020",  # wraps in its column
    "articles": [dict(ITEM)],                         # line items, one block of five rows each
}


def facture_rows():
    return [row for row in FACTURE if row[0] != REPRINT_LABEL or STATE["reprint"]]


def facture_cells(label, value):
    return [(FACTURE_LABEL_X, STATE["label_width"], label), (FACTURE_VALUE_X, FACTURE_VALUE_W, value)]


def line_height(cells, min_h=ROW_H):
    """min_h for one line, plus LINE_STEP for every extra wrapped line."""
    unit = imgui.calc_text_size("Ag").y
    lines = max(1, max(round(imgui.calc_text_size(text, wrap_width=w).y / unit) for _, w, text in cells))
    return min_h + (lines - 1) * LINE_STEP


def line(cells, min_h=ROW_H, bands=(), rule=False):
    """One row. Cells are (x, width, text) in the container's coordinates. Height follows wrapped text."""
    height = line_height(cells, min_h)
    origin_x, top = imgui.get_cursor_screen_pos()
    draw = imgui.get_window_draw_list()
    for x0, x1, col in bands:
        draw.add_rect_filled(origin_x + x0, top, origin_x + x1, top + height, col)
    if rule:
        draw.add_line(origin_x, top, origin_x + imgui.get_content_region_available().x, top, RULE)
    with imgui.begin_group():
        for i, (x, width, text) in enumerate(cells):
            if i == 0:
                imgui.dummy(x, 0)
                imgui.same_line()
            else:
                imgui.same_line(position=x)
            imgui.push_text_wrap_pos(x + width)
            imgui.text_wrapped(text)
            imgui.pop_text_wrap_pos()
    used = imgui.get_item_rect_size().y
    if height > used:
        imgui.dummy(0, height - used)


def gap(height):
    imgui.dummy(0, height)


def controls():
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, 4))
    imgui.push_item_width(CONTROLS_ITEM_W)
    _, STATE["reprint"] = imgui.checkbox(REPRINT_LABEL, STATE["reprint"])
    _, STATE["label_width"] = imgui.slider_int("Label width", STATE["label_width"], 80, 260)
    _, STATE["payment_terms"] = imgui.input_text("Payment terms", STATE["payment_terms"], 120)
    if imgui.button("Add item"):
        STATE["articles"].append(dict(ITEM, no=str(10 * (len(STATE["articles"]) + 1))))
    imgui.same_line()
    if imgui.button("Remove item") and STATE["articles"]:
        STATE["articles"].pop()
    imgui.pop_item_width()
    imgui.pop_style_var()


def top():
    """Controls in the blank top left, the logo top right."""
    with imgui.begin_child("controls", CONTROLS_W, HEAD_TOP, False, NO_SCROLL):
        controls()
    imgui.same_line(position=LOGO_X)
    x, y = imgui.get_cursor_screen_pos()
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(x, y + LOGO_Y, x + LOGO_W, y + LOGO_Y + LOGO_H, LOGO_BLUE)
    draw.add_text(x + 12, y + LOGO_Y + 40, (1, 1, 1, 1), "SAP")
    imgui.dummy(LOGO_W, LOGO_Y + LOGO_H)


def facture_height():
    return FACTURE_TITLE_H + sum(line_height(facture_cells(*row)) for row in facture_rows())


def head():
    """Address on the left, the Facture box on the right, side by side."""
    head_h = max(sum(h for _, h in ADDRESS), facture_height())
    with imgui.begin_child("head", 0, head_h, False, NO_SCROLL):
        with imgui.begin_child("address", ADDRESS_W, head_h, False, NO_SCROLL):
            for text, h in ADDRESS:
                line([(LEFT, ADDRESS_W - LEFT, text)], min_h=h)
        imgui.same_line(position=FACTURE_X)
        with imgui.begin_child("facture", FACTURE_W, facture_height(), False, NO_SCROLL):
            imgui.set_window_font_scale(1.5)
            line([(FACTURE_LABEL_X, STATE["label_width"], "Facture")], min_h=FACTURE_TITLE_H, rule=True)
            imgui.set_window_font_scale(1.0)
            for label, value in facture_rows():
                line(facture_cells(label, value), rule=True)
            imgui.get_window_draw_list().add_line(
                imgui.get_window_position().x, imgui.get_cursor_screen_pos().y,
                imgui.get_window_position().x + FACTURE_W, imgui.get_cursor_screen_pos().y, RULE)


def conditions():
    line([(LEFT, 180, "Conditions :")], min_h=BAND_H, bands=BAND_FULL)
    line([(LEFT, 190, "Conditions de paiement"), (206, 222, STATE["payment_terms"])])
    line([(LEFT, 190, "Inco. Version"), (436, 170, "Conditions de livraison"), (627, 60, "FOB")])
    line([(LEFT, 190, "Inco. Location1"), (206, 200, "Wo?")])
    gap(GAP)


def weights():
    line([(LEFT, 180, "Poids - Volume :")], min_h=BAND_H, bands=BAND_FULL)
    for label, value in WEIGHTS:
        line([(LEFT, 190, label), (206, 200, value)])
    gap(GAP)


def article(item):
    line([(ITEM_NO_X, 30, item["no"]), (ITEM_LABEL_X, 160, "Matériau :"),
          (ITEM_VALUE_X, 220, item["material"]), (457, 280, item["name"])])
    line([(ITEM_LABEL_X, 160, "Lot :"), (ITEM_VALUE_X, 220, item["lot"])])
    line([(ITEM_LABEL_X, 160, "Quantité :"), (ITEM_VALUE_X, 20, item["qty"]), (249, 60, item["unit"])])
    line([(ITEM_LABEL_X, 160, "Prix :")] + PRICE_HEADER, bands=[(ITEM_VALUE_X, PAGE_RIGHT, BAND)])
    line([(232, 200, "Prix"), (433, 80, item["price"]), (540, 30, "CHF"), (572, 30, "par"),
          (612, 60, f"1 {item['unit']}"), (790, 60, item["price"])])


def articles():
    line([(ITEM_NO_X, 50, "Article"), (399, 160, "Détail de l'article")], min_h=16.5,
         bands=[(PAGE_LEFT, 53, BAND), (53, PAGE_RIGHT, BAND)])
    if not STATE["articles"]:
        line([(ITEM_LABEL_X, 300, "No items")])
    for item in STATE["articles"]:
        article(item)
    total = sum(float(item["price"]) for item in STATE["articles"])
    tax = round(total * 0.077, 2)
    final = total + tax
    line([(LEFT, 190, "Total articles :"), (790, 60, f"{total:.2f}")])
    line([(LEFT, 190, "Type de prix"), (206, 100, "TVA"), (340, 60, "Taux"), (419, 60, "RU"),
          (504, 60, "par"), (560, 60, "CUD"), (637, 60, "Base"), (790, 60, "Valeur")],
         min_h=BAND_H, bands=BAND_FULL)
    line([(LEFT, 190, "Taxe collectée"), (206, 100, "A4"), (330, 80, "7.700 %"),
          (620, 60, f"{total:.2f}"), (807, 40, f"{tax:.2f}")])
    gap(GAP)
    line([(LEFT, 200, "Montant final :"), (790, 60, f"{final:.2f}")])
    gap(8.5)
    line([(LEFT, 200, "Qualif. pour escompte :"), (790, 60, f"{final:.2f}")])
    gap(22.7)
    line([(LEFT, 70, "Dates de paiement")])


def draw():
    imgui.push_style_color(imgui.COLOR_TEXT, *INK)
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, 0))
    x, y = imgui.get_window_position().x, imgui.get_window_position().y
    imgui.get_window_draw_list().add_rect_filled(x, y, x + SIZE[0], y + SIZE[1], PAPER)
    top()
    head()
    gap(16)
    line([(DEVISE_X + 4, 60, "Devise"), (DEVISE_X + 74, 40, "CHF")])
    conditions()
    weights()
    articles()
    imgui.pop_style_var(2)
    imgui.pop_style_color(1)
