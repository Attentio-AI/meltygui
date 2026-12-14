import meltygui_imgui as imgui

TITLE = "Invoice"
SIZE = (912, 1283)

HOST_PAD = 8                        # the host window's own padding
PAGE_LEFT = 52                      # body text edge
PAGE_RIGHT = SIZE[0] - PAGE_LEFT    # rules and grids end here
PAGE_TOP_GAP = 37                   # space above the date line
ROW_H = 15                          # label rows
PARTY_ROW_H = 21                    # seller, buyer and recipient rows are looser
SECTION_GAP = 0                     # extra space above a section title
PARTY_GAP = 6                      # extra space above a party title
MASTHEAD_GAP = 8
LOGO_W, LOGO_H = 267, 85
QR_SIZE = 115

RULE_GREY = (0.55, 0.55, 0.55, 1.0)
INK = (0.1, 0.1, 0.1, 1.0)
PAPER = (0.97, 0.97, 0.96, 1.0)
LOGO_RED = (0.93, 0.27, 0.2, 1.0)
QR_GREY = (0.86, 0.86, 0.86, 1.0)
FOOTER_PINK = (0.98, 0.6, 0.55, 1.0)
FOOTER_YELLOW = (1.0, 0.98, 0.0, 1.0)
WHITE = (1.0, 1.0, 1.0, 1.0)

# Column left edges as measured on the original. A grid runs to PAGE_RIGHT unless told otherwise.
PARTY_COLS = (52, 150, 359, 444, 545, 627, 676, 745)
PLACE_COLS = (52, 150, 359, 444, 500, 627)
EMAIL_COLS = (52, 150, 359, 444)
NAME_COLS = (52, 353, 448)
SELLER_NAME_COLS = (52, 448)
ADDRESS_COLS = (52, 150)
LINE_COLS = (52, 150, 380, 524, 624, 745)
TOTAL_COLS = (52, 146, 221, 296, 572, 727)
GST_COLS = (52, 144, 193)
TAX_COLS = (52, 100, 193, 360, 452, 640)
VALUE_COLS = (52, 392)
PAYMENT_COLS = (52, 163)
DATE_COLS = (52, 560, 815)

STATE = {
    "show_shipment": True,
    "show_recipient": True,
    "buyer_address": "COMPANY ADDRESS",
    "payment_terms": "As per contract terms",
    "lines": [
        {"no": "1/", "description": "[Description of Service]", "hsn": "Yes  XXXXXX",
         "qty": "1", "uom": "UNITS", "price": "2,360.00"},
    ],
}


def _u32(col):
    r, g, b, a = col
    return (int(a * 255) << 24) | (int(b * 255) << 16) | (int(g * 255) << 8) | int(r * 255)


def rule():
    x, y = imgui.get_cursor_screen_pos()
    imgui.get_window_draw_list().add_rect_filled(x, y, x + PAGE_RIGHT - PAGE_LEFT, y + 1, _u32(RULE_GREY))
    imgui.dummy(PAGE_RIGHT - PAGE_LEFT, 1)


def section(title, gap=SECTION_GAP):
    imgui.dummy(0, gap)
    imgui.text(title)
    rule()


def right(text):
    gap = imgui.get_content_region_available_width() - imgui.calc_text_size(text).x
    if gap > 0:
        imgui.indent(gap)
    imgui.text(text)
    if gap > 0:
        imgui.unindent(gap)


def put(cell):
    if cell is None or cell == "":
        return
    if callable(cell):
        cell()
    elif isinstance(cell, tuple):
        mode, text = cell
        if mode == "right":
            right(text)
        else:
            imgui.text_wrapped(text)
    else:
        imgui.text(cell)


def grid(name, cols, rows, row_h=ROW_H, end=PAGE_RIGHT):
    if imgui.begin_table(name, len(cols), imgui.TABLE_NONE):
        for left, right_edge in zip(cols, cols[1:] + (end,)):
            imgui.table_setup_column("", imgui.TABLE_COLUMN_WIDTH_FIXED, right_edge - left)
        for row in rows:
            imgui.table_next_row(0, row_h)
            for cell in row:
                imgui.table_next_column()
                put(cell)
        imgui.end_table()


def logo():
    imgui.dummy(LOGO_W, LOGO_H)
    x, y = imgui.get_item_rect_min()
    imgui.get_window_draw_list().add_text(x + 4, y + 30, _u32(LOGO_RED), "kyndryl")


def masthead_labels():
    imgui.text("INVOICE")
    for label in ("Number:", "Issue date:", "Tax schema:", "Supply type:"):
        imgui.text(label)


def masthead_values():
    imgui.dummy(0, 22)
    for value in ("XXXXXXXXXX", "23/07/2023", "GST", "Business to Business"):
        imgui.text(value)


def irn_block():
    grid("irn", (52, 137), [
        ["IRN:", "XXXXXXXXXXXXXXXXXXXXXXXXXXXX"],
        ["Status:", "ACT"],
        ["AckNo:", "XXXXXXXXXXXXXXX"],
        ["AckDt:", "2023-07-26 13:18:00"],
    ], row_h=18, end=715)


def qr_code():
    imgui.dummy(QR_SIZE, QR_SIZE)
    x, y = imgui.get_item_rect_min()
    imgui.get_window_draw_list().add_rect_filled(x, y, x + QR_SIZE, y + QR_SIZE, _u32(QR_GREY))


