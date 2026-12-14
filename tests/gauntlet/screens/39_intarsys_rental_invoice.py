import meltygui_imgui as imgui

TITLE = "Rental invoice"
SIZE = (912, 1282)

PAPER = (250 / 255, 250 / 255, 252 / 255, 1)
INK = (0.08, 0.08, 0.08, 1)
RULE = (0.3, 0.3, 0.3, 1)
BOX = (0.55, 0.55, 0.55, 1)

MARGIN_X = 85            # page text and rules start here
LABEL_X = 166            # indented address and handover lines
PLAIN_RIGHT = 826        # right edge of the amounts and the total column
RULE_LEFT, RULE_RIGHT = 85, 827
TEXT_SCALE = 1.3         # default font x 1.3 = the original's 17 px lines and about 9 px per character
LINE = 17                # one text line with its spacing
RULE_H = 1.8
BLOCK_GAP = 51           # between the return and handover blocks
HEADER_GAP = 37          # from the handover block to the table header
HEADER_H = 69            # four header lines, then the rule under them
ROW_PAD = 20             # from a rule down to the row's text
FIRST_ROW_PAD = 2        # the first row sits right under the header rule
DESC_GAP = 10            # space kept between a description and the amount after it
EXTRA_X = 248            # extras and notes under a row
EXTRAS_H = 3 * LINE      # "Weitere Eigenschaften" block: two lines and a blank one
NOTE_PAD = 20            # space under a note before the row's rule
POS_X = 96
QTY = "2 Stk"
VAT = "19 %"

RETURN_LINES = [
    (MARGIN_X, "Rückgabe am 01.10.2018/ 10:19"),
    (LABEL_X, "Ort: Frankfurt a. M."),
    (LABEL_X, "km: 18664"),
]
HANDOVER_LINES = [
    (MARGIN_X, "Übernahme: Frankfurt"),
    (LABEL_X, "Datum: 01.10.2018"),
    (LABEL_X, "Zeit: 10:19"),
    (LABEL_X, "km/out: 177791"),
    (LABEL_X, "km/in: 18664"),
    (LABEL_X, "km gefahren: 873"),
    (LABEL_X, "Kennzeichen: M-MM 0000"),
    (LABEL_X, "CO2: 150"),
    (LABEL_X, "Bruttolistenpreis: 68300"),
]
HEADER_LEFT = [(121, "Art-Nr-Kunde"), (121, "Art-Nr-Lief."), (121, "Art-Nr"), (121, "(Art)")]
HEADER_COLS = [(89, "Pos"), (236.7, "Beschreibung"), (376, "Nettopreis"), (546, "Menge"), (669.7, "USt.")]
HEADER_RIGHT = ["Positions-", "betrag", "ohne", "USt."]
EXTRA_LINES = ["Weitere Eigenschaften:", "", "Fahrzeug-Kennzeichen: = M-MM 0000"]

STATE = {
    "items": [
        {"pos": "1", "desc": "Miettage", "desc_x": 245, "net": "86,5500", "net_x": 379, "qty_x": 532, "vat_x": 665, "total": "173,10"},
        {"pos": "2", "desc": "Navigationssystem - Garantie", "desc_x": 218, "net": "5,0400", "net_x": 438, "qty_x": 566, "vat_x": 680, "total": "10,08"},
        {"pos": "3", "desc": "Vollkasko", "desc_x": 242, "net": "23,1000", "net_x": 384, "qty_x": 536, "vat_x": 667, "total": "46,20"},
        {"pos": "4", "desc": "minimale Selbstbeteiligung", "desc_x": 220, "net": "15,5500", "net_x": 425, "qty_x": 563, "vat_x": 679, "total": "31,10"},
        {"pos": "5", "desc": "Personen- Unfallversicherung", "desc_x": 218, "net": "7,9800", "net_x": 438, "qty_x": 566, "vat_x": 680, "total": "15,96"},
        {"pos": "6", "desc": "Choice Upgrade", "desc_x": 248, "net": "5,0400", "net_x": 383, "qty_x": 529, "vat_x": 664, "total": "10,08"},
    ],
    "extras_open": True,                      # the "Weitere Eigenschaften" block under the first row; click its title to toggle
    "km_note": "Inklusiv-Kilometer waren: 873",  # note under the second row
    "row_height": 75,                         # minimum height of a row; a row grows to fit its text
}


