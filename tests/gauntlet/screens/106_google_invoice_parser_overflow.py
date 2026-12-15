import meltygui_imgui as imgui

TITLE = "Invoice"
SIZE = (938, 1208)
STATE = {
    "email": True,                      # flag: the email line under FROM and TO
    "rows": 5,                          # number of line items; the list scrolls once it is taller than its region
    "lines_h": 259.7,                   # height of the scrolling line items, under the header row
    "scroll": 40.0,                     # line items scroll position, read back from ImGui while hovered
    "gap": 47.0,                        # space from the line items to the NOTES label
    "note": "Supplies used for Project Q.",
}
BREAKS = ("lines_h",)                   # the scroll bar appears and goes as the region passes the content height

PAGE = (10, 10, 928, 1198)              # the sheet of paper inside the window
MARGIN = 117.6                          # left edge of the columns
RIGHT = 824.0                           # right edge of the header lines
PARTY_TOP = 266.1
TERMS_GAP = 40.6                        # parties box to terms box
LINES_GAP = 33.6                        # terms box to line items
HEAD_SCALE = 2.75
LINE = 20.3                             # one text line in the parties and terms blocks
ROW_H = 37.1                            # one row of the line items
ROW_PAD = 10.1                          # text top inside a row or a box
CELL_PAD = 8.3                          # text inset from a column's left edge
INNER_W = 240                           # the grey box behind each party
TAX = 0.07
COLUMNS = (0.0, 0.25, 0.5, 0.75, 1.0)  # column edges as fractions of the row width
ITEMS = (("Tool A", 500, 1.0), ("Service B", 1, 900.0), ("Resource C", 50, 12.0), ("Support D", 2, 75.0),
         ("Hosting E", 12, 19.5), ("Training F", 3, 240.0), ("Licence G", 1, 1200.0), ("Cable H", 40, 2.25))
HEAD = ("Item Description", "Quantity", "Price", "Amount")

PAPER = (1.0, 1.0, 1.0, 1.0)
BACK = (0.96, 0.965, 0.975, 1.0)
INK = (0.08, 0.08, 0.08, 1.0)
RULE = (0.45, 0.45, 0.48, 1.0)
LINK = (0.13, 0.40, 0.85, 1.0)


def money(value):
    return f"${value:.2f}"


def item(i):
    name, qty, price = ITEMS[i % len(ITEMS)]
    return (name if i < len(ITEMS) else f"{name} #{i // len(ITEMS) + 1}"), qty, price


def body_rows(count):
    """The scrolling rows: the line items, then a blank row and the totals. Edit ITEMS or the totals here."""
    items = [item(i) for i in range(count)]
    subtotal = sum(qty * price for _, qty, price in items)
    return ([(name, f"{qty:g}", money(price), money(qty * price)) for name, qty, price in items]
            + [("", "", "", ""),
               ("", "", "Subtotal", money(subtotal)),
               ("", "", "Tax", money(subtotal * TAX)),
               ("", "", "BALANCE DUE", money(subtotal * (1 + TAX)))])


def cell_row(draw_list, x, y, width, texts):
    """One row of the line items at screen (x, y); each cell's text is cut to its column."""
    edges = [x + width * f for f in COLUMNS]
    for i, text in enumerate(texts):
        draw_list.add_rect(edges[i], y, edges[i + 1], y + ROW_H, RULE, thickness=1)
        if text:
            draw_list.push_clip_rect(edges[i], y, edges[i + 1], y + ROW_H, True)
            draw_list.add_text(edges[i] + CELL_PAD, y + ROW_PAD, INK, text)
            draw_list.pop_clip_rect()


def text_at(x, y, text):
    imgui.set_cursor_pos((x, y))
    imgui.text(text)


def right_text(y, text):
    text_at(RIGHT - imgui.calc_text_size(text).x, y, text)


def party(x, y, indent, label, name, email, address, city):
    """Draws one party block at (x, y); returns the top of its city line."""
    text_at(x, y, label)
    text_at(x + indent, y, name)
    rows = 1
    if STATE["email"]:
        imgui.set_cursor_pos((x + indent, y + LINE))
        imgui.text_colored(email, *LINK)
        low, high = imgui.get_item_rect_min(), imgui.get_item_rect_max()
        imgui.get_window_draw_list().add_line(low.x, high.y - 2, high.x, high.y - 2, LINK)
        rows = 2
    address_y = y + (rows + 1) * LINE         # one blank line above the address
    text_at(x, address_y, address)
    text_at(x + indent, address_y + LINE, city)
    return address_y + LINE


