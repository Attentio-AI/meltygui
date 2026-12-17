import meltygui_imgui as imgui

TITLE = "Accounts"              # what the screen is
SIZE = (1000, 720)             # the window it is designed for

STATE = {
    "density": "regular",      # "compact", "regular" or "roomy": every padding, rounding and control size
    "borders": True,           # frames and panels draw their border
    "show_transfer": True,     # the transfer form beside the activity panel
    "tab": "Activity",         # the activity panel's tab: "Activity" or "Scheduled"
    "rows": 12,                # transactions shown in the table
    "from_account": 0,
    "to_account": 1,
    "amount": 850.0,
    "memo": "June rent, second half",
    "notice": (
        "Transfers between your own accounts are instant. Payments to other banks take one to two business days "
        "and may carry a fee. Check your daily limit before you send, and keep the memo short so it fits on the "
        "statement line of the receiving bank."
    ),
    "transactions": [
        ("Dec 14", "Harbour Coffee Co.", "Dining", -6.40),
        ("Dec 14", "Payroll, Valine Ltd", "Income", 3240.00),
        ("Dec 13", "Northgate Water", "Utilities", -54.10),
        ("Dec 12", "Transfer to Savings", "Transfer", -500.00),
        ("Dec 12", "Lindqvist Books", "Shopping", -38.75),
        ("Dec 11", "Metro Transit, monthly", "Travel", -96.00),
        ("Dec 10", "Green Grocer", "Groceries", -72.18),
        ("Dec 9", "Refund, Arden Air", "Travel", 212.40),
        ("Dec 8", "Fjord Streaming", "Subscriptions", -15.99),
        ("Dec 7", "Cafe Lumen", "Dining", -18.50),
        ("Dec 6", "Hardware and Tools", "Home", -129.00),
        ("Dec 5", "Interest, Savings", "Income", 4.82),
        ("Dec 4", "Pharmacy, Elm Street", "Health", -23.60),
        ("Dec 3", "Rent, June share", "Housing", -850.00),
    ],
    "scheduled": [
        ("Northgate Water", "Dec 18", -54.10),
        ("Metro Transit pass", "Dec 20", -96.00),
        ("Credit card minimum", "Jan 04", -35.00),
        ("Savings auto-transfer", "Jan 01", -500.00),
    ],
}

# Fonts: the screen runs in the default font when none are loaded (see face).
FONTS = {"title": ("sans-bold", 20), "amount": ("mono-bold", 20)}
FONT = {}

DENSITIES = ["compact", "regular", "roomy"]
# One row per density. Each key is a style value pushed for the whole page.
DENSITY = {
    "compact": {"window_pad": (10, 8), "item_space": (6, 4), "frame_pad": (6, 2), "cell_pad": (6, 1),
                "card_pad": (10, 6), "rounding": 3, "scrollbar": 12, "grab": 8, "card_h": 70, "gap": 8,
                "memo_h": 56, "button_align": (0.5, 0.5)},
    "regular": {"window_pad": (14, 12), "item_space": (8, 6), "frame_pad": (8, 4), "cell_pad": (8, 2),
                "card_pad": (14, 10), "rounding": 6, "scrollbar": 14, "grab": 10, "card_h": 86, "gap": 12,
                "memo_h": 72, "button_align": (0.5, 0.5)},
    "roomy": {"window_pad": (18, 16), "item_space": (12, 10), "frame_pad": (12, 7), "cell_pad": (10, 4),
              "card_pad": (18, 14), "rounding": 10, "scrollbar": 16, "grab": 12, "card_h": 106, "gap": 16,
              "memo_h": 90, "button_align": (0.5, 0.5)},
}

ACCOUNTS = ["Checking ...4821", "Savings ...0937", "Credit card ...5516"]
CARDS = (
    ("Checking", "$4,812.36", "Available now, 2 pending"),
    ("Savings", "$18,240.00", "Earning 3.10% APY"),
    ("Credit card", "$1,236.48", "Statement closes Dec 28"),
)
TABS = ("Activity", "Scheduled")
TOOLBAR = ("New transfer", "Export CSV", "Statements", "Dispute a charge")

TRANSFER_W = 300               # the transfer form's width; the activity panel takes the rest
DATE_W, CATEGORY_W, AMOUNT_W, DUE_W = 84, 124, 104, 96

CARD_BG = (0.14, 0.18, 0.26, 1.0)
PANEL_BG = (0.11, 0.14, 0.20, 1.0)
ACCENT = (0.27, 0.56, 0.96, 1.0)
ACCENT_HOVER = (0.38, 0.65, 1.0, 1.0)
FLAT_HOVER = (0.20, 0.26, 0.36, 1.0)
FLAT_ACTIVE = (0.24, 0.31, 0.42, 1.0)
GAIN = (0.46, 0.84, 0.56, 1.0)
LOSS = (0.95, 0.52, 0.47, 1.0)
NO_FILL = (0.0, 0.0, 0.0, 0.0)


