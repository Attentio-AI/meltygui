import meltygui_imgui as imgui

TITLE = "Tax invoice"
SIZE = (829, 1227)

STATE = {
    "payment_open": True,
    "lines": [
        ("1", ("Website update", "HSN/SAC: 998314"), "1 NOS", "Rs. 8,000.00", "-", "Rs. 8,000.00",
         "18%", "Rs. 720.00", "Rs. 720.00", "Rs. 9,440.00"),
        ("2", ("Computer maintenance, per visit", "HSN/SAC: 998713"), "4 NOS", "Rs. 1,500.00", "-", "Rs. 6,000.00",
         "18%", "Rs. 540.00", "Rs. 540.00", "Rs. 7,080.00"),
    ],
    "words": "Rupees Sixteen Thousand Five Hundred Twenty Only",
    "row_pad": 8.0,
}

# Page text
COMPANY = ["Shop 4, Main Market, Pune", "Maharashtra (27) - 411001", "GSTIN: 27AAAAA0000A1Z5", "Phone: +91 00000 00000"]
COMPANY_NAME = "Your Business Name"
META = ["Invoice #: INV-0001/26-27", "Date: 15 Nov 2026", "Due date: 30 Nov 2026", "Place of supply: Maharashtra (27)"]
BILL_TO = ["12 Station Road, Pune", "Maharashtra (27) - 411002", "GSTIN: 27BBBBB0000B1Z5"]
REVERSE_CHARGE = "Whether tax is payable on reverse charge: No"
HEADINGS = ("#", "Item / HSN", "Qty", "Rate", "Disc", "Taxable", "GST%", "CGST", "SGST", "Amount")
TOTALS = [("Taxable value", "Rs. 14,000.00"), ("CGST", "Rs. 1,260.00"), ("SGST", "Rs. 1,260.00"),
          ("Total payable", "Rs. 16,520.00")]
PAYMENT_HEADING = "PAYMENT DETAILS"
PAYMENT = ["Account name: Your Business Name", "Account no: 000000000000", "IFSC: ABCD0000000"]
NOTES_HEADING = "NOTES"
NOTES = "Thank you for your business."
TERMS_HEADING = "TERMS & CONDITIONS"
TERMS = "Payment due within 15 days of the invoice date."
SIGN_NAME = "For Your Business Name"
SIGN_LINE = "Authorized Signatory"
FOOTER_NOTE = "This is a computer-generated invoice."

# Table: (alignment, width) per column, the widths of the original's cells
COLUMNS = [("center", 32.3), ("left", 161.5), ("right", 76.7), ("right", 79.9), ("right", 80.0),
           ("right", 79.9), ("right", 48.4), ("right", 80.0), ("right", 79.9), ("right", 92.3)]
HEADER_H = 25.8
HEADER_FILL = (0.90, 0.90, 0.91, 1.0)
HEADER_TEXT = (0.10, 0.10, 0.12, 1.0)
CELL_TOP = 4.0          # gap from a row's top to its text
TABLE_SCALE = 0.85      # the original's table text is smaller than the page text
TABLE_LINE_GAP = 1.4    # item spacing y in the table: a 12.4 px pitch at that scale
CELL_PAD = 7.0          # text to cell edge

