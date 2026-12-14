"""Invoice (Rechnung) of Bei Spiel GmbH: letterhead, address, line items, tax summary, bank block."""
import contextlib

import meltygui_imgui as imgui

TITLE = "Rechnung RE-20170509/505"
SIZE = (807, 1139)

STATE = {
    "show_summary": True,                # the tax summary; its checkbox sits under "Seite 1/1"
    "items": [                           # the line item table; the tax summary is worked out from it
        {"qty": 1.0, "text": "Künstlerische Gestaltung (Stunde): Einer Beispielrechnung", "tax": 7, "price": 160.0},
        {"qty": 400.0, "text": "Luftballon: Bunt, ca. 500ml", "tax": 19, "price": 0.79},
        {"qty": 200.0, "text": "Heiße Luft pro Liter:", "tax": 19, "price": 0.10},
    ],
    "payment_note": "Bitte überweisen Sie bis zum 30.05.2017.",
}

ITEM_SPACING = (8, 0)                    # no vertical spacing: every gap below is measured, in pixels
ORANGE = (0.95, 0.45, 0.10, 1.0)
GREY = (0.55, 0.55, 0.55, 1.0)

# Boxes of the original, in pixels: the logo, the sender, the return-address window, the bank block
LOGO = 106.2
SENDER_BOX = (194.7, 192.9)
ADDRESS_BOX = (318.7, 189.6)
BANK_BOX = (192.1, 133.2)
RIGHT_COLUMN_X = 601.8
BANK_X = 568.4

# Columns and rows of the two tables
LINE_WIDTHS = (90.3, 256.2, 83.2, 112.1, 180.6)
LINE_ROW = 28.5
PRODUCT_WRAP_X = 313.3                   # the product text wraps before the next column
SUMMARY_WIDTHS = (121.5, 105.3, 119.6)
SUMMARY_ROW = 23.3
SUMMARY_TOTAL_ROW = 28.5
CELL_PADDING = (4.7, 4.7)
PRODUCT_WIDTH = PRODUCT_WRAP_X - 105.0   # the product text's wrap width
LINE_TEXT = 13                           # text height in a cell; a wrapped line is drawn 20 px apart in the original
LINE_PITCH = 20.1
LINE_PAD = 8.3


@contextlib.contextmanager
def shift(dx):
    imgui.indent(dx)
    yield
    imgui.unindent(dx)


@contextlib.contextmanager
def panel(name, width, height, bg=None, border=True):
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    if bg:
        imgui.push_style_color(imgui.COLOR_CHILD_BACKGROUND, *bg)
    with imgui.begin_child(name, width, height, border):
        yield
    if bg:
        imgui.pop_style_color()
    imgui.pop_style_var()


def gap(height):
    if height > 0:
        imgui.dummy(0, height)


def text_lines(rows):
    """Rows of (gap above, text): the gap runs from the bottom of the line before."""
    for space, text in rows:
        gap(space)
        imgui.text(text)


def eur(value):
    return f"{value:,.2f}".replace(",", " ").replace(".", ",").replace(" ", ".") + " EUR"


def item_height(text):
    """Row height for a wrapped product text: LINE_PITCH per line, never below LINE_ROW."""
    lines = round(imgui.calc_text_size(text, wrap_width=PRODUCT_WIDTH).y / LINE_TEXT)
    return max(LINE_ROW, LINE_PAD + LINE_PITCH * lines)


def qty(value):
    return f"{value:.2f}".replace(".", ",")


def tax_summary(items):
    """Per tax rate: (rate, net, tax); then the net total and the tax total."""
    rows = []
    for rate in sorted({item["tax"] for item in items}):
        net = sum(item["qty"] * item["price"] for item in items if item["tax"] == rate)
        rows.append((rate, net, net * rate / 100))
    return rows, sum(item["qty"] * item["price"] for item in items), sum(row[2] for row in rows)


def grid(name, widths, rows, heights, flags=imgui.TABLE_BORDERS, wrap_column=None):
    if imgui.begin_table(name, len(widths), flags):
        for width in widths:
            imgui.table_setup_column("", imgui.TABLE_COLUMN_WIDTH_FIXED, width)
        for row, height in zip(rows, heights):
            imgui.table_next_row(0, height)
            for column, cell in enumerate(row):
                imgui.table_next_column()
                if column == wrap_column:
                    imgui.push_text_wrap_pos(PRODUCT_WRAP_X)
                    imgui.text_wrapped(cell)
                    imgui.pop_text_wrap_pos()
                else:
                    imgui.text(cell)
        imgui.end_table()


