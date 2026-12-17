import meltygui_imgui as imgui

TITLE = "Database Client"
SIZE = (960, 600)

TABS = ["prod-eu: orders", "analytics: sales", "staging: users"]

STATE = {
    "menu": "File",               # title of the open menu, or None
    "toolbar": True,              # View > Toolbar
    "status_bar": True,           # View > Status Bar
    "tab": "prod-eu: orders",     # selected connection tab
    "query": (
        "SELECT o.id, c.name AS customer, c.country,\n"
        "       SUM(l.qty * l.unit_price) AS total, o.status, o.placed_at\n"
        "FROM orders o\n"
        "JOIN customers c ON c.id = o.customer_id\n"
        "JOIN order_lines l ON l.order_id = o.id\n"
        "WHERE o.placed_at >= now() - interval '30 days'\n"
        "GROUP BY o.id, c.name, c.country, o.status, o.placed_at\n"
        "ORDER BY total DESC\n"
        "LIMIT 500;"
    ),
    "results": [
        (10421, "Acme Logistics GmbH", "DE", "1 284.50", "paid", "2026-12-01"),
        (10422, "Northwind Traders", "UK", "412.00", "paid", "2026-12-01"),
        (10425, "Contoso Retail", "US", "2 930.75", "pending", "2026-12-02"),
        (10427, "Fabrikam Inc.", "US", "88.10", "refunded", "2026-12-03"),
        (10430, "Litware Partners", "FR", "655.00", "paid", "2026-12-03"),
        (10433, "Tailspin Toys", "NL", "1 019.40", "paid", "2026-12-04"),
        (10436, "Adventure Works", "DE", "240.00", "pending", "2026-12-05"),
        (10439, "Wide World Importers", "AU", "3 470.20", "paid", "2026-12-06"),
        (10441, "Proseware Ltd", "CA", "75.00", "cancelled", "2026-12-07"),
        (10444, "Blue Yonder Airlines", "US", "1 602.85", "paid", "2026-12-09"),
        (10446, "Southridge Video", "SE", "530.00", "paid", "2026-12-10"),
    ],
    "notice": (
        "Showing 11 of 11 rows. The query read order_totals_mv, which was last refreshed 3 days ago, "
        "so orders placed since then are missing from the totals. Run REFRESH MATERIALIZED VIEW "
        "order_totals_mv to update it. Rows are capped by the Limit setting (500)."
    ),
    "plan_open": True,
    "plan": [
        "Sort  (cost=412.31..412.34 rows=11 width=72) (actual time=38.11..38.12 rows=11 loops=1)",
        "  ->  HashAggregate  (cost=401.02..411.91 rows=11 width=72)",
        "        Group Key: o.id, c.name, c.country, o.status, o.placed_at",
        "        ->  Hash Join  (cost=38.20..372.40 rows=1180 width=48)",
        "              Hash Cond: (o.customer_id = c.id)",
        "              ->  Index Scan using orders_placed_at_idx on orders o",
    ],
    "elapsed_ms": 38.1,
}

# Layout values, in pixels at the default font size
STATUS_ROW = 22       # status bar height
ITEM_GAP = 4          # vertical spacing between items, the gap above the status bar
QUERY_H = 180         # query box height
ROW_H = 17            # result table row height
TABLE_MAX_H = 220     # result table shows up to this height, then scrolls
TOOL_GAP = 14         # space between toolbar groups
STATUS_PAD = 8        # left inset of the status text

TABLE_FLAGS = imgui.TABLE_BORDERS | imgui.TABLE_ROW_BACKGROUND | imgui.TABLE_SCROLL_Y
COLUMNS = [
    ("id", imgui.TABLE_COLUMN_WIDTH_FIXED, 60),
    ("customer", imgui.TABLE_COLUMN_WIDTH_STRETCH, 3),
    ("country", imgui.TABLE_COLUMN_WIDTH_FIXED, 70),
    ("total", imgui.TABLE_COLUMN_WIDTH_FIXED, 90),
    ("status", imgui.TABLE_COLUMN_WIDTH_FIXED, 84),
    ("placed", imgui.TABLE_COLUMN_WIDTH_STRETCH, 2),
]

