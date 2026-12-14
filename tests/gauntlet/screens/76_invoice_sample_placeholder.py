import meltygui_imgui as imgui

TITLE = "Invoice"
SIZE = (734, 550)

PAD = 10                          # window padding, top and left
LINE_GAP = 5                      # vertical item spacing: text lines 18 px apart
TITLE_X = 348                     # the title sits right of centre
TABLE_INDENT = 53                 # the tables start at x 63
CELL_PADDING = (8, 7)             # a table row is 27 px tall
HEADER_FILL = (0.86, 0.86, 0.86, 1.0)
BAR_HEIGHT = 4                    # drag bar between the header and the tables
TAX_PERCENT = 10
ITEM_WEIGHTS = (270, 90, 150, 150)  # stretch weights: the tables fill the window width
TOTAL_WEIGHTS = (510, 150)          # subtotal rows span the first three columns

# Gaps between text blocks, in px from the bottom of one line to the top of the next (see the dummy calls).
TITLE_TO_INFO = 27
BLOCK_GAP = 13
FOOTER_GAP = 16

STATE = {
    "show_sender": True,
    "split": 0.0,                 # extra room above the bar between header and tables; dragged with the bar
    "items": [                    # (name, quantity, unit price): one table row each
        ("Website design", 1, 100000),
        ("Domain registration", 1, 3000),
        ("Server setup", 1, 15000),
        ("Maintenance (3 months)", 1, 30000),
        ("Extra page", 3, 8000),
    ],
}


def yen(amount):
    return f"¥{amount:,}"


def cell_right(text):
    """Right-aligns text in the current table cell."""
    width = imgui.calc_text_size(text).x
    imgui.set_cursor_pos_x(imgui.get_cursor_pos_x() + imgui.get_content_region_available().x - width)
    imgui.text(text)


def item_table(items):
    if imgui.begin_table("items", 4, imgui.TABLE_BORDERS):
        for weight, label in zip(ITEM_WEIGHTS, ("Item", "Qty", "Unit price", "Amount")):
            imgui.table_setup_column(label, imgui.TABLE_COLUMN_WIDTH_STRETCH, weight)
        imgui.table_headers_row()
        for name, quantity, unit in items:
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.text(name)
            imgui.table_next_column()
            cell_right(str(quantity))
            imgui.table_next_column()
            cell_right(yen(unit))
            imgui.table_next_column()
            cell_right(yen(quantity * unit))
        imgui.end_table()


def total_table(items):
    subtotal = sum(quantity * unit for _, quantity, unit in items)
    tax = subtotal * TAX_PERCENT // 100
    rows = (("Subtotal", subtotal), (f"Tax ({TAX_PERCENT}%)", tax), ("Total", subtotal + tax))
    if imgui.begin_table("totals", 2, imgui.TABLE_BORDERS):
        for weight in TOTAL_WEIGHTS:
            imgui.table_setup_column("", imgui.TABLE_COLUMN_WIDTH_STRETCH, weight)
        for label, amount in rows:
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.text(label)
            imgui.table_next_column()
            cell_right(yen(amount))
        imgui.end_table()


def draw():
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (PAD, PAD))
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, LINE_GAP))
    imgui.push_style_var(imgui.STYLE_CELL_PADDING, CELL_PADDING)

    imgui.set_cursor_pos_x(TITLE_X)
    imgui.text("Invoice")
    imgui.same_line(600)
    _, STATE["show_sender"] = imgui.checkbox("Sender", STATE["show_sender"])

    imgui.dummy(0, TITLE_TO_INFO)
    imgui.text("Issue date: 2025-04-26")
    imgui.text("Invoice no.: INV-20250426-001")
    imgui.dummy(0, BLOCK_GAP)
    if STATE["show_sender"]:
        imgui.text("Sample Co., Ltd.")
        imgui.text("123-4567 Chiyoda, Tokyo, Sample 1-2-3")
        imgui.text("TEL: 03-0000-0000")
        imgui.text("Contact: Taro Sample")
        imgui.dummy(0, BLOCK_GAP)
    imgui.text("Bill to: Client Co., Ltd.")

    # The bar is the top edge of the body pane: dragging it moves the pane's top and so its size.
    imgui.dummy(0, STATE["split"])
    imgui.invisible_button("split", imgui.get_content_region_available().x, BAR_HEIGHT)
    if imgui.is_item_active():
        STATE["split"] = max(0.0, STATE["split"] + imgui.get_io().mouse_delta.y)

    # The body pane fills the rest of the page: the tables and footer, with no padding above them.
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (PAD, 0))
    with imgui.begin_child("body", 0, 0, False):
        imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (8, 0))  # the two tables touch
        imgui.indent(TABLE_INDENT)
        imgui.push_style_color(imgui.COLOR_TABLE_HEADER_BACKGROUND, *HEADER_FILL)
        item_table(STATE["items"])
        imgui.pop_style_color()
        total_table(STATE["items"])
        imgui.unindent(TABLE_INDENT)
        imgui.pop_style_var()

        imgui.dummy(0, FOOTER_GAP)
        imgui.text("Due date: 2025-05-31")
        imgui.text("Bank: Sample Bank, Head Office, ordinary 0000000, Sample Co., Ltd.")
    imgui.pop_style_var()

    imgui.pop_style_var(3)