def put(dl, origin, x, y, text, right=False):
    ox, oy = origin
    if right:
        x -= imgui.calc_text_size(text).x
    dl.add_text(ox + x, oy + y, INK, text)


def text_lines(dl, origin, y, lines):
    for x, text in lines:
        put(dl, origin, x, y, text)
        y += LINE
    return y


def wrapped(origin, x, y, width, text):
    ox, oy = origin
    imgui.set_cursor_screen_pos((ox + x, oy + y))
    imgui.push_style_color(imgui.COLOR_TEXT, *INK)
    imgui.push_text_wrap_pos(ox + x + width)
    imgui.text_wrapped(text)
    imgui.pop_text_wrap_pos()
    imgui.pop_style_color()


def rule(dl, origin, y):
    ox, oy = origin
    dl.add_rect_filled(ox + RULE_LEFT, oy + y, ox + RULE_RIGHT, oy + y + RULE_H, RULE)


def draw():
    imgui.set_window_font_scale(TEXT_SCALE)
    origin = imgui.get_window_position()
    ox, oy = origin
    dl = imgui.get_window_draw_list()
    dl.add_rect_filled(ox, oy, ox + SIZE[0], oy + SIZE[1], PAPER)
    dl.add_rect(ox + 74.8, oy + 10, ox + 837.3, oy + 29.9, BOX)

    y = text_lines(dl, origin, 163, RETURN_LINES)
    y = text_lines(dl, origin, y + BLOCK_GAP, HANDOVER_LINES)
    y += HEADER_GAP

    header_top = y
    text_lines(dl, origin, header_top, HEADER_LEFT)
    for x, text in HEADER_COLS:
        put(dl, origin, x, header_top + 26, text)
    for i, text in enumerate(HEADER_RIGHT):
        put(dl, origin, PLAIN_RIGHT, header_top + i * LINE, text, right=True)
    y = header_top + HEADER_H
    rule(dl, origin, y)

    items = STATE["items"]
    for index, row in enumerate(items):
        pad = FIRST_ROW_PAD if index == 0 else ROW_PAD
        desc_w = row["net_x"] - row["desc_x"] - DESC_GAP
        desc_h = imgui.calc_text_size(row["desc"], wrap_width=desc_w).y
        body = max(STATE["row_height"], pad + desc_h + 4)
        extra = 0

        if index == 0:
            title_w = imgui.calc_text_size(EXTRA_LINES[0]).x
            imgui.set_cursor_screen_pos((ox + EXTRA_X, oy + y + body))
            if imgui.invisible_button("extras_toggle", title_w, LINE):
                STATE["extras_open"] = not STATE["extras_open"]
            if STATE["extras_open"]:
                extra = EXTRAS_H
                text_lines(dl, origin, y + body, [(EXTRA_X, line) for line in EXTRA_LINES if line])
                dl.add_rect_filled(ox + EXTRA_X, oy + y + body + 16, ox + EXTRA_X + title_w, oy + y + body + 16 + RULE_H, RULE)

        if index == 1 and STATE["km_note"]:
            note_w = RULE_RIGHT - EXTRA_X
            note_h = imgui.calc_text_size(STATE["km_note"], wrap_width=note_w).y
            extra = note_h + NOTE_PAD
            wrapped(origin, EXTRA_X, y + body, note_w, STATE["km_note"])

        text_y = y + pad
        put(dl, origin, POS_X, text_y, row["pos"])
        wrapped(origin, row["desc_x"], text_y, desc_w, row["desc"])
        put(dl, origin, row["net_x"], text_y, row["net"])
        put(dl, origin, row["qty_x"], text_y, QTY)
        put(dl, origin, row["vat_x"], text_y, VAT)
        put(dl, origin, PLAIN_RIGHT, text_y, row["total"], right=True)

        y += body + extra
        rule(dl, origin, y)
