import meltygui_imgui as imgui

TITLE = "Browser"

# The window is the region plus its 8 px padding on each side.
SIZE = (1016, 696)

# Chrome metrics: change these to restyle the browser.
TAB_W = 196              # one tab's width; how many fit depends on the region width
TAB_H = 30
TAB_GAP = 4
TAB_PAD = 8              # left and right margin of the tab strip
TAB_TOP = 3
TAB_ROUND = 6
TAB_STRIP_H = 36
NEW_TAB_W = 28
MORE_W = 76              # room kept for the "+N more" button
ADDR_H = 36
ICON_W = 26              # square buttons in the address row
BOOK_H = 26
CHIP_PAD = 12            # text padding inside a bookmark chip
CHIP_GAP = 4
MORE_CHIP_W = 30         # room kept for the ">>" button when bookmarks overflow
SIDE_W = 240             # downloads column width
SIDE_GAP = 8
SIDE_MIN_W = 720         # below this region width the downloads column is dropped

STRIP_BG = (0.10, 0.11, 0.13, 1.0)
TAB_BG = (0.17, 0.18, 0.21, 1.0)
TAB_ACTIVE = (0.26, 0.28, 0.32, 1.0)
ACCENT = (0.35, 0.60, 1.00, 1.0)
ADDR_BG = (0.20, 0.21, 0.24, 1.0)
BOOK_BG = (0.15, 0.16, 0.18, 1.0)
TEXT = (0.92, 0.92, 0.94, 1.0)
HEAD = (0.55, 0.75, 1.00, 1.0)
DIM = (0.60, 0.62, 0.68, 1.0)

STATE = {
    "width": 1000,
    "height": 680,
    "active_tab": 0,
    "show_bookmarks": True,
    "details_open": True,
    "tabs": [
        {"title": "Meltdown and Spectre: what the kernel patches change for desktop users - LWN.net",
         "url": "https://lwn.net/Articles/761480/",
         "body": "The latest round of side-channel mitigations has landed in the stable kernels. Most desktop "
                 "users will see a small slowdown in system calls and context switches, while workloads that "
                 "rely heavily on the kernel for I/O notice more. The article walks through which fixes are "
                 "enabled by default, how to check the status of each vulnerability in sysfs, and when it is "
                 "worth turning a mitigation off on a machine that never runs untrusted code. Comments below the "
                 "article discuss the trade-offs in more detail, and several maintainers reply to questions about "
                 "backporting to older long-term branches."},
        {"title": "Python 3.13 release notes - Python documentation",
         "url": "https://docs.python.org/3.13/whatsnew/3.13.html",
         "body": "Python 3.13 adds an experimental just-in-time compiler, a free-threaded build without the global "
                 "interpreter lock, and an improved interactive shell with multi-line editing. The standard "
                 "library gains new helpers in pathlib and tomllib, and several deprecated modules are scheduled "
                 "for removal. This page lists every change, with links to the issues and pull requests that "
                 "introduced them, so you can check whether a dependency of your project is affected."},
        {"title": "Why the central bank holds rates steady while inflation falls more slowly than forecast",
         "url": "https://www.example-news.test/economy/rates-steady-inflation",
         "body": "Policymakers kept the benchmark rate unchanged this quarter, citing services prices that have "
                 "not eased as quickly as goods prices. Economists quoted in the report expect the first cut "
                 "later in the year, provided wage growth continues to slow. Mortgage rates have already moved "
                 "lower in anticipation, and savers can expect deposit rates to follow with a delay of a few months."},
        {"title": "Slow-roasted tomato soup with smoked paprika and charred bread crumbs | Food Notes",
         "url": "https://foodnotes.test/recipes/tomato-soup",
         "body": "Roast two kilos of ripe tomatoes with garlic, olive oil and a spoon of smoked paprika until the "
                 "edges darken, about fifty minutes at 180 degrees. Blend with the stock, pass through a sieve "
                 "for a silky result, and finish with toasted bread crumbs fried in butter. The soup keeps for "
                 "four days in the fridge and freezes well if you leave out the cream until serving."},
        {"title": "GitHub - pallets/flask: The Python micro framework for building web applications",
         "url": "https://github.com/pallets/flask",
         "body": "Flask is a lightweight WSGI web application framework. It is designed to make getting started "
                 "quick and easy, with the ability to scale up to complex applications. The project README "
                 "describes installation, the minimal application, and where to find the documentation, the "
                 "contributing guide and the security policy for reporting vulnerabilities."},
        {"title": "Sourdough - Wikipedia, the free encyclopedia",
         "url": "https://en.wikipedia.org/wiki/Sourdough",
         "body": "Sourdough is a bread made by the fermentation of dough using wild yeast and lactic acid bacteria. "
                 "Its tangy flavour comes from the acids produced during a long proof. The article covers the "
                 "history of the starter, the role of hydration and flour strength, and the differences between "
                 "regional styles from northern Europe, the Mediterranean and the United States."},
        {"title": "Weather forecast for the next ten days in Hamburg, Germany - Weather Service",
         "url": "https://weather.example.test/hamburg/10-day",
         "body": "Mostly cloudy with occasional rain showers on Monday and Tuesday. Temperatures between six and "
                 "eleven degrees, with a light westerly wind. The weekend looks drier, with some sunny spells on "
                 "Saturday afternoon. Wind gusts on the coast may reach fifty kilometres per hour on Thursday."},
    ],
    "bookmarks": [
        "Python docs", "Flask", "Hacker News", "Linux kernel", "Recipes", "Bank", "Train times",
        "Maps", "Mail", "Calendar", "Notes", "Weather", "Music", "Photos", "Shopping list",
    ],
    "downloads": [
        {"name": "linux-6.12.tar.xz", "size": "142 MB"},
        {"name": "invoice-2026-11.pdf", "size": "218 KB"},
        {"name": "python-3.13-docs.zip", "size": "12 MB"},
        {"name": "holiday-photos.zip", "size": "1.4 GB"},
        {"name": "ticket-confirmation.pdf", "size": "96 KB"},
        {"name": "sourdough-starter-notes.txt", "size": "4 KB"},
        {"name": "screenshot.png", "size": "512 KB"},
        {"name": "train-schedule.csv", "size": "30 KB"},
    ],
}