def footers():
    draw = imgui.get_window_draw_list()
    ox, oy = imgui.get_window_position()
    draw.add_rect_filled(ox + 10, oy + 1226, ox + 305, oy + 1273, _u32(FOOTER_PINK))
    draw.add_text(ox + 16, oy + 1232, _u32(WHITE), "New Invoice Layout*")
    draw.add_text(ox + 16, oy + 1252, _u32(WHITE), "Kyndryl Invoicing Standardization Program")
    draw.add_rect_filled(ox + 678, oy + 1221, ox + 902, oy + 1273, _u32(FOOTER_YELLOW))
    draw.add_text(ox + 690, oy + 1240, _u32(INK), "Illustrative Sample*")


def party_block(title, name_cols, name, address, locality, place=None, email=None):
    section(title, PARTY_GAP)
    imgui.text("GSTIN: XXXXXXXXXXXXXXXX (XXXXXXXXXX)")
    grid(f"{title} name", name_cols, name, row_h=PARTY_ROW_H)
    grid(f"{title} address", ADDRESS_COLS, [["Address:", ("wrap", address)]])
    grid(f"{title} locality", PARTY_COLS, locality, row_h=PARTY_ROW_H)
    if place:
        grid(f"{title} place", PLACE_COLS, [place], row_h=PARTY_ROW_H)
    if email:
        grid(f"{title} email", EMAIL_COLS, [["", "", "E-mail:", email]], row_h=PARTY_ROW_H)


def body():
    imgui.dummy(0, PAGE_TOP_GAP)
    grid("date", DATE_COLS, [["", ("right", "Date: 29/07/2023 13:18:01"), "Page 1"]], row_h=0)
    grid("masthead", (52, 431, 594), [[logo, masthead_labels, masthead_values]], row_h=0)
    imgui.dummy(0, MASTHEAD_GAP)

    section("Invoice information")
    grid("info", VALUE_COLS, [
        ["Version:", "1.1"],
        ["The tax liability is paid by reverse charge:", "NO"],
    ])
    section("Invoice references")
    grid("refs", VALUE_COLS, [
        ["Billing period start date:", "01/07/2023"],
        ["Billing period end date:", "31/07/2023"],
        ["Reference contract number:", "XXX-XXXXXXX"],
    ])
    if STATE["show_shipment"]:
        section("Shipment information")
        grid("shipment", VALUE_COLS, [["Country code:", "INDIA"]])

    party_block(
        "Seller", SELLER_NAME_COLS,
        [["Registered name: Kyndryl Solutions Private Limited", "Trade name: Kyndryl Solutions Private Limited"]],
        "Ground floor, DLF Building 8 Tower A, DLF Cyber City Phase II",
        [["Locality:", "Gurugram", "Postcode:", "122002", "State code:", "6", "State:", "HARYANA"]],
        email="AR.India@kyndryl.com",
    )
    party_block(
        "Buyer", NAME_COLS,
        [["Registered name: COMPANY NAME", "Trade name:", "COMPANY NAME"]],
        STATE["buyer_address"],
        [["Locality:", "[CITY]", "Postcode:", "XXXXXX", "State code:", "XX", "State:", "[STATE]"]],
        place=["", "", "", "", ("right", "Place of supply:"), "X"],
        email="RAVI KUMAR B@KYNDRYL.COM",
    )

    if STATE["show_recipient"]:
        section("Recipient", PARTY_GAP)
        imgui.dummy(0, 16)
        grid("recipient name", NAME_COLS, [["Registered name: COMPANY NAME", "Trade name:", "COMPANY NAME"]], row_h=PARTY_ROW_H)
        grid("recipient address", ADDRESS_COLS, [["Address:", "COMPANY ADDRESS"]])
        grid("recipient locality", PARTY_COLS, [["Locality:", "[CITY]", "Postcode:", "XXXXXX", "State code:", "XX", "State:", "[STATE]"]], row_h=PARTY_ROW_H)

    section("Payments", PARTY_GAP)
    grid("payments", PAYMENT_COLS, [["Payment terms:", STATE["payment_terms"]]])

    section("Invoice lines", PARTY_GAP)
    grid("line head", LINE_COLS, [[
        ("wrap", "Line number/ Product code"), "Description", ("wrap", "Serv HSN code/ Barcode"),
        "Quantity", "UoM", ("right", "Unit price"),
    ]])
    rule()
    grid("lines", LINE_COLS, [
        [line["no"], ("wrap", line["description"]), line["hsn"], line["qty"], line["uom"], ("right", line["price"])]
        for line in STATE["lines"]
    ])

    imgui.dummy(0, 12)
    imgui.text("Line monetary information")
    grid("totals head", TOTAL_COLS, [["Total amount", "", "Discount", "", "Tax base", "Line total amount"]])
    rule()
    grid("totals", TOTAL_COLS, [[("right", "2,000.00"), "", ("right", "0.00"), "", "2,000.00", ("right", "2,360.00")]])
    imgui.dummy(0, 12)
    grid("gst pct", GST_COLS, [["", "GST %:", "18.00"]])
    grid("tax", TAX_COLS, [["", "IGST payable:", "0.00 (18.00%)", "CGST payable:", "180.00 (9.00%)",
                            "SGST payable: 180.00 (9.00%)"]])

    imgui.dummy(0, 62)
    grid("irn and qr", (52, 726), [[irn_block, qr_code]], row_h=0)
    footers()


def draw():
    # The paper: the ink is dark, so the page behind it is painted light.
    left, top = imgui.get_window_position()
    imgui.get_window_draw_list().add_rect_filled(left, top, left + SIZE[0], top + SIZE[1], _u32(PAPER))
    imgui.push_style_color(imgui.COLOR_TEXT, *INK)
    imgui.push_style_var(imgui.STYLE_CELL_PADDING, (0, 0))
    imgui.indent(PAGE_LEFT - HOST_PAD)
    try:
        body()
    finally:
        imgui.unindent(PAGE_LEFT - HOST_PAD)
        imgui.pop_style_var()
        imgui.pop_style_color()
