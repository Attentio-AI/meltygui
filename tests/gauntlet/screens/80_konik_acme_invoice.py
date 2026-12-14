import meltygui_imgui as imgui

TITLE = "Print"
SIZE = (754, 1178)
STATE = {
    "width": 738.0,        # the main region, a child window this wide
    "vat": True,           # the Umsatzsteuer row
    "items": [
        {"nr": "1", "text": "Amboss 250 kg", "qty": "1 Stück", "unit": 1000.0, "total": 1000.0},
        {"nr": "3", "text": "Kette", "qty": "30 Meter", "unit": 10.0, "total": 300.0},
        {"nr": "2", "text": "Transport", "qty": "Pauschal", "unit": 120.0, "total": 120.0},
    ],
    "payment": "Bitte überweisen Sie den Rechnungsbetrag ohne Abzüge auf unser Bankkonto.",
}

# Page geometry, in child pixels (the target's window coordinates less the 8 px window padding).
PAGE_LEFT = 2
PAGE_TOP = 2
RIGHT_MARGIN = 51          # the text edge, this far in from the region's right
LINE = 19.7                # one text line with its spacing
WRAP_LINE = 13             # lines of a wrapped paragraph are set solid, 4 px spacing after
ROW_GAP = 15.2             # between table rows
TEXT_X = 66.2              # description column
COL_QTY = 265.7            # number columns, right edges in from the text edge
COL_UNIT = 138.1
TOTALS_LABEL = 227.3       # totals labels, in from the text edge
FOOTER_VALUE = 76.9
FOOTER_SPLIT = 298.1       # footer's second column
FOOTER_LINE = 18.3
FOOTER_STACK = 560         # below this region width the footer stacks into one column
LOGO_W, LOGO_H = 259.5, 136.3
SENDER_Y, RECIPIENT_Y, DATES_Y, HEADING_Y, INTRO_Y = 139.9, 171.2, 265.6, 363.3, 438.4
TABLE_Y = 531.4            # the table, unless the intro paragraph runs past it
INTRO_TO_TABLE = 63.0      # from the cursor after a two line intro
ITEMS_TO_TOTALS = 20.2     # gap below the last item row
TOTALS_TO_CLOSING = 51.8
CLOSING_TO_PAYMENT = 17.0
PAYMENT_TO_FOOTER = 230.9  # from the cursor after the payment line
SENDER_TEXT = "Acme GmbH | Beispiel-Allee 1980 | 60486 Frankfurt"
RECIPIENT = ["Herr", "Karl E. Coyote", "Musterstraße 113", "88045 Friedrichshafen"]
DATES = ["Rechnungsdatum: 31.01.2014", "Liefer- bzw. Leistungsdatum: 13.02.2014", "Ust-IdNr.: DE123456789"]
INTRO = ("Wir bedanken uns für die gute Zusammenarbeit und stellen Ihnen vereinbarungsgemäß folgende "
         "Lieferungen und Leistungen in Rechnung:")
CLOSING = "Die Rechnung ist sofort fällig."
FOOTER = [("Telefon:", "01234/987654", "Acme GmbH"), ("Fax:", "01234/987655", "Musterbank Frankfurt"),
          ("Email:", "hallo@example.de", "BIC: XXXXDEXX"), ("Web:", "www.example.de", "IBAN: DE00 0000 0000 0000 0000 00")]

INK = (0.08, 0.08, 0.1, 1)
PAPER = (0.985, 0.985, 0.99, 1)
RULE = (0.85, 0.3, 0.55, 1)
LOGO_FILL = (0.9, 0.9, 0.9, 1)
HEADER = ("Nr.", "Bezeichnung", "Menge", "Einzel/EUR", "Gesamt/EUR")


def money(value):
    return f"{value:,.2f}".translate(str.maketrans(",.", ".,"))


def width_of(text):
    return imgui.calc_text_size(text).x


def table_row(y, cells, right):
    """Numbers right aligned on one line. When the description would run into them, each cell takes its own line."""
    nr, text, qty, unit, total = cells
    qty_left = right - COL_QTY - width_of(qty)
    if TEXT_X + width_of(text) + 12 <= qty_left:
        imgui.set_cursor_pos((PAGE_LEFT, y))
        imgui.text(nr)
        imgui.same_line(TEXT_X)
        imgui.text(text)
        imgui.same_line(qty_left)
        imgui.text(qty)
        imgui.same_line(right - COL_UNIT - width_of(unit))
        imgui.text(unit)
        imgui.same_line(right - width_of(total))
        imgui.text(total)
        return y + LINE + ROW_GAP
    for cell in cells:
        imgui.set_cursor_pos((TEXT_X, y))
        imgui.text(cell)
        y += LINE
    return y + ROW_GAP