class face:                    # with face("title"): imgui.text("Heading")
    def __init__(self, name):
        self.font = FONT.get(name)

    def __enter__(self):
        if self.font is not None:
            imgui.push_font(self.font)

    def __exit__(self, *exc):
        if self.font is not None:
            imgui.pop_font()


def push_page_style(D):
    # Pushed once for the page: every child and control below reads these values.
    border = 1.0 if STATE["borders"] else 0.0
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, D["window_pad"])
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, D["item_space"])
    imgui.push_style_var(imgui.STYLE_FRAME_PADDING, D["frame_pad"])
    imgui.push_style_var(imgui.STYLE_FRAME_ROUNDING, D["rounding"])
    imgui.push_style_var(imgui.STYLE_CHILD_ROUNDING, D["rounding"])
    imgui.push_style_var(imgui.STYLE_FRAME_BORDERSIZE, border)
    imgui.push_style_var(imgui.STYLE_CHILD_BORDERSIZE, border)
    imgui.push_style_var(imgui.STYLE_SCROLLBAR_SIZE, D["scrollbar"])
    imgui.push_style_var(imgui.STYLE_GRAB_MIN_SIZE, D["grab"])
    imgui.push_style_var(imgui.STYLE_BUTTON_TEXT_ALIGN, D["button_align"])
    return 10


def flat_buttons_begin():
    # Toolbar buttons: no fill, no border, a tint on hover.
    imgui.push_style_color(imgui.COLOR_BUTTON, *NO_FILL)
    imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, *FLAT_HOVER)
    imgui.push_style_color(imgui.COLOR_BUTTON_ACTIVE, *FLAT_ACTIVE)
    imgui.push_style_var(imgui.STYLE_FRAME_BORDERSIZE, 0.0)
    imgui.push_style_var(imgui.STYLE_BUTTON_TEXT_ALIGN, (0.0, 0.5))
    return 3, 2


def flat_buttons_end(colors, vars_):
    imgui.pop_style_var(vars_)
    imgui.pop_style_color(colors)


def header():
    with face("title"):
        imgui.text("Accounts")
    imgui.text_disabled("Personal accounts, updated 14 Dec 2026 at 09:12")


def toolbar(D):
    colors, vars_ = flat_buttons_begin()
    for i, label in enumerate(TOOLBAR):
        if i:
            imgui.same_line()
        imgui.button(label)
    flat_buttons_end(colors, vars_)

    imgui.spacing()
    imgui.set_next_item_width(130)
    index = DENSITIES.index(STATE["density"]) if STATE["density"] in DENSITIES else 1
    _, index = imgui.combo("Density", index, DENSITIES)
    STATE["density"] = DENSITIES[index]
    imgui.same_line()
    _, STATE["borders"] = imgui.checkbox("Borders", STATE["borders"])
    imgui.same_line()
    _, STATE["show_transfer"] = imgui.checkbox("Transfer panel", STATE["show_transfer"])


def cards(D):
    avail = imgui.get_content_region_available().x
    width = (avail - 2 * D["gap"]) / 3
    imgui.push_style_color(imgui.COLOR_CHILD_BACKGROUND, *CARD_BG)
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, D["card_pad"])
    for i, (name, amount, note) in enumerate(CARDS):
        if i:
            imgui.same_line(0, D["gap"])
        with imgui.begin_child(f"card_{i}", width, D["card_h"], STATE["borders"]):
            imgui.text_disabled(name)
            with face("amount"):
                imgui.text(amount)
            imgui.text_disabled(note)
    imgui.pop_style_var(1)
    imgui.pop_style_color(1)


def transactions_table(D, height):
    rows = STATE["transactions"][: max(STATE["rows"], 0)]
    flags = imgui.TABLE_BORDERS_INNER_HORIZONTAL | imgui.TABLE_ROW_BACKGROUND | imgui.TABLE_SCROLL_Y
    width = imgui.get_content_region_available().x
    if imgui.begin_table("transactions", 4, flags, width, height):
        imgui.table_setup_scroll_freeze(0, 1)
        imgui.table_setup_column("Date", imgui.TABLE_COLUMN_WIDTH_FIXED, DATE_W)
        imgui.table_setup_column("Payee", imgui.TABLE_COLUMN_WIDTH_STRETCH, 1.0)
        imgui.table_setup_column("Category", imgui.TABLE_COLUMN_WIDTH_FIXED, CATEGORY_W)
        imgui.table_setup_column("Amount", imgui.TABLE_COLUMN_WIDTH_FIXED, AMOUNT_W)
        imgui.table_headers_row()
        if not rows:
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.text_disabled("No transactions this period")
        for date, payee, category, amount in rows:
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.text(date)
            imgui.table_next_column()
            imgui.text(payee)
            imgui.table_next_column()
            imgui.text_disabled(category)
            imgui.table_next_column()
            imgui.text_colored(f"{amount:+,.2f}", *(GAIN if amount >= 0 else LOSS))
        imgui.end_table()