STATUS_BG = (0.88, 0.89, 0.92, 1.0)
POPUP_BG = (0.17, 0.18, 0.21, 1.0)   # opaque, so the page does not show through a menu
NOTICE_TEXT = (0.45, 0.30, 0.00, 1.0)

# Each item: (label, shortcut, enabled, STATE key it toggles or None). None is a separator.
MENUS = {
    "File": [
        ("New Query", "Ctrl+N", True, None),
        ("Open Script...", "Ctrl+O", True, None),
        ("Save", "Ctrl+S", True, None),
        ("Save As...", "Ctrl+Shift+S", True, None),
        None,
        ("Export Results as CSV...", "", True, None),
        None,
        ("Close Tab", "Ctrl+W", True, None),
        ("Quit", "Ctrl+Q", True, None),
    ],
    "Edit": [
        ("Undo", "Ctrl+Z", False, None),
        ("Redo", "Ctrl+Y", False, None),
        None,
        ("Cut", "Ctrl+X", True, None),
        ("Copy", "Ctrl+C", True, None),
        ("Paste", "Ctrl+V", True, None),
        None,
        ("Find...", "Ctrl+F", True, None),
        ("Replace...", "Ctrl+H", True, None),
    ],
    "View": [
        ("Toolbar", "", True, "toolbar"),
        ("Status Bar", "", True, "status_bar"),
        None,
        ("Zoom In", "Ctrl++", True, None),
        ("Zoom Out", "Ctrl+-", True, None),
        ("Reset Zoom", "Ctrl+0", True, None),
    ],
    "Query": [
        ("Run", "Ctrl+Enter", True, None),
        ("Explain", "Ctrl+L", True, None),
        None,
        ("Cancel Query", "Esc", False, None),
        None,
        ("Commit", "", True, None),
        ("Rollback", "", True, None),
    ],
    "Help": [
        ("Documentation", "F1", True, None),
        ("Keyboard Shortcuts", "Ctrl+/", True, None),
        None,
        ("About", "", True, None),
    ],
}


def menu_items(name):
    for item in MENUS[name]:
        if item is None:
            imgui.separator()
            continue
        label, shortcut, enabled, key = item
        clicked, _ = imgui.menu_item(label, shortcut, bool(key and STATE[key]), enabled)
        if clicked:
            if key:
                STATE[key] = not STATE[key]
            STATE["menu"] = None


def menu_bar():
    # Returns each title's (left, bottom) so an opened menu can hang under it.
    anchors = {}
    bar = imgui.begin_menu_bar()
    if bar.opened:
        for name in MENUS:
            menu = imgui.begin_menu(name)
            anchors[name] = (imgui.get_item_rect_min().x, imgui.get_item_rect_max().y)
            if menu.opened:
                menu_items(name)
                imgui.end_menu()
        imgui.end_menu_bar()
    return anchors


def menu_popup(anchors):
    name = STATE["menu"]
    if name not in anchors:
        return
    popup = "menu_" + name
    if not imgui.is_popup_open(popup):
        imgui.open_popup(popup)
    x, bottom = anchors[name]
    imgui.set_next_window_position(x, bottom + 2)
    imgui.push_style_color(imgui.COLOR_POPUP_BACKGROUND, *POPUP_BG)
    if imgui.begin_popup(popup):
        menu_items(name)
        imgui.end_popup()
    imgui.pop_style_color()


def dismiss_layer():
    # While a menu is open, a click on the page closes it. Drawn before the page so the page's widgets win.
    if STATE["menu"] is None:
        return
    top = imgui.get_cursor_screen_pos()
    size = imgui.get_content_region_available()
    if imgui.invisible_button("dismiss_menu", size.x, size.y):
        STATE["menu"] = None
    imgui.set_cursor_screen_pos(top)


