import meltygui_imgui as imgui

TITLE = "Print"
SIZE = (796, 1197)

PAGE_W = 796
ICON_COL = 43                 # icon column: the red marks sit at ICON_X inside it
ICON_X = 10
ICON_R = 9.5
ICON_H = 19
RIGHT_MARGIN = 42             # every table ends this far from the right edge (754)

HEADER_GAP = 157              # logo to the address block
ADDRESS_GAP = 39
INFO_GAP = 20
FEE_HEAD_H = 20
FEE_TOP_GAP = 8
SUM_GAP = 14
RULE_H = 4
NOTE_GAP = 30
FOOT_GAP = 150
FOOT_BOX_H = 47

INK = (0.10, 0.10, 0.12, 1.0)
PAPER = (0.98, 0.98, 0.985, 1.0)
RED = (0.85, 0.12, 0.14, 1.0)
HEAD_BG = (0.86, 0.86, 0.87, 1.0)
RULE_COL = (0.55, 0.55, 0.58, 1.0)
ORANGE = (0.95, 0.55, 0.15, 1.0)
BLUE = (0.25, 0.45, 0.80, 1.0)

FEE_WIDTHS = [ICON_COL, None, 53, 28, 32, 53, 44, 46, 21, 36, 88, RIGHT_MARGIN]
FEE_RIGHT = {4, 6, 9}         # cell indexes aligned right: tariff, amount, total

STATE = {
    "fees_open": True,
    "fees": [
        {"title": "Levering gas (01-09-2021 tot 01-10-2021)", "sub": "Enkel", "qty": "43.382", "tariff": "0,61920",
         "amount": "26.862,22", "vat": "21%"},
        {"title": "Flexibiliteitsdiensten (01-09-2021 tot 01-10-2021)", "sub": "Enkel", "qty": "43.382",
         "tariff": "0,01000", "amount": "433,82", "vat": "21%"},
        {"title": "Landelijke transportkosten (01-09-2021 tot 01-10-2021)", "sub": "Landelijke transportkosten",
         "amount": "153,96", "vat": "21%"},
        {"title": "Vastrechtvergoeding", "sub": "", "amount": "0,00", "vat": "21%", "total": "27.450,00"},
        {"title": "Opslag duurzame energie- en klimaattransitie 2021 (01-01-2021 tot 01-10-2021)", "sub": "Zone 2 (170.000 t/m 1.000.000 m³)",
         "qty": "43.382", "tariff": "0,02350", "amount": "1.019,48", "vat": "21%"},
        {"title": "Energielasting 2021 (01-01-2021 tot 01-10-2021)", "sub": "Zone 2 (170.000 t/m 1.000.000 m³)",
         "qty": "43.382", "tariff": "0,06547", "amount": "2.840,23", "vat": "21%", "total": "3.859,71"},
    ],
    "note": "Het factuurbedrag wordt rond de vervaldatum afgeschreven van IBAN rekeningnummer NL00BANK0000000000. "
            "Kijk voor de meest recente verbruiken en een overzicht van alle verzonden facturen op https://www.scholtonline.com.",
}


def red_icon():
    x, y = imgui.get_cursor_screen_pos()
    imgui.get_window_draw_list().add_circle_filled(x + ICON_X + ICON_R, y + ICON_H / 2, ICON_R, RED, 16)
    imgui.dummy(ICON_COL, ICON_H)


def cell(text, right):
    if right:
        pad = imgui.get_content_region_available().x - imgui.calc_text_size(text).x
        imgui.dummy(max(0, pad), 0)
        imgui.same_line(0, 0)
    imgui.text(text)


def grid(name, widths, rows, right=(), pad_y=3, flags=imgui.TABLE_NO_PAD_OUTER_X):
    """Rows of (icon, cells). widths: fixed sizes, None for the stretching column. right: cell indexes aligned right."""
    imgui.push_style_var(imgui.STYLE_CELL_PADDING, (0, pad_y))
    if not imgui.begin_table(name, len(widths), flags):
        imgui.pop_style_var()
        return
    for w in widths:
        if w is None:
            imgui.table_setup_column('', imgui.TABLE_COLUMN_WIDTH_STRETCH, 1.0)
        else:
            imgui.table_setup_column('', imgui.TABLE_COLUMN_WIDTH_FIXED, w)
    for icon, cells in rows:
        imgui.table_next_row()
        imgui.table_next_column()
        if icon:
            red_icon()
        for i, text in enumerate(cells):
            imgui.table_next_column()
            if text:
                cell(text, i in right)
    imgui.end_table()
    imgui.pop_style_var()


def rule():
    x, y = imgui.get_cursor_screen_pos()
    imgui.dummy(PAGE_W, RULE_H)
    imgui.get_window_draw_list().add_rect_filled(x + 38, y, x + 760, y + RULE_H, RULE_COL)