def scheduled_table(D, height):
    flags = imgui.TABLE_BORDERS_INNER_HORIZONTAL | imgui.TABLE_ROW_BACKGROUND | imgui.TABLE_SCROLL_Y
    width = imgui.get_content_region_available().x
    if imgui.begin_table("scheduled", 3, flags, width, height):
        imgui.table_setup_scroll_freeze(0, 1)
        imgui.table_setup_column("Payee", imgui.TABLE_COLUMN_WIDTH_STRETCH, 1.0)
        imgui.table_setup_column("Due", imgui.TABLE_COLUMN_WIDTH_FIXED, DUE_W)
        imgui.table_setup_column("Amount", imgui.TABLE_COLUMN_WIDTH_FIXED, AMOUNT_W)
        imgui.table_headers_row()
        if not STATE["scheduled"]:
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.text_disabled("Nothing scheduled")
        for payee, due, amount in STATE["scheduled"]:
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.text(payee)
            imgui.table_next_column()
            imgui.text_disabled(due)
            imgui.table_next_column()
            imgui.text_colored(f"{amount:+,.2f}", *(GAIN if amount >= 0 else LOSS))
        imgui.end_table()


def activity(D):
    with imgui.begin_tab_bar("activity_tabs"):
        for name in TABS:
            flag = imgui.TAB_ITEM_SET_SELECTED if STATE["tab"] == name else 0
            with imgui.begin_tab_item(name, None, flag) as tab:
                if tab.selected:
                    STATE["tab"] = name
                    body_height = imgui.get_content_region_available().y
                    if name == "Activity":
                        imgui.set_next_item_width(200)
                        _, STATE["rows"] = imgui.slider_int("Rows shown", STATE["rows"], 1, 20)
                        transactions_table(D, body_height - imgui.get_frame_height() - D["item_space"][1])
                    else:
                        scheduled_table(D, body_height)


def transfer(D):
    with face("title"):
        imgui.text("Transfer")
    imgui.text_disabled("Move money between your accounts")
    imgui.spacing()
    width = imgui.get_content_region_available().x

    imgui.text("From")
    imgui.set_next_item_width(width)
    _, STATE["from_account"] = imgui.combo("##from", STATE["from_account"], ACCOUNTS)
    imgui.text("To")
    imgui.set_next_item_width(width)
    _, STATE["to_account"] = imgui.combo("##to", STATE["to_account"], ACCOUNTS)
    imgui.text("Amount")
    imgui.set_next_item_width(width)
    _, STATE["amount"] = imgui.input_float("##amount", STATE["amount"], 10.0, 100.0, "$%.2f")
    imgui.text("Memo")
    _, STATE["memo"] = imgui.input_text_multiline("##memo", STATE["memo"], 240, width, D["memo_h"])

    imgui.spacing()
    imgui.text_wrapped(STATE["notice"])
    imgui.spacing()

    imgui.push_style_color(imgui.COLOR_BUTTON, *ACCENT)
    imgui.push_style_color(imgui.COLOR_BUTTON_HOVERED, *ACCENT_HOVER)
    imgui.button("Send transfer", width, 0)
    imgui.pop_style_color(2)


def lower(D):
    avail = imgui.get_content_region_available()
    gap = D["gap"]
    height = max(avail.y, 160)
    main_w = avail.x
    if STATE["show_transfer"]:
        main_w = avail.x - TRANSFER_W - gap

    imgui.push_style_color(imgui.COLOR_CHILD_BACKGROUND, *PANEL_BG)
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, D["card_pad"])
    with imgui.begin_child("activity_panel", main_w, height, STATE["borders"]):
        activity(D)
    if STATE["show_transfer"]:
        imgui.same_line(0, gap)
        with imgui.begin_child("transfer_panel", TRANSFER_W, height, STATE["borders"]):
            transfer(D)
    imgui.pop_style_var(1)
    imgui.pop_style_color(1)


def draw():
    D = DENSITY.get(STATE["density"], DENSITY["regular"])
    avail = imgui.get_content_region_available()
    pushed = push_page_style(D)
    with imgui.begin_child("page", avail.x, avail.y, False):
        header()
        imgui.spacing()
        toolbar(D)
        imgui.spacing()
        cards(D)
        imgui.spacing()
        lower(D)
    imgui.pop_style_var(pushed)