def row_span():
    # Where the rest of this line starts and how wide it is, for right-aligned text.
    return imgui.get_cursor_pos().x, imgui.get_content_region_available().x


def right_text(start, span, text):
    imgui.same_line(start + span - imgui.calc_text_size(text).x)
    imgui.text(text)


def toolbar():
    start, span = row_span()
    imgui.small_button("Run")
    imgui.same_line()
    imgui.small_button("Explain")
    imgui.same_line()
    imgui.small_button("Save")
    imgui.same_line(0, TOOL_GAP)
    imgui.arrow_button("page_prev", imgui.DIRECTION_LEFT)
    imgui.same_line()
    imgui.text("Page 1 of 1")
    imgui.same_line()
    imgui.arrow_button("page_next", imgui.DIRECTION_RIGHT)
    right_text(start, span, "Limit 500")
    imgui.separator()


def tab_strip():
    with imgui.begin_tab_bar("connections") as bar:
        if bar.opened:
            for name in TABS:
                flags = imgui.TAB_ITEM_SET_SELECTED if name == STATE["tab"] else imgui.TAB_ITEM_NONE
                with imgui.begin_tab_item(name, None, flags) as tab:
                    if tab.opened and tab.selected:
                        STATE["tab"] = name


def query_box():
    width = imgui.get_content_region_available().x
    buffer_length = max(2048, len(STATE["query"]) + 512)
    _, STATE["query"] = imgui.input_text_multiline("##query", STATE["query"], buffer_length, width, QUERY_H)


def results_table():
    rows = STATE["results"]
    height = min(TABLE_MAX_H, (max(len(rows), 1) + 1) * ROW_H)
    if imgui.begin_table("results", len(COLUMNS), TABLE_FLAGS, 0, height):
        imgui.table_setup_scroll_freeze(0, 1)
        for label, kind, width in COLUMNS:
            imgui.table_setup_column(label, kind, width)
        imgui.table_headers_row()
        if not rows:
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.text_disabled("The query returned no rows.")
        for row in rows:
            imgui.table_next_row()
            for cell in row:
                imgui.table_next_column()
                imgui.text(str(cell))
        imgui.end_table()


def notice():
    imgui.spacing()
    imgui.push_style_color(imgui.COLOR_TEXT, *NOTICE_TEXT)
    imgui.text_wrapped(STATE["notice"])
    imgui.pop_style_color()


def plan_section():
    imgui.set_next_item_open(STATE["plan_open"])
    STATE["plan_open"], _ = imgui.collapsing_header("Query plan", None)
    if STATE["plan_open"]:
        for line in STATE["plan"]:
            imgui.text(line)


def work_area():
    query_box()
    results_table()
    notice()
    imgui.spacing()
    plan_section()


def status_bar():
    top = imgui.get_cursor_screen_pos()
    width = imgui.get_content_region_available().x
    imgui.get_window_draw_list().add_rect_filled(top.x, top.y, top.x + width, top.y + STATUS_ROW, STATUS_BG)
    imgui.set_cursor_screen_pos((top.x + STATUS_PAD, top.y + 3))
    start, span = row_span()
    imgui.text("Connected to prod-eu on db01.internal, PostgreSQL 16.2")
    right_text(start, span, f"{len(STATE['results'])} rows   {STATE['elapsed_ms']:.1f} ms")
    imgui.set_cursor_screen_pos((top.x, top.y + STATUS_ROW))


def draw():
    imgui.begin_child("main", 0, 0, False, imgui.WINDOW_MENU_BAR)
    anchors = menu_bar()
    dismiss_layer()
    if STATE["toolbar"]:
        toolbar()
    tab_strip()
    work_height = -(STATUS_ROW + ITEM_GAP) if STATE["status_bar"] else 0
    imgui.begin_child("work", 0, work_height, False)
    work_area()
    imgui.end_child()
    if STATE["status_bar"]:
        status_bar()
    menu_popup(anchors)
    imgui.end_child()