def fee_header():
    """The header bar is also the switch that opens and closes the fee rows."""
    imgui.dummy(40, 0)
    imgui.same_line(0, 0)
    clicked = imgui.invisible_button("fees", 718, FEE_HEAD_H)
    x0, y0 = imgui.get_item_rect_min()
    x1, y1 = imgui.get_item_rect_max()
    draw_list = imgui.get_window_draw_list()
    draw_list.add_rect_filled(x0, y0, x1, y1, HEAD_BG)
    for label, at in (("Omschrijving", 8), ("Tarief", 436), ("Bedrag", 524), ("BTW", 596), ("Totaal", 676)):
        draw_list.add_text(x0 + at, y0 + 3, INK, label)
    if clicked:
        STATE["fees_open"] = not STATE["fees_open"]


def fee_rows():
    """Each fee is a title row (icon) and a detail row, plus a total row when it has one."""
    rows = []
    for fee in STATE["fees"]:
        rows.append((True, [fee["title"]]))
        rows.append((False, [fee.get("sub", ""), fee.get("qty", ""), "m³" if fee.get("qty") else "", "",
                             fee.get("tariff", ""), "", fee.get("amount", ""), "", fee.get("vat", "")]))
        if fee.get("total"):
            rows.append((False, [""] * 9 + [fee["total"]]))
    grid("fee_rows", FEE_WIDTHS, rows, FEE_RIGHT, pad_y=1, flags=imgui.TABLE_NO_PAD_OUTER_X | imgui.TABLE_NO_CLIP)


def draw():
    imgui.push_style_color(imgui.COLOR_WINDOW_BACKGROUND, *PAPER)
    imgui.push_style_color(imgui.COLOR_TEXT, *INK)
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0, 0))
    x, y = imgui.get_cursor_screen_pos()
    imgui.get_window_draw_list().add_rect_filled(x, y, x + SIZE[0], y + SIZE[1], PAPER)

    # letterhead
    imgui.dummy(ICON_COL, 0)
    imgui.same_line(0, 0)
    imgui.text_colored("SCHOLT", *RED)
    imgui.same_line(0, 0)
    imgui.text("energy")
    imgui.dummy(0, HEADER_GAP)

    grid("address", [ICON_COL, None, 110, RIGHT_MARGIN], [
        (True, ["Bedrijfsnaam B.V.", "FACTUUR"]),
        (True, ["Straatnaam 1", "GAS"]),
        (False, ["1234 AB Plaatsnaam", ""]),
        (False, ["Nederland", ""]),
    ], right={1})
    imgui.dummy(0, ADDRESS_GAP)

    grid("info", [ICON_COL, 107, 314, 100, 190, RIGHT_MARGIN], [
        (True, ["Aansluitadres", "", "Factuurnummer", "2021000000"]),
        (False, ["Straatnaam 1", "", "Dagtekening", "01-11-2021"]),
        (False, ["1234 AB Plaatsnaam", "", "Vervaldatum", "05-11-2021"]),
        (True, ["EAN-code", "870000000000000000", "Contractnummer", "C000000"]),
        (True, ["Periode", "01-09-2021 tot 01-10-2021", "Klantnummer", "K00000000"]),
    ], right={3})
    imgui.dummy(0, INFO_GAP)

    fee_header()
    if STATE["fees_open"]:
        imgui.dummy(0, FEE_TOP_GAP)
        fee_rows()
    imgui.dummy(0, SUM_GAP)

    rule()
    imgui.dummy(0, SUM_GAP)
    grid("sums", FEE_WIDTHS, [
        (False, [""] * 9 + ["31.309,71"]),
        (True, ["Voorlopige factuur 01-10-2021 tot 01-11-2021"] + [""] * 7 + ["21%", "47.452,83"]),
        (True, ["Voorlopige factuur 01-09-2021 tot 01-10-2021 reeds gefactureerd"] + [""] * 7 + ["21%", "-32.799,47"]),
    ], FEE_RIGHT, pad_y=1, flags=imgui.TABLE_NO_PAD_OUTER_X | imgui.TABLE_NO_CLIP)
    imgui.dummy(0, SUM_GAP)
    rule()
    imgui.dummy(0, SUM_GAP)

    grid("totals", [ICON_COL, 402, 186, 35, 88, RIGHT_MARGIN], [
        (False, ["", "Totaal bedrag exclusief BTW", "", "45.963,07"]),
        (False, ["", "BTW 21% over 45.963,07", "", "9.652,24"]),
        (False, ["", "Totaal bedrag inclusief BTW", "", "55.615,31"]),
    ], right={2, 3})

    imgui.dummy(0, NOTE_GAP)
    imgui.dummy(147, 0)
    imgui.same_line(0, 0)
    imgui.push_text_wrap_pos(669)
    imgui.text_wrapped(STATE["note"])
    imgui.pop_text_wrap_pos()

    imgui.dummy(0, FOOT_GAP)
    x, y = imgui.get_cursor_screen_pos()
    imgui.dummy(0, FOOT_BOX_H)
    imgui.get_window_draw_list().add_rect(x + 178, y, x + 667, y + FOOT_BOX_H, ORANGE)

    imgui.pop_style_var(2)
    imgui.pop_style_color(2)