# The checker sweeps these; the tab count and the downloads column change abruptly with the width.
BREAKS = ("width",)


def origin():
    p = imgui.get_cursor_screen_pos()
    return p.x, p.y


def fit_text(text, max_w):
    # Cut text with "..." so it measures no wider than max_w (binary search on the length).
    if imgui.calc_text_size(text).x <= max_w:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if imgui.calc_text_size(text[:mid] + "...").x <= max_w:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo].rstrip() + "..."


def tab_strip(tabs, active, width):
    dl = imgui.get_window_draw_list()
    x, y = origin()
    dl.add_rect_filled(x, y, x + width, y + TAB_STRIP_H, STRIP_BG)
    count = len(tabs)
    step = TAB_W + TAB_GAP
    room = width - 2 * TAB_PAD - NEW_TAB_W - TAB_GAP
    shown = count if count * step <= room else max(0, (room - MORE_W - TAB_GAP) // step)
    line = imgui.get_text_line_height()
    row_y = y + TAB_TOP
    cx = x + TAB_PAD
    for i in range(shown):
        imgui.set_cursor_screen_pos((cx, row_y))
        if imgui.invisible_button(f"tab{i}", TAB_W, TAB_H):
            STATE["active_tab"] = i
        dl.add_rect_filled(cx, row_y, cx + TAB_W, row_y + TAB_H, TAB_ACTIVE if i == active else TAB_BG, TAB_ROUND)
        if i == active:
            dl.add_rect_filled(cx + TAB_ROUND, row_y, cx + TAB_W - TAB_ROUND, row_y + 2, ACCENT)
        text_y = row_y + (TAB_H - line) / 2
        dl.add_text(cx + 10, text_y, TEXT, fit_text(tabs[i]["title"], TAB_W - 40))
        dl.add_text(cx + TAB_W - 22, text_y, DIM, "x")
        cx += step
    if shown < count:
        imgui.set_cursor_screen_pos((cx, row_y))
        if imgui.button(f"+{count - shown} more", MORE_W, TAB_H):
            imgui.open_popup("more_tabs")
        imgui.set_next_window_position(imgui.get_item_rect_min().x, imgui.get_item_rect_max().y + 2)
        if imgui.begin_popup("more_tabs"):
            for i in range(shown, count):
                clicked, _ = imgui.selectable(fit_text(tabs[i]["title"], 320), i == active)
                if clicked:
                    STATE["active_tab"] = i
                    imgui.close_current_popup()
            imgui.end_popup()
        cx += MORE_W + TAB_GAP
    imgui.set_cursor_screen_pos((cx, row_y))
    imgui.button("+", NEW_TAB_W, TAB_H)
    imgui.set_cursor_screen_pos((x, y + TAB_STRIP_H))


def address_row(x, y, width, current):
    dl = imgui.get_window_draw_list()
    dl.add_rect_filled(x, y, x + width, y + ADDR_H, ADDR_BG)
    top = y + (ADDR_H - imgui.get_frame_height()) / 2
    cx = x + 8
    for label in ("<", ">", "R"):
        imgui.set_cursor_screen_pos((cx, top))
        imgui.button(label, ICON_W, 0)
        cx += ICON_W + 4
    trail_x = x + width - 8 - 2 * ICON_W - 4
    url = current["url"] if current else "about:newtab"
    imgui.set_cursor_screen_pos((cx, top))
    imgui.set_next_item_width(trail_x - 4 - cx)
    changed, value = imgui.input_text("##address", url, 512)
    if changed and current:
        current["url"] = value
    for label in ("*", "="):
        imgui.set_cursor_screen_pos((trail_x, top))
        imgui.button(label, ICON_W, 0)
        trail_x += ICON_W + 4


def bookmark_bar(x, y, width, marks):
    dl = imgui.get_window_draw_list()
    dl.add_rect_filled(x, y, x + width, y + BOOK_H, BOOK_BG)
    top = y + (BOOK_H - imgui.get_frame_height()) / 2
    if not marks:
        imgui.set_cursor_screen_pos((x + 8, y + (BOOK_H - imgui.get_text_line_height()) / 2))
        imgui.text_disabled("No bookmarks yet. Press Ctrl+D on a page to add one.")
        return
    widths = [imgui.calc_text_size(m).x + 2 * CHIP_PAD for m in marks]
    avail = width - 16
    total = sum(widths) + CHIP_GAP * (len(marks) - 1)
    budget = avail if total <= avail else avail - MORE_CHIP_W - CHIP_GAP
    used, shown = 0, 0
    for w in widths:
        need = w if shown == 0 else w + CHIP_GAP
        if used + need > budget:
            break
        used += need
        shown += 1
    cx = x + 8
    for i in range(shown):
        imgui.set_cursor_screen_pos((cx, top))
        imgui.button(marks[i], widths[i], 0)
        cx += widths[i] + CHIP_GAP
    if shown < len(marks):
        imgui.set_cursor_screen_pos((cx, top))
        imgui.button(">>", MORE_CHIP_W, 0)


def article(current):
    if current is None:
        imgui.text_wrapped("New tab. Open a bookmark or type an address above to get started.")
        return
    imgui.push_style_color(imgui.COLOR_TEXT, *HEAD)
    imgui.text_wrapped(current["title"])
    imgui.pop_style_color()
    imgui.push_style_color(imgui.COLOR_TEXT, *DIM)
    imgui.text_wrapped(current["url"])
    imgui.pop_style_color()
    imgui.spacing()
    imgui.set_next_item_open(STATE["details_open"])
    STATE["details_open"], _ = imgui.collapsing_header("Page details", None)
    if STATE["details_open"]:
        imgui.text("Encoding: UTF-8")
        imgui.text(f"Words: {len(current['body'].split())}")
        imgui.text(f"Sentences: {current['body'].count('. ') + 1}")
    imgui.spacing()
    imgui.separator()
    imgui.spacing()
    imgui.text_wrapped(current["body"])


def side(downloads):
    imgui.text("Downloads")
    imgui.separator()
    if not downloads:
        imgui.text_disabled("No downloads yet.")
        return
    pitch = imgui.get_text_line_height() + imgui.get_style().item_spacing.y
    rows = int(imgui.get_content_region_available().y // pitch)
    shown = len(downloads) if len(downloads) <= rows else max(0, rows - 1)
    room = imgui.get_content_region_available().x
    for d in downloads[:shown]:
        imgui.text(fit_text(f"{d['name']}  {d['size']}", room))
    if shown < len(downloads):
        imgui.text_disabled(f"and {len(downloads) - shown} more")


def page(current, downloads):
    with imgui.begin_child("page", 0, 0, False):
        width = imgui.get_content_region_available().x
        if width >= SIDE_MIN_W:
            with imgui.begin_child("article", width - SIDE_W - SIDE_GAP, 0, False):
                article(current)
            imgui.same_line(0, SIDE_GAP)
            with imgui.begin_child("side", SIDE_W, 0, False):
                side(downloads)
        else:
            with imgui.begin_child("article", 0, 0, False):
                article(current)


def draw():
    tabs = STATE["tabs"]
    active = STATE["active_tab"]
    current = tabs[active] if 0 <= active < len(tabs) else None
    width = STATE["width"]
    imgui.push_style_var(imgui.STYLE_WINDOW_PADDING, (0, 0))
    with imgui.begin_child("browser", width, STATE["height"], False):
        imgui.pop_style_var()
        x, y = origin()
        tab_strip(tabs, active, width)
        address_row(x, y + TAB_STRIP_H, width, current)
        bottom = y + TAB_STRIP_H + ADDR_H
        if STATE["show_bookmarks"]:
            bookmark_bar(x, bottom, width, STATE["bookmarks"])
            bottom += BOOK_H
        imgui.set_cursor_screen_pos((x, bottom))
        page(current, STATE["downloads"])