def draw():
    draw_list = imgui.get_window_draw_list()
    screen, local = imgui.get_cursor_screen_pos(), imgui.get_cursor_pos()
    ox, oy = screen.x - local.x, screen.y - local.y    # the window's top left on screen
    width = imgui.get_content_region_available().x - 2 * (MARGIN - 8)   # the columns stretch with the window
    half = width / 2

    def fill(x0, y0, x1, y1, col):
        draw_list.add_rect_filled(ox + x0, oy + y0, ox + x1, oy + y1, col)

    def box(x0, y0, x1, y1, col=RULE):
        draw_list.add_rect(ox + x0, oy + y0, ox + x1, oy + y1, col, thickness=1)

    fill(0, 0, SIZE[0], SIZE[1], BACK)
    fill(*PAGE, PAPER)
    imgui.push_style_color(imgui.COLOR_TEXT, *INK)

    imgui.set_window_font_scale(HEAD_SCALE)
    text_at(RIGHT - imgui.calc_text_size(TITLE).x, 119.8, TITLE)
    imgui.set_window_font_scale(1.0)
    right_text(177.0, "DATE: 01/01/1970")
    right_text(199.5, "INVOICE: NO. 001")

    top = PARTY_TOP
    cities = (
        party(MARGIN + 8.3, top + 10.2, 68.1, "FROM:", "Company ABC", "user@example.com",
              "ADDRESS: 111 Main Street", "Anytown, USA"),
        party(MARGIN + half + 8.3, top + 10.2, 41.5, "TO:", "John Doe", "johndoe@example.com",
              "ADDRESS: 222 Main Street", "Anytown, USA"),
    )
    bottom = max(cities) + 49.1
    for x, city in ((MARGIN, cities[0]), (MARGIN + half, cities[1])):
        box(x + 1.9, top + 5.4, x + 1.9 + INNER_W, city + 22.7)
    box(MARGIN, top, MARGIN + width, bottom)
    box(MARGIN + half, top, MARGIN + half + 0.1, bottom)

    t = bottom + TERMS_GAP
    terms = ("TERMS: 6 month contract", "DUE: 01/01/2025")
    box(MARGIN - 3, t, MARGIN - 3 + max(imgui.calc_text_size(s).x for s in terms) + 2 * CELL_PAD, t + 60)
    text_at(MARGIN + 0.4, t + 4.5, terms[0])
    text_at(MARGIN + 0.4, t + 27.0, terms[1])

    rows = body_rows(STATE["rows"])
    lines_top = t + 60 + LINES_GAP
    overflow = len(rows) * ROW_H > STATE["lines_h"]
    inner = width - (imgui.get_style().scrollbar_size if overflow else 0.0)   # the header matches the rows beside the bar
    cell_row(draw_list, ox + MARGIN, oy + lines_top, inner, HEAD)

    imgui.set_cursor_pos((MARGIN, lines_top + ROW_H))
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0.0, 0.0))
    imgui.push_style_var(imgui.STYLE_ITEM_SPACING, (0.0, 0.0))
    with imgui.begin_child("lines", width, STATE["lines_h"], False):
        imgui.pop_style_var(2)
        if imgui.is_window_hovered():                  # the wheel and bar move ImGui's position: read it back
            STATE["scroll"] = imgui.get_scroll_y()
        scroll = min(max(STATE["scroll"], 0.0), max(0.0, len(rows) * ROW_H - STATE["lines_h"]))
        if scroll != imgui.get_scroll_y():             # otherwise a value set in STATE is shown, clamped as ImGui clamps
            imgui.set_scroll_y(scroll)
        first = int(scroll // ROW_H)
        last = min(len(rows), first + int(STATE["lines_h"] // ROW_H) + 2)   # the rows in view, plus one part row each side
        imgui.set_cursor_pos((0, first * ROW_H))
        origin = imgui.get_cursor_screen_pos()
        width_here = imgui.get_content_region_available().x
        cells = imgui.get_window_draw_list()
        for r in range(first, last):
            cell_row(cells, origin.x, origin.y + (r - first) * ROW_H, width_here, rows[r])
        imgui.set_cursor_pos((0, len(rows) * ROW_H))   # sets the scroll height for the rows above and below
        imgui.dummy(0, 0)

    label_y = lines_top + ROW_H + STATE["lines_h"] + STATE["gap"]
    text_at(MARGIN + 0.4, label_y, "NOTES:")
    note_top = label_y + 44.2
    note_w = width - 2 * CELL_PAD
    note_h = imgui.calc_text_size(STATE["note"], wrap_width=note_w).y
    box(MARGIN, note_top, MARGIN + width, note_top + max(39.1, note_h + 2 * ROW_PAD))
    imgui.set_cursor_pos((MARGIN + CELL_PAD, note_top + ROW_PAD))
    imgui.push_text_wrap_pos(MARGIN + CELL_PAD + note_w)
    imgui.text_wrapped(STATE["note"])
    imgui.pop_text_wrap_pos()

    imgui.pop_style_color()