def draw():
    page = imgui.get_window_draw_list()
    wx, wy = imgui.get_window_position()
    page.add_rect_filled(wx, wy, wx + SIZE[0], wy + SIZE[1], PAPER)
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    with imgui.begin_child("page", STATE["width"], 0, False, imgui.WINDOW_NO_SCROLLBAR):
        imgui.pop_style_var()
        imgui.push_style_color(imgui.COLOR_TEXT, *INK)
        ox, oy = imgui.get_cursor_screen_pos()
        dl = imgui.get_window_draw_list()
        region = imgui.get_content_region_available().x
        right = region - RIGHT_MARGIN

        # Letterhead: logo box at the top right, sender line with its rule under it.
        imgui.set_cursor_pos((region - 2 - LOGO_W, PAGE_TOP))
        imgui.dummy(LOGO_W, LOGO_H)
        lo, hi = imgui.get_item_rect_min(), imgui.get_item_rect_max()
        dl.add_rect_filled(lo.x, lo.y, hi.x, hi.y, LOGO_FILL)
        dl.add_text(lo.x + 100, lo.y + 60, INK, "Acme")
        imgui.set_cursor_pos((PAGE_LEFT, SENDER_Y))
        imgui.text(SENDER_TEXT)
        rule_y = oy + SENDER_Y + 13.4
        dl.add_line(ox + PAGE_LEFT, rule_y, ox + PAGE_LEFT + width_of(SENDER_TEXT), rule_y, RULE)

        for i, line in enumerate(RECIPIENT):
            imgui.set_cursor_pos((PAGE_LEFT, RECIPIENT_Y + i * LINE))
            imgui.text(line)
        for i, line in enumerate(DATES):
            imgui.set_cursor_pos((right - width_of(line), DATES_Y + i * LINE))
            imgui.text(line)

        imgui.set_window_font_scale(1.25)
        imgui.set_cursor_pos((PAGE_LEFT, HEADING_Y))
        imgui.text("Rechnung Nr. 42")
        imgui.set_window_font_scale(1.0)

        imgui.set_cursor_pos((PAGE_LEFT, INTRO_Y))
        imgui.push_text_wrap_pos(right)
        imgui.text_wrapped(INTRO)
        imgui.pop_text_wrap_pos()
        y = max(imgui.get_cursor_pos_y() + INTRO_TO_TABLE, TABLE_Y)

        # Line items: header with its rule underneath, then one row per item.
        header_y = y
        y = table_row(y, HEADER, right)
        rule_y = oy + header_y + 16.8
        dl.add_line(ox + PAGE_LEFT, rule_y, ox + right, rule_y, RULE)
        items = STATE["items"]
        for item in items:
            y = table_row(y, (item["nr"], item["text"], item["qty"], money(item["unit"]), money(item["total"])), right)
        y += ITEMS_TO_TOTALS

        # Totals, right aligned under the items.
        netto = sum(item["total"] for item in items)
        vat = netto * 0.19
        totals = [("Summe netto", netto)]
        if STATE["vat"]:
            totals.append(("Umsatzsteuer 19%", vat))
        totals.append(("Rechnungsbetrag", netto + (vat if STATE["vat"] else 0.0)))
        for label, value in totals:
            imgui.set_cursor_pos((right - TOTALS_LABEL, y))
            imgui.text(label)
            imgui.same_line(right - width_of(money(value)))
            imgui.text(money(value))
            y += LINE
        y += TOTALS_TO_CLOSING

        imgui.set_cursor_pos((PAGE_LEFT, y))
        imgui.text(CLOSING)
        y += LINE + CLOSING_TO_PAYMENT
        imgui.set_cursor_pos((PAGE_LEFT, y))
        imgui.push_text_wrap_pos(right)
        imgui.text_wrapped(STATE["payment"])
        imgui.pop_text_wrap_pos()
        y = imgui.get_cursor_pos_y() + PAYMENT_TO_FOOTER

        # Footer: two columns, stacked into one below FOOTER_STACK.
        if region >= FOOTER_STACK:
            for label, value, company in FOOTER:
                imgui.set_cursor_pos((PAGE_LEFT, y))
                imgui.text(label)
                imgui.same_line(FOOTER_VALUE)
                imgui.text(value)
                imgui.same_line(FOOTER_SPLIT)
                imgui.text(company)
                y += FOOTER_LINE
        else:
            for label, value, company in FOOTER:
                imgui.set_cursor_pos((PAGE_LEFT, y))
                imgui.text(f"{label} {value}")
                y += FOOTER_LINE
            for label, value, company in FOOTER:
                imgui.set_cursor_pos((PAGE_LEFT, y))
                imgui.text(company)
                y += FOOTER_LINE
        imgui.pop_style_color()