# Page spacing, measured from the original (pixels)
PAGE_PAD = 8.0          # window padding: the page margin
HEADER_SPLIT = 631.0    # the header's left block ends here, the right block starts after it
NAME_TOP = 19.0
NAME_SCALE = 1.6
TITLE_SCALE = 1.8
BADGE_TOP = 0.0
BADGE_SIZE = (178.7, 17.6)
BADGE_FILL = (0.98, 0.95, 0.84, 1.0)
BADGE_TEXT = (0.55, 0.42, 0.15, 1.0)
TEXT_COLOR = (1.0, 1.0, 1.0, 1.0)
LINE_GAP = 1.7          # item spacing for body lines: a 14.7 px pitch
META_SCALE = 0.8        # the original's meta lines are narrower than the page font
META_GAP = 5.8          # invoice meta lines: a 16.2 px pitch at that scale
TOTAL_GAP = 7.9         # totals rows: a 20.9 px pitch
HEADING_GAP = 6.1       # a heading sits above its text with this much more room
BILL_TO_GAP = 20.7
BILL_TO_INDENT = 15.5
REVERSE_INDENT = 12.0
REVERSE_GAP = 31.7
TABLE_GAP = 18.7
TOTALS_GAP = 6.3
TOTALS_INDENT = 480.9
TOTAL_LABEL_W = 230.0
WORDS_GAP = 3.7
PAYMENT_GAP = 6.6
NOTES_GAP = 9.6
TERMS_GAP = 9.1
FOOTER_SPLIT = 625.0
FOOTER_NOTE_FROM_BOTTOM = 23.7   # the footnote's top, measured up from the page's bottom margin
SIGN_FROM_BOTTOM = 150.8
SIGN_INDENT = 8.5
SIGN_LINE_GAP = 108.7
SIGN_LINE_INDENT = 9.7
FOOTER_NOTE_INDENT = 2.0


def big(text, scale):
    imgui.set_window_font_scale(scale)
    imgui.text(text)
    imgui.set_window_font_scale(1.0)


def right_text(text, pad=0.0):
    free = imgui.get_content_region_available().x - imgui.calc_text_size(text).x - pad
    if free > 0:
        imgui.dummy(free, 0)
        imgui.same_line(0, 0)
    imgui.text(text)


def lines(texts, gap=LINE_GAP):
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, gap))
    for text in texts:
        imgui.text(text)
    imgui.pop_style_var()


def heading(text):
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, HEADING_GAP))
    imgui.text(text)
    imgui.pop_style_var()


def cell(value, column, bottom=0.0):
    """One table cell: its lines, aligned in the column, wrapped at the column edge."""
    align = COLUMNS[column][0]
    texts = (value,) if isinstance(value, str) else value
    imgui.dummy(0, CELL_TOP)
    avail = imgui.get_column_width(column)
    edge = imgui.get_cursor_screen_pos().x + avail
    for text in texts:
        free = avail - imgui.calc_text_size(text).x
        offset = {"center": free / 2, "right": free - CELL_PAD}.get(align, CELL_PAD)
        if offset > 0:
            imgui.dummy(offset, 0)
            imgui.same_line(0, 0)
        imgui.push_text_wrap_pos(edge)
        imgui.text(text)
        imgui.pop_text_wrap_pos()
    if bottom:
        imgui.dummy(0, bottom)


def header_band():
    imgui.columns(2, "header", False)
    imgui.set_column_width(0, HEADER_SPLIT - PAGE_PAD)
    imgui.dummy(0, NAME_TOP)
    big(COMPANY_NAME, NAME_SCALE)
    lines(COMPANY)
    imgui.next_column()
    imgui.dummy(0, BADGE_TOP)
    pos = imgui.get_cursor_screen_pos()
    badge_w, badge_h = BADGE_SIZE
    label = "ORIGINAL FOR RECIPIENT"
    draw = imgui.get_window_draw_list()
    draw.add_rect_filled(pos.x, pos.y, pos.x + badge_w, pos.y + badge_h, BADGE_FILL)
    draw.add_text(pos.x + (badge_w - imgui.calc_text_size(label).x) / 2, pos.y + 2, BADGE_TEXT, label)
    imgui.dummy(badge_w, badge_h)
    imgui.set_window_font_scale(TITLE_SCALE)
    right_text("TAX INVOICE")
    imgui.set_window_font_scale(1.0)
    imgui.set_window_font_scale(META_SCALE)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, META_GAP))
    for text in META:
        right_text(text)
    imgui.pop_style_var()
    imgui.set_window_font_scale(1.0)
    imgui.columns(1)


def bill_to():
    imgui.dummy(0, BILL_TO_GAP)
    imgui.indent(BILL_TO_INDENT)
    imgui.text("BILL TO")
    imgui.text("Customer Name")
    lines(BILL_TO)
    imgui.unindent(BILL_TO_INDENT)