def letterhead():
    # Left: the date, the return address window and a short rule. Right: the logo and the sender.
    with imgui.begin_group():
        with shift(13.8):
            gap(16.3)
            imgui.text("2017-05-09")
        gap(135.8)
        with shift(23.7):
            with panel("address", *ADDRESS_BOX):
                with shift(46.6):
                    imgui.text("Bei Spiel GmbH - Ecke 12")
                text_lines([(5.6, "Theodor Est"), (30.7, "Bahnstr. 42"), (47.3, "88802 Spielkreis")])
        with shift(375.0):
            with panel("rule", 16, 1, bg=GREY, border=False):
                pass
    imgui.same_line(RIGHT_COLUMN_X)
    with imgui.begin_group():
        with panel("logo", LOGO, LOGO, bg=ORANGE, border=False):
            pass
        gap(7.2)
        with panel("sender", *SENDER_BOX):
            text_lines([
                (0.0, "Bei Spiel GmbH"),
                (12.8, "Ecke 12"),
                (8.6, "12345 Stadthausen"),
                (20.9, "fon: (555) 23 78 -0"),
                (8.6, "fax: (555) 23 78 -51"),
                (20.9, "info@localhost.local"),
                (8.6, "http://localhost/"),
            ])


def body(state):
    items = state["items"]
    net_total = sum(item["qty"] * item["price"] for item in items)
    rates, _, tax_total = tax_summary(items)

    with shift(2.5):
        text_lines([
            (39.8, "Kundennummer:2"),
            (50.8, "Rechnung # RE-20170509/505 von 09.05.2017"),
            (7.1, "Leistungsdatum 07.05.2017"),
        ])

    gap(26.7)
    with shift(2.0):
        line_rows = [("Menge", "Produkt", "USt.", "Preis", "Gesamtbetrag")]
        line_rows += [(qty(i["qty"]), i["text"], f'{i["tax"]}%', eur(i["price"]), eur(i["qty"] * i["price"]))
                      for i in items]
        heights = [LINE_ROW] + [item_height(i["text"]) for i in items]
        grid("lines", LINE_WIDTHS, line_rows, heights, wrap_column=1)

    with shift(2.5):
        text_lines([(0.6, f"Nettobetrag: {eur(net_total)}")])
        if state["show_summary"]:
            text_lines([(27.2, "zuzüglich Umsatzsteuer")])
            gap(6.7)
            summary = [("USt. Satz", "Nettopreis", "Ust.-Betrag")]
            summary += [(f"{rate}%", eur(net), eur(tax)) for rate, net, tax in rates]
            summary += [("", f"USt. Gesamt: {eur(tax_total)}", "")]
            heights = [SUMMARY_ROW] * (len(summary) - 1) + [SUMMARY_TOTAL_ROW]
            with shift(2.0):
                grid("summary", SUMMARY_WIDTHS, summary, heights, flags=imgui.TABLE_BORDERS | imgui.TABLE_NO_CLIP)
            text_lines([(0.4, f"Gesamtbetrag: {eur(net_total + tax_total)}")])

        gap(67.4)
        imgui.text_wrapped(state["payment_note"])
        text_lines([(23.9, "Powered by GnuAccounting")])


def footer(state):
    # Left: the page number and the summary checkbox. Right: the bank block, a bordered panel.
    with imgui.begin_group():
        with shift(334.3):
            gap(97.0)
            imgui.text("Seite 1/1")
            gap(4.2)
            _, state["show_summary"] = imgui.checkbox("Zusammenfassung", state["show_summary"])
    imgui.same_line(BANK_X)
    with imgui.begin_group():
        with panel("bank", *BANK_BOX):
            text_lines([
                (21.6, "USt-ID: DE139885976"),
                (8.6, "IBAN DE88200800000070375700"),
                (8.6, "BIC COBADEFFXXX"),
            ])
            gap(8.6)
            imgui.text_wrapped("Commerzbank vormals Dresdner Bank")
            text_lines([(8.2, "Kontoinhaber: Max Mustermann")])


def draw():
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, ITEM_SPACING)
    letterhead()
    body(STATE)
    gap(25.2)
    footer(STATE)
    imgui.pop_style_var()