def reverse_charge():
    imgui.dummy(0, REVERSE_GAP)
    imgui.indent(REVERSE_INDENT)
    imgui.text(REVERSE_CHARGE)
    imgui.unindent(REVERSE_INDENT)
    imgui.dummy(0, TABLE_GAP)


def table():
    imgui.set_window_font_scale(TABLE_SCALE)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, TABLE_LINE_GAP))
    imgui.columns(len(COLUMNS), "items", False)
    for i, (_, width) in enumerate(COLUMNS):
        imgui.set_column_width(i, width)
    head_bottom = HEADER_H - CELL_TOP - imgui.get_text_line_height()
    for i, label in enumerate(HEADINGS):
        pos = imgui.get_cursor_screen_pos()
        imgui.get_window_draw_list().add_rect_filled(
            pos.x, pos.y, pos.x + imgui.get_column_width(i), pos.y + HEADER_H, HEADER_FILL)
        imgui.push_style_color(imgui.COLOR_TEXT, *HEADER_TEXT)
        cell(label, i, head_bottom)
        imgui.pop_style_color()
        imgui.next_column()
    for row in STATE["lines"]:
        for i, value in enumerate(row):
            cell(value, i, STATE["row_pad"])
            imgui.next_column()
    imgui.columns(1)
    imgui.pop_style_var()
    imgui.set_window_font_scale(1.0)


def totals():
    imgui.dummy(0, TOTALS_GAP)
    imgui.indent(TOTALS_INDENT)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, TOTAL_GAP))
    imgui.columns(2, "totals", False)
    imgui.set_column_width(0, TOTAL_LABEL_W)
    for label, value in TOTALS:
        imgui.text(label)
        imgui.next_column()
        right_text(value, 2.0)
        imgui.next_column()
    imgui.columns(1)
    imgui.pop_style_var()
    imgui.unindent(TOTALS_INDENT)


def payment_block():
    """The heading is a button: a click folds the three payment lines away."""
    imgui.dummy(0, PAYMENT_GAP)
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, HEADING_GAP))
    pos = imgui.get_cursor_screen_pos()
    width = imgui.calc_text_size(PAYMENT_HEADING).x
    if imgui.invisible_button("payment_toggle", width, imgui.get_text_line_height()):
        STATE["payment_open"] = not STATE["payment_open"]
    imgui.get_window_draw_list().add_text(pos.x, pos.y, TEXT_COLOR, PAYMENT_HEADING)
    imgui.pop_style_var()
    if STATE["payment_open"]:
        lines(PAYMENT)


def footer():
    avail = imgui.get_content_region_available().y
    imgui.columns(2, "footer", False)
    imgui.set_column_width(0, FOOTER_SPLIT - PAGE_PAD)
    imgui.dummy(0, max(0.0, avail - FOOTER_NOTE_FROM_BOTTOM))
    imgui.indent(FOOTER_NOTE_INDENT)
    imgui.text(FOOTER_NOTE)
    imgui.unindent(FOOTER_NOTE_INDENT)
    imgui.next_column()
    imgui.dummy(0, max(0.0, avail - SIGN_FROM_BOTTOM))
    imgui.indent(SIGN_INDENT)
    imgui.text(SIGN_NAME)
    imgui.dummy(0, SIGN_LINE_GAP)
    imgui.indent(SIGN_LINE_INDENT)
    imgui.text(SIGN_LINE)
    imgui.unindent(SIGN_LINE_INDENT + SIGN_INDENT)
    imgui.columns(1)


def draw():
    header_band()
    bill_to()
    reverse_charge()
    table()
    totals()
    imgui.dummy(0, WORDS_GAP)
    imgui.text_wrapped("Amount in words: " + STATE["words"])
    payment_block()
    imgui.dummy(0, NOTES_GAP)
    heading(NOTES_HEADING)
    lines([NOTES])
    imgui.dummy(0, TERMS_GAP)
    heading(TERMS_HEADING)
    lines([TERMS])
    footer()
